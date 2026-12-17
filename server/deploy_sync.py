#!/usr/bin/env python3
"""Stage, diff, validate, and apply Dundercraft server modpack files."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import sys
import tarfile
import urllib.request
from pathlib import Path

LEGACY_REMOVALS = (
    "config/betterquesting",
    "config/decursio_stages",
    "config/firstaid-common.toml",
    "defaultconfigs/firstaid-server.toml",
)
VALID_SIDES = {"both", "server-only", "client-only"}
SERVER_SIDES = {"both", "server-only"}
SHA512_RE = re.compile(r"^[0-9a-fA-F]{128}$")
VILLAGE_GARRISON_RE = re.compile(r"^([ \t]*enableVillageGarrison[ \t]*=[ \t]*)false\b", re.MULTILINE)
RESOURCEPACK_REL = Path("resourcepacks/Dundercraft-Required-Resources.zip")


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest().lower()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest().lower()


def sha512_file(path: Path) -> str:
    h = hashlib.sha512()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest().lower()


def load_manifest(repo_dir: Path) -> dict:
    manifest_path = repo_dir / "mods-manifest.json"
    if not manifest_path.is_file():
        raise RuntimeError(f"Missing manifest: {manifest_path}")
    data = json.loads(manifest_path.read_text(encoding="utf-8"))
    mods = data.get("mods")
    if not isinstance(mods, list) or not mods:
        raise RuntimeError("mods-manifest.json must contain a non-empty 'mods' list")

    seen: set[str] = set()
    for idx, entry in enumerate(mods):
        if not isinstance(entry, dict):
            raise RuntimeError(f"Manifest entry #{idx} is not an object")
        fname = entry.get("file")
        side = entry.get("side")
        sha512 = entry.get("sha512", "")
        if not fname or not isinstance(fname, str) or "/" in fname or "\\" in fname:
            raise RuntimeError(f"Manifest entry #{idx} has invalid file name: {fname!r}")
        if fname in seen:
            raise RuntimeError(f"Duplicate mod file in manifest: {fname}")
        seen.add(fname)
        if side not in VALID_SIDES:
            raise RuntimeError(f"Invalid side {side!r} for {fname}")
        if not SHA512_RE.match(sha512):
            raise RuntimeError(f"Invalid sha512 for {fname}")
        if entry.get("source") == "local" and not entry.get("url"):
            local_jar = repo_dir / "mods-local" / fname
            if not local_jar.is_file():
                raise RuntimeError(f"Missing local mod jar: {local_jar}")
        elif not isinstance(entry.get("url"), str) or not entry["url"].startswith("https://"):
            raise RuntimeError(f"Non-local mod {fname} must have an https:// URL")
    return data


def read_staged_file_bytes(group: str, rel: str, src: Path) -> bytes:
    data = src.read_bytes()
    if group == "config" and rel == "sem-common.toml":
        text = data.decode("utf-8")
        patched = VILLAGE_GARRISON_RE.sub(r"\1true", text)
        return patched.encode("utf-8")
    return data


def collect_group_files(repo_dir: Path, group: str) -> dict[str, tuple[Path, bytes, str]]:
    src_root = repo_dir / group
    result: dict[str, tuple[Path, bytes, str]] = {}
    if not src_root.is_dir():
        return result
    for p in sorted(src_root.rglob("*")):
        if p.is_file():
            rel = p.relative_to(src_root).as_posix()
            raw = read_staged_file_bytes(group, rel, p)
            result[rel] = (p, raw, sha256_bytes(raw))
    return result


def read_tracked_keys(server_dir: Path) -> dict[str, set[str]]:
    state_file = server_dir / ".dundercraft-synced-files"
    tracked: dict[str, set[str]] = {"config": set(), "defaultconfigs": set(), "datapacks": set()}
    if not state_file.is_file():
        return tracked
    for line in state_file.read_text(encoding="utf-8").splitlines():
        key = line.strip()
        if "/" not in key:
            continue
        group, rel = key.split("/", 1)
        if group in tracked and rel:
            tracked[group].add(rel)
    return tracked


def download_mod(url: str, dest: Path, expected_sha512: str) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    if url.startswith("file://"):
        local_path = Path(urllib.request.url2pathname(url[7:]))
        shutil.copy2(local_path, dest)
    else:
        req = urllib.request.Request(
            url,
            headers={
                "User-Agent": "Mozilla/5.0 (compatible; dundercraft-modpack-sync/1.0)",
                "Accept": "*/*",
            },
        )
        with urllib.request.urlopen(req, timeout=300) as resp, dest.open("wb") as out:
            while True:
                chunk = resp.read(65536)
                if not chunk:
                    break
                out.write(chunk)
    actual = sha512_file(dest)
    if actual != expected_sha512.lower():
        dest.unlink(missing_ok=True)
        raise RuntimeError(f"SHA-512 mismatch for {dest.name}: expected {expected_sha512}, got {actual}")


def remove_empty_parents(path: Path, stop_root: Path) -> None:
    parent = path.parent
    while parent != stop_root and parent.exists():
        try:
            parent.rmdir()
        except OSError:
            break
        parent = parent.parent


def cmd_validate_manifest(args: argparse.Namespace) -> int:
    data = load_manifest(Path(args.repo_dir))
    server_count = sum(1 for m in data["mods"] if m["side"] in SERVER_SIDES)
    print(f"Manifest OK: {len(data['mods'])} total mods ({server_count} server/both)")
    return 0


def cmd_plan_and_stage(args: argparse.Namespace) -> int:
    repo_dir = Path(args.repo_dir).resolve()
    server_dir = Path(args.server_dir).resolve()
    world_dir = Path(args.world_dir).resolve() if args.world_dir else None
    stage_dir = Path(args.stage_dir).resolve()
    baseline_repo_dir = Path(args.baseline_repo_dir).resolve() if args.baseline_repo_dir else None

    stage_dir.mkdir(parents=True, exist_ok=True)
    manifest = load_manifest(repo_dir)
    wanted_mods = {m["file"]: m for m in manifest["mods"] if m["side"] in SERVER_SIDES}

    mods_dir = server_dir / "mods"
    existing_jars = {p.name for p in mods_dir.glob("*.jar")} if mods_dir.is_dir() else set()
    mods_remove = sorted(existing_jars - set(wanted_mods))
    mods_add_or_update: list[str] = []

    stage_mods_dir = stage_dir / "mods"
    stage_mods_dir.mkdir(parents=True, exist_ok=True)
    for fname, m in sorted(wanted_mods.items()):
        live_jar = mods_dir / fname
        expected_sha = m["sha512"].lower()
        if live_jar.is_file() and sha512_file(live_jar) == expected_sha:
            continue
        mods_add_or_update.append(fname)
        staged_jar = stage_mods_dir / fname
        local_jar = repo_dir / "mods-local" / fname
        if m.get("source") == "local" and not m.get("url"):
            shutil.copy2(local_jar, staged_jar)
            if sha512_file(staged_jar) != expected_sha:
                raise RuntimeError(f"SHA-512 mismatch for local mod {fname}")
        elif not args.skip_downloads:
            download_mod(m["url"], staged_jar, expected_sha)

    deployed_manifest_path = server_dir / ".dundercraft-deployed-manifest.json"
    prev_deployed: dict | None = None
    if deployed_manifest_path.is_file():
        prev_deployed = json.loads(deployed_manifest_path.read_text(encoding="utf-8"))

    prev_config_hashes: dict[str, str] | None = None
    if prev_deployed and isinstance(prev_deployed.get("config"), dict):
        prev_config_hashes = prev_deployed["config"]
    elif baseline_repo_dir and (baseline_repo_dir / "config").is_dir():
        prev_config_hashes = {
            rel: h for rel, (_, _, h) in collect_group_files(baseline_repo_dir, "config").items()
        }

    tracked = read_tracked_keys(server_dir)
    staged_manifest: dict[str, dict[str, str] | str] = {
        "mods": {fname: m["sha512"].lower() for fname, m in sorted(wanted_mods.items())},
        "config": {},
        "defaultconfigs": {},
        "datapacks": {},
        "assetsync": "",
    }

    datapack_roots = [server_dir / "datapacks-pending"]
    if world_dir and world_dir.is_dir():
        datapack_roots.append(world_dir / "datapacks")

    group_plans: dict[str, dict[str, list[str]]] = {}
    for group in ("config", "defaultconfigs", "datapacks"):
        files = collect_group_files(repo_dir, group)
        staged_manifest[group] = {rel: h for rel, (_, _, h) in files.items()}
        copy_list: list[str] = []
        remove_list: list[str] = []

        for rel, (src_path, raw_bytes, digest) in files.items():
            staged_out = stage_dir / group / rel
            staged_out.parent.mkdir(parents=True, exist_ok=True)
            staged_out.write_bytes(raw_bytes)
            shutil.copystat(src_path, staged_out)

            if group == "config":
                live_path = server_dir / "config" / rel
                if not live_path.is_file():
                    copy_list.append(rel)
                elif rel == "sem-common.toml" and "enableVillageGarrison = true" not in live_path.read_text(encoding="utf-8", errors="replace"):
                    copy_list.append(rel)
                elif prev_config_hashes is not None:
                    if prev_config_hashes.get(rel) != digest:
                        copy_list.append(rel)
                elif sha256_file(live_path) != digest:
                    copy_list.append(rel)
            elif group == "defaultconfigs":
                world_rel = "ftbessentials.snbt" if rel == "ftbessentials-server.snbt" else rel
                checks = [(server_dir / "defaultconfigs" / rel)]
                if world_dir and world_dir.is_dir() and rel in ("ftbessentials-server.snbt", "ftbranks/ranks.snbt"):
                    checks.append(world_dir / "serverconfig" / world_rel)
                if any((not dest.is_file()) or sha256_file(dest) != digest for dest in checks):
                    copy_list.append(rel)
            else:
                if any((not (root / rel).is_file()) or sha256_file(root / rel) != digest for root in datapack_roots):
                    copy_list.append(rel)

        for old_rel in sorted(tracked[group] - set(files)):
            roots = datapack_roots if group == "datapacks" else [server_dir / group]
            if any((root / old_rel).is_file() for root in roots):
                remove_list.append(old_rel)

        group_plans[group] = {"copy": copy_list, "remove": remove_list}

    legacy_found = [rel for rel in LEGACY_REMOVALS if (server_dir / rel).exists()]

    assetsync_changed = False
    src_pack = repo_dir / RESOURCEPACK_REL
    if src_pack.is_file():
        pack_sha = sha256_file(src_pack)
        staged_manifest["assetsync"] = pack_sha
        staged_pack = stage_dir / "assetsync" / src_pack.name
        staged_pack.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src_pack, staged_pack)
        live_pack = server_dir / "server/assetsync/upload/packs" / src_pack.name
        if not live_pack.is_file() or sha256_file(live_pack) != pack_sha:
            assetsync_changed = True

    changed = bool(
        mods_add_or_update
        or mods_remove
        or legacy_found
        or assetsync_changed
        or any(v["copy"] or v["remove"] for v in group_plans.values())
    )

    plan = {
        "changed": changed,
        "mods": {"sync": mods_add_or_update, "remove": mods_remove, "total": len(wanted_mods)},
        "groups": group_plans,
        "legacy_removals": legacy_found,
        "assetsync_changed": assetsync_changed,
        "managed_manifest": staged_manifest,
    }
    (stage_dir / "plan.json").write_text(json.dumps(plan, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(plan, indent=2, sort_keys=True))
    return 0


def write_deployment_markers(server_dir: Path, plan: dict, sha: str) -> None:
    manifest = plan["managed_manifest"]
    synced_keys: list[str] = []
    for group in ("config", "defaultconfigs", "datapacks"):
        for rel in manifest[group]:
            synced_keys.append(f"{group}/{rel}")
    (server_dir / ".dundercraft-synced-files").write_text(
        "\n".join(sorted(synced_keys)) + "\n", encoding="utf-8"
    )
    (server_dir / ".dundercraft-deployed-manifest.json").write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    if sha:
        (server_dir / ".dundercraft-deployed-sha").write_text(sha + "\n", encoding="utf-8")


def cmd_record_noop(args: argparse.Namespace) -> int:
    stage_dir = Path(args.stage_dir).resolve()
    server_dir = Path(args.server_dir).resolve()
    plan = json.loads((stage_dir / "plan.json").read_text(encoding="utf-8"))
    if plan["changed"]:
        raise RuntimeError("Refusing record-noop when plan reports changes")
    write_deployment_markers(server_dir, plan, args.sha or "")
    print("Recorded verified no-op deployment markers.")
    return 0


def cmd_apply(args: argparse.Namespace) -> int:
    stage_dir = Path(args.stage_dir).resolve()
    server_dir = Path(args.server_dir).resolve()
    world_dir = Path(args.world_dir).resolve() if args.world_dir else None
    plan = json.loads((stage_dir / "plan.json").read_text(encoding="utf-8"))

    mods_dir = server_dir / "mods"
    mods_dir.mkdir(parents=True, exist_ok=True)
    for fname in plan["mods"]["remove"]:
        (mods_dir / fname).unlink(missing_ok=True)
        print(f"Removed stale mod: {fname}")
    for fname in plan["mods"]["sync"]:
        src = stage_dir / "mods" / fname
        if not src.is_file():
            raise RuntimeError(f"Missing staged mod: {src}")
        shutil.copy2(src, mods_dir / fname)
        print(f"Synced mod: {fname}")

    for rel in plan["legacy_removals"]:
        target = server_dir / rel
        if target.is_dir():
            shutil.rmtree(target)
        elif target.exists():
            target.unlink()
        print(f"Removed legacy file: {rel}")

    datapack_roots = [server_dir / "datapacks-pending"]
    if world_dir and world_dir.is_dir():
        datapack_roots.append(world_dir / "datapacks")

    for group, actions in plan["groups"].items():
        roots = datapack_roots if group == "datapacks" else [server_dir / group]
        for root in roots:
            root.mkdir(parents=True, exist_ok=True)
            for rel in actions["remove"]:
                stale = root / rel
                if stale.is_file():
                    stale.unlink()
                    remove_empty_parents(stale, root)
                    print(f"Removed stale {group} file from {root}: {rel}")
            for rel in actions["copy"]:
                src = stage_dir / group / rel
                dests = [root / rel]
                if group == "defaultconfigs" and world_dir and world_dir.is_dir() and rel in ("ftbessentials-server.snbt", "ftbranks/ranks.snbt"):
                    world_rel = "ftbessentials.snbt" if rel == "ftbessentials-server.snbt" else rel
                    dests.append(world_dir / "serverconfig" / world_rel)
                for dest in dests:
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(src, dest)
                    print(f"Synced {group} -> {dest.parent}: {dest.name}")

    if plan["assetsync_changed"]:
        packs_dir = server_dir / "server/assetsync/upload/packs"
        packs_dir.mkdir(parents=True, exist_ok=True)
        src_pack = stage_dir / "assetsync/Dundercraft-Required-Resources.zip"
        shutil.copy2(src_pack, packs_dir / src_pack.name)
        print(f"Synced AssetSync pack into {packs_dir}")

    write_deployment_markers(server_dir, plan, args.sha or "")
    print("Apply complete.")
    return 0


def cmd_verify_live(args: argparse.Namespace) -> int:
    repo_dir = Path(args.repo_dir).resolve()
    server_dir = Path(args.server_dir).resolve()
    world_dir = Path(args.world_dir).resolve() if args.world_dir else None

    manifest = load_manifest(repo_dir)
    wanted_mods = {m["file"]: m for m in manifest["mods"] if m["side"] in SERVER_SIDES}
    mods_dir = server_dir / "mods"
    existing_jars = {p.name for p in mods_dir.glob("*.jar")} if mods_dir.is_dir() else set()
    missing_mods = sorted(set(wanted_mods) - existing_jars)
    extra_mods = sorted(existing_jars - set(wanted_mods))
    if missing_mods or extra_mods:
        raise RuntimeError(f"Mod mismatch: missing={missing_mods}, extra={extra_mods}")
    for fname, m in wanted_mods.items():
        if sha512_file(mods_dir / fname) != m["sha512"].lower():
            raise RuntimeError(f"Live mod SHA-512 mismatch: {fname}")

    for group in ("defaultconfigs", "datapacks"):
        files = collect_group_files(repo_dir, group)
        roots = [server_dir / "defaultconfigs"] if group == "defaultconfigs" else [server_dir / "datapacks-pending"]
        if group == "datapacks" and world_dir and world_dir.is_dir():
            roots.append(world_dir / "datapacks")
        for root in roots:
            for rel, (_, _, digest) in files.items():
                dest = root / rel
                if not dest.is_file() or sha256_file(dest) != digest:
                    raise RuntimeError(f"Live {group} mismatch at {dest}")
                if group == "defaultconfigs" and world_dir and world_dir.is_dir() and rel in ("ftbessentials-server.snbt", "ftbranks/ranks.snbt"):
                    world_rel = "ftbessentials.snbt" if rel == "ftbessentials-server.snbt" else rel
                    world_dest = world_dir / "serverconfig" / world_rel
                    if not world_dest.is_file() or sha256_file(world_dest) != digest:
                        raise RuntimeError(f"Live {group} mismatch at {world_dest}")

    for rel in collect_group_files(repo_dir, "config"):
        if not (server_dir / "config" / rel).is_file():
            raise RuntimeError(f"Missing live config file: {rel}")

    sem_cfg = server_dir / "config/sem-common.toml"
    if sem_cfg.is_file() and "enableVillageGarrison = true" not in sem_cfg.read_text(encoding="utf-8", errors="replace"):
        raise RuntimeError("sem-common.toml missing enableVillageGarrison = true")

    src_pack = repo_dir / RESOURCEPACK_REL
    if src_pack.is_file():
        live_pack = server_dir / "server/assetsync/upload/packs" / src_pack.name
        if not live_pack.is_file() or sha256_file(live_pack) != sha256_file(src_pack):
            raise RuntimeError("AssetSync pack hash mismatch")

    print(f"Live verification OK: {len(wanted_mods)} mods, configs, defaultconfigs, datapacks, assetsync.")
    return 0


MANAGED_SERVER_PATHS = (
    "mods",
    "config",
    "defaultconfigs",
    "datapacks-pending",
    "server/assetsync",
    ".dundercraft-synced-files",
    ".dundercraft-deployed-manifest.json",
    ".dundercraft-deployed-sha",
)


def cmd_backup(args: argparse.Namespace) -> int:
    server_dir = Path(args.server_dir).resolve()
    world_dir = Path(args.world_dir).resolve() if args.world_dir else None
    backup_dir = Path(args.backup_dir).resolve()
    backup_dir.mkdir(parents=True, exist_ok=True)

    prev_sha_file = server_dir / ".dundercraft-deployed-sha"
    prev_sha = prev_sha_file.read_text(encoding="utf-8").strip() if prev_sha_file.is_file() else "unknown"
    (backup_dir / "previous-repo-sha").write_text(prev_sha + "\n", encoding="utf-8")

    archive_path = backup_dir / "state.tar.gz"
    with tarfile.open(archive_path, "w:gz") as tf:
        for rel in MANAGED_SERVER_PATHS:
            p = server_dir / rel
            if p.exists():
                tf.add(p, arcname=f"server/{rel}", recursive=True)
        if world_dir and (world_dir / "datapacks").exists():
            tf.add(world_dir / "datapacks", arcname="world/datapacks", recursive=True)

    digest = sha256_file(archive_path)
    (backup_dir / "state.tar.gz.sha256").write_text(f"{digest}  state.tar.gz\n", encoding="utf-8")
    print(f"Backup written: {archive_path}")
    return 0


def cmd_restore(args: argparse.Namespace) -> int:
    server_dir = Path(args.server_dir).resolve()
    world_dir = Path(args.world_dir).resolve() if args.world_dir else None
    backup_dir = Path(args.backup_dir).resolve()
    archive_path = backup_dir / "state.tar.gz"
    sha_file = backup_dir / "state.tar.gz.sha256"

    expected = sha_file.read_text(encoding="utf-8").strip().split()[0].lower()
    actual = sha256_file(archive_path)
    if actual != expected:
        raise RuntimeError(f"Backup checksum mismatch: expected {expected}, got {actual}")

    for rel in MANAGED_SERVER_PATHS:
        target = server_dir / rel
        if target.is_dir() and not target.is_symlink():
            shutil.rmtree(target)
        elif target.exists() or target.is_symlink():
            target.unlink()
    if world_dir and (world_dir / "datapacks").exists():
        shutil.rmtree(world_dir / "datapacks")

    with tarfile.open(archive_path, "r:gz") as tf:
        for member in tf.getmembers():
            parts = Path(member.name).parts
            if not parts or ".." in parts or Path(member.name).is_absolute():
                raise RuntimeError(f"Unsafe archive member path: {member.name}")
            if parts[0] == "server":
                dest = server_dir.joinpath(*parts[1:])
            elif parts[0] == "world" and len(parts) >= 2 and parts[1] == "datapacks" and world_dir:
                dest = world_dir.joinpath(*parts[1:])
            else:
                continue
            if member.isdir():
                dest.mkdir(parents=True, exist_ok=True)
            elif member.isreg():
                dest.parent.mkdir(parents=True, exist_ok=True)
                src_f = tf.extractfile(member)
                if src_f is not None:
                    with src_f, dest.open("wb") as out_f:
                        shutil.copyfileobj(src_f, out_f)
                    os.chmod(dest, member.mode & 0o777)

    print(f"Restored backup from {archive_path}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Dundercraft server deployment helper")
    sub = p.add_subparsers(dest="cmd", required=True)

    p_val = sub.add_parser("validate-manifest")
    p_val.add_argument("--repo-dir", required=True)

    p_plan = sub.add_parser("plan-and-stage")
    p_plan.add_argument("--repo-dir", required=True)
    p_plan.add_argument("--server-dir", required=True)
    p_plan.add_argument("--world-dir", default="")
    p_plan.add_argument("--stage-dir", required=True)
    p_plan.add_argument("--baseline-repo-dir", default="")
    p_plan.add_argument("--skip-downloads", action="store_true")

    p_noop = sub.add_parser("record-noop")
    p_noop.add_argument("--stage-dir", required=True)
    p_noop.add_argument("--server-dir", required=True)
    p_noop.add_argument("--sha", default="")

    p_apply = sub.add_parser("apply")
    p_apply.add_argument("--stage-dir", required=True)
    p_apply.add_argument("--server-dir", required=True)
    p_apply.add_argument("--world-dir", default="")
    p_apply.add_argument("--sha", default="")

    p_ver = sub.add_parser("verify-live")
    p_ver.add_argument("--repo-dir", required=True)
    p_ver.add_argument("--server-dir", required=True)
    p_ver.add_argument("--world-dir", default="")

    p_bak = sub.add_parser("backup")
    p_bak.add_argument("--server-dir", required=True)
    p_bak.add_argument("--world-dir", default="")
    p_bak.add_argument("--backup-dir", required=True)

    p_res = sub.add_parser("restore")
    p_res.add_argument("--server-dir", required=True)
    p_res.add_argument("--world-dir", default="")
    p_res.add_argument("--backup-dir", required=True)

    return p


def main() -> int:
    args = build_parser().parse_args()
    handlers = {
        "validate-manifest": cmd_validate_manifest,
        "plan-and-stage": cmd_plan_and_stage,
        "record-noop": cmd_record_noop,
        "apply": cmd_apply,
        "verify-live": cmd_verify_live,
        "backup": cmd_backup,
        "restore": cmd_restore,
    }
    return handlers[args.cmd](args)


if __name__ == "__main__":
    sys.exit(main())
