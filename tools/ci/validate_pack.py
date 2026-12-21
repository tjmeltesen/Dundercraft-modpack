"""Fast offline validation for Dundercraft manifest, hashes, packaging, and configs."""

from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import re
import struct
import sys
import tomllib
from pathlib import Path
from zipfile import BadZipFile, ZipFile

VALID_SIDES = {"both", "server-only", "client-only"}
VALID_SOURCES = {"modrinth", "curseforge", "curseforge-cdn", "local"}
HEX_SHA1_RE = re.compile(r"^[0-9a-f]{40}$")
HEX_SHA512_RE = re.compile(r"^[0-9a-f]{128}$")
FORBIDDEN_PATTERNS = (
    ("private key material", re.compile(r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----")),
    ("Windows user profile path", re.compile(r"[A-Za-z]:\\Users\\[^\\\s]+", re.IGNORECASE)),
    ("macOS user home path", re.compile(r"/Users/[^/\s]+")),
)


def _sha_file(path: Path) -> tuple[int, str, str, str]:
    h1, h256, h512 = hashlib.sha1(), hashlib.sha256(), hashlib.sha512()
    size = 0
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            size += len(chunk)
            h1.update(chunk)
            h256.update(chunk)
            h512.update(chunk)
    return size, h1.hexdigest(), h256.hexdigest(), h512.hexdigest()


def _strip_json_comments(text: str) -> str:
    """Strip // and /* */ comments outside JSON string literals (for ftbbackups2.json)."""
    out: list[str] = []
    i, n = 0, len(text)
    in_str = False
    while i < n:
        ch = text[i]
        if in_str:
            out.append(ch)
            if ch == "\\" and i + 1 < n:
                out.append(text[i + 1])
                i += 2
                continue
            if ch == '"':
                in_str = False
            i += 1
        elif ch == '"':
            in_str = True
            out.append(ch)
            i += 1
        elif text.startswith("//", i):
            nl = text.find("\n", i)
            i = n if nl == -1 else nl
        elif text.startswith("/*", i):
            end = text.find("*/", i + 2)
            i = n if end == -1 else end + 2
        else:
            out.append(ch)
            i += 1
    return "".join(out)


def _zip_has_backslashes(path: Path) -> bool:
    """Inspect raw ZIP central directory filenames because Python ZipFile normalizes '\\' on read."""
    data = path.read_bytes()
    eocd = data.rfind(b"PK\x05\x06")
    if eocd < 0 or eocd + 22 > len(data):
        return False
    cd_size, cd_off = struct.unpack_from("<II", data, eocd + 12)
    pos, end = cd_off, min(len(data), cd_off + cd_size)
    while pos + 46 <= end and data[pos : pos + 4] == b"PK\x01\x02":
        nlen, xlen, clen = struct.unpack_from("<HHH", data, pos + 28)
        if b"\\" in data[pos + 46 : pos + 46 + nlen]:
            return True
        pos += 46 + nlen + xlen + clen
    return False


def _check_jar(repo: Path, path: Path, is_fabric_connector: bool, errors: list[str]) -> None:
    try:
        with ZipFile(path, "r") as zf:
            names = set(zf.namelist())
            if _zip_has_backslashes(path):
                errors.append(f"{path}: contains backslash zip entries")
            marker = "fabric.mod.json" if is_fabric_connector else "META-INF/mods.toml"
            if marker not in names:
                errors.append(f"{path}: missing expected mod metadata {marker}")
            # Verify custom local rule jars stay synced with their tracked source resources.
            source_dirs = {
                "dundercraft-sem-rules-1.0.0.jar": repo / "tools" / "sem-rules",
                "dundercraft-boss-rules-1.0.0.jar": repo / "tools" / "boss-rules" / "resources",
                "dundercraft-horde-rules-1.0.0.jar": repo / "tools" / "horde-rules" / "resources",
            }
            src_root = source_dirs.get(path.name)
            if src_root and src_root.is_dir():
                for src in sorted(p for p in src_root.rglob("*") if p.is_file()):
                    rel = src.relative_to(src_root).as_posix()
                    if rel not in names:
                        errors.append(f"{path.name}: missing built resource '{rel}' from {src_root.relative_to(repo).as_posix()}")
                    elif rel != "META-INF/MANIFEST.MF" and zf.read(rel) != src.read_bytes().replace(b"\r\n", b"\n"):
                        errors.append(f"{path.name}: '{rel}' out of sync with {src.relative_to(repo).as_posix()} (rebuild jar)")
    except BadZipFile as exc:
        errors.append(f"{path}: corrupt jar/zip ({exc})")


def validate_manifest(repo: Path, errors: list[str]) -> dict | None:
    manifest_path = repo / "mods-manifest.json"
    if not manifest_path.is_file():
        errors.append("Missing mods-manifest.json")
        return None
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8-sig"))
    except json.JSONDecodeError as exc:
        errors.append(f"mods-manifest.json: invalid JSON ({exc})")
        return None

    for key in ("name", "minecraft", "loader", "forge_version", "mods"):
        if key not in manifest:
            errors.append(f"mods-manifest.json: missing top-level key '{key}'")
    if manifest.get("loader") != "forge":
        errors.append(f"mods-manifest.json: expected loader 'forge', got {manifest.get('loader')!r}")

    mods = manifest.get("mods")
    if not isinstance(mods, list) or not mods:
        errors.append("mods-manifest.json: 'mods' must be a non-empty list")
        return manifest

    seen_slugs: set[str] = set()
    seen_files: dict[str, dict] = {}
    for idx, mod in enumerate(mods):
        ctx = f"mods-manifest.json mods[{idx}]"
        if not isinstance(mod, dict):
            errors.append(f"{ctx}: entry must be an object")
            continue
        slug = mod.get("slug", "")
        fname = mod.get("file", "")
        if "betterquesting" in slug.lower() or "better-questing" in slug.lower() or "betterquesting" in fname.lower():
            errors.append(f"{ctx} ({slug}): legacy BetterQuesting mod must not be present")
        side = mod.get("side", "")
        source = mod.get("source", "")
        url = mod.get("url")
        if not slug or not fname:
            errors.append(f"{ctx}: missing slug or file")
            continue
        if slug in seen_slugs:
            errors.append(f"{ctx}: duplicate slug '{slug}'")
        seen_slugs.add(slug)
        if fname in seen_files:
            errors.append(f"{ctx}: duplicate file '{fname}'")
        seen_files[fname] = mod

        if side not in VALID_SIDES:
            errors.append(f"{ctx} ({slug}): invalid side {side!r}")
        if source not in VALID_SOURCES:
            errors.append(f"{ctx} ({slug}): invalid source {source!r}")
        if not isinstance(mod.get("size"), int) or mod["size"] <= 0:
            errors.append(f"{ctx} ({slug}): size must be a positive int")
        if not HEX_SHA1_RE.match(str(mod.get("sha1", "")).lower()):
            errors.append(f"{ctx} ({slug}): invalid sha1")
        if not HEX_SHA512_RE.match(str(mod.get("sha512", "")).lower()):
            errors.append(f"{ctx} ({slug}): invalid sha512")

        if source != "local" and (not isinstance(url, str) or not url.startswith("https://")):
            errors.append(f"{ctx} ({slug}): non-local mod must use https:// url, got {url!r}")
        if url is not None and (not isinstance(url, str) or not url.startswith("https://")):
            errors.append(f"{ctx} ({slug}): url must use https://, got {url!r}")

        local_jar = repo / "mods-local" / fname
        if source == "local" and not local_jar.is_file():
            errors.append(f"{ctx} ({slug}): local mod missing at mods-local/{fname}")
        if local_jar.is_file():
            size, sha1, _, sha512 = _sha_file(local_jar)
            if size != mod.get("size") or sha1 != str(mod.get("sha1", "")).lower() or sha512 != str(mod.get("sha512", "")).lower():
                errors.append(f"mods-local/{fname}: size/hash mismatch against mods-manifest.json")
            _check_jar(repo, local_jar, "fabric" in fname.lower(), errors)

    mods_local_dir = repo / "mods-local"
    if mods_local_dir.is_dir():
        for jar in sorted(mods_local_dir.glob("*.jar")):
            if jar.name not in seen_files:
                errors.append(f"mods-local/{jar.name}: orphan jar not listed in mods-manifest.json")

    return manifest


def validate_version_pins(repo: Path, manifest: dict, errors: list[str]) -> None:
    mc = str(manifest.get("minecraft", ""))
    forge = str(manifest.get("forge_version", ""))
    if not mc or not forge:
        return

    installer = repo / "server" / "install-oracle.sh"
    if installer.is_file():
        text = installer.read_text(encoding="utf-8")
        mc_m = re.search(r'^MC_VER="([^"]+)"', text, re.MULTILINE)
        fg_m = re.search(r'^FORGE_VER="([^"]+)"', text, re.MULTILINE)
        if not mc_m or mc_m.group(1) != mc:
            errors.append(f"server/install-oracle.sh: MC_VER mismatch (expected {mc!r})")
        if not fg_m or fg_m.group(1) != forge:
            errors.append(f"server/install-oracle.sh: FORGE_VER mismatch (expected {forge!r})")

    pin_str = f"{mc}-{forge}"
    for builder_name in ("build_boss_rules.py", "build_horde_rules.py"):
        builder = repo / "tools" / builder_name
        if builder.is_file() and pin_str not in builder.read_text(encoding="utf-8"):
            errors.append(f"tools/{builder_name}: expected Forge pin '{pin_str}'")


def validate_resourcepacks(repo: Path, manifest: dict, errors: list[str]) -> None:
    req = manifest.get("required_resource_pack") or {}
    packs = manifest.get("resourcepacks") or []
    if not req or not packs:
        errors.append("mods-manifest.json: missing required_resource_pack or resourcepacks")
        return

    req_file = req.get("file", "")
    rp_path = repo / "resourcepacks" / req_file
    if not rp_path.is_file():
        errors.append(f"resourcepacks/{req_file}: missing required resource pack")
        return

    size, sha1, sha256, sha512 = _sha_file(rp_path)
    if sha1 != str(req.get("sha1", "")).lower():
        errors.append(f"resourcepacks/{req_file}: sha1 mismatch against required_resource_pack")
    matching = [p for p in packs if p.get("file") == req_file]
    if not matching:
        errors.append(f"mods-manifest.json: required_resource_pack '{req_file}' absent from resourcepacks[]")
    else:
        entry = matching[0]
        if size != entry.get("size") or sha1 != str(entry.get("sha1", "")).lower() or sha512 != str(entry.get("sha512", "")).lower():
            errors.append(f"resourcepacks/{req_file}: size/sha1/sha512 mismatch against resourcepacks[]")

    try:
        with ZipFile(rp_path, "r") as zf:
            names = zf.namelist()
            if _zip_has_backslashes(rp_path):
                errors.append(f"resourcepacks/{req_file}: zip contains backslash paths (breaks Minecraft)")
            if "pack.mcmeta" not in names:
                errors.append(f"resourcepacks/{req_file}: missing root pack.mcmeta")
            else:
                json.loads(zf.read("pack.mcmeta").decode("utf-8"))
    except (BadZipFile, UnicodeDecodeError, json.JSONDecodeError) as exc:
        errors.append(f"resourcepacks/{req_file}: invalid pack archive ({exc})")

    as_root = repo / "server" / "assetsync" / "upload"
    as_manifest = as_root / "manifest.json"
    as_pack = as_root / "packs" / req_file
    if as_manifest.is_file():
        data = json.loads(as_manifest.read_text(encoding="utf-8-sig"))
        as_entries = [p for p in data.get("packs", []) if p.get("fileName") == req_file]
        if not as_entries:
            errors.append(f"server/assetsync/upload/manifest.json: missing entry for {req_file}")
        elif as_entries[0].get("size") != size or str(as_entries[0].get("sha256", "")).lower() != sha256:
            errors.append(f"server/assetsync/upload/manifest.json: size/sha256 mismatch for {req_file}")
    if as_pack.is_file():
        _, _, as_sha256, _ = _sha_file(as_pack)
        if as_sha256 != sha256:
            errors.append(f"server/assetsync/upload/packs/{req_file}: out of sync with resourcepacks/{req_file}")


def _check_snbt_balanced(rel: str, text: str, errors: list[str]) -> bool:
    """Verify balanced braces/brackets/strings in an FTB Quests SNBT file."""
    stack: list[str] = []
    in_str = False
    i, n = 0, len(text)
    while i < n:
        ch = text[i]
        if in_str:
            if ch == "\\":
                i += 2
                continue
            if ch == '"':
                in_str = False
        elif ch == '"':
            in_str = True
        elif ch in "{[":
            stack.append("}" if ch == "{" else "]")
        elif ch in "}]":
            if not stack or stack.pop() != ch:
                errors.append(f"{rel}: unbalanced SNBT delimiter '{ch}'")
                return False
        i += 1
    if in_str or stack:
        errors.append(f"{rel}: unterminated SNBT string or container")
        return False
    return True


def validate_ftb_quests(repo: Path, errors: list[str]) -> None:
    if (repo / "config" / "betterquesting").exists():
        errors.append("config/betterquesting: legacy BetterQuesting config directory must be removed")

    quests_root = repo / "config" / "ftbquests" / "quests"
    if not quests_root.is_dir():
        return

    data_file = quests_root / "data.snbt"
    groups_file = quests_root / "chapter_groups.snbt"
    chapters_dir = quests_root / "chapters"
    for req in (data_file, groups_file):
        if not req.is_file():
            errors.append(f"Missing FTB Quests file: {req.relative_to(repo).as_posix()}")
            return

    data_text = data_file.read_text(encoding="utf-8-sig")
    groups_text = groups_file.read_text(encoding="utf-8-sig")
    _check_snbt_balanced("config/ftbquests/quests/data.snbt", data_text, errors)
    _check_snbt_balanced("config/ftbquests/quests/chapter_groups.snbt", groups_text, errors)
    if re.search(r"(?<!\\)&\s", groups_text):
        errors.append("config/ftbquests/quests/chapter_groups.snbt: unescaped '&' before whitespace (use '\\\\&')")
    if not re.search(r"^\s*version:\s*13\b", data_text, re.MULTILINE):
        errors.append("config/ftbquests/quests/data.snbt: expected version: 13")

    hex_id_re = re.compile(r'id:\s*"([0-9A-Fa-f]{16})"')
    group_ids = set(hex_id_re.findall(groups_text))
    if not group_ids:
        errors.append("config/ftbquests/quests/chapter_groups.snbt: no chapter group IDs found")

    chapter_files = sorted(chapters_dir.glob("*.snbt")) if chapters_dir.is_dir() else []
    if not chapter_files:
        errors.append("config/ftbquests/quests/chapters: no chapter .snbt files found")
        return

    seen_ids: dict[str, str] = {}
    quest_ids: set[str] = set()
    dep_refs: list[tuple[str, str]] = []
    for ch_path in chapter_files:
        rel = ch_path.relative_to(repo).as_posix()
        text = ch_path.read_text(encoding="utf-8-sig")
        if not _check_snbt_balanced(rel, text, errors):
            continue
        if re.search(r"(?<!\\)&\s", text):
            errors.append(f"{rel}: unescaped '&' before whitespace (use '\\\\&')")
        fn_m = re.search(r'^\tfilename:\s*"([^"]+)"', text, re.MULTILINE)
        if not fn_m or fn_m.group(1) != ch_path.stem:
            errors.append(f"{rel}: filename field must match '{ch_path.stem}'")
        grp_m = re.search(r'^\tgroup:\s*"([0-9A-Fa-f]{16})"', text, re.MULTILINE)
        if not grp_m or grp_m.group(1) not in group_ids:
            errors.append(f"{rel}: chapter group ID missing or unknown")
        for id_match in hex_id_re.finditer(text):
            oid = id_match.group(1)
            if oid in seen_ids:
                errors.append(f"{rel}: duplicate FTB Quests ID '{oid}' (already in {seen_ids[oid]})")
            seen_ids[oid] = rel
        for q_match in re.finditer(r'^\t\t\{\n.*?^\t\t\tid:\s*"([0-9A-Fa-f]{16})"', text, re.MULTILINE | re.DOTALL):
            quest_ids.add(q_match.group(1))
        for dep_block in re.finditer(r"dependencies:\s*\[([^\]]*)\]", text, re.DOTALL):
            for dep_id in re.findall(r'"([0-9A-Fa-f]{16})"', dep_block.group(1)):
                dep_refs.append((rel, dep_id))

    for rel, dep_id in dep_refs:
        if dep_id not in quest_ids:
            errors.append(f"{rel}: dependency '{dep_id}' does not match any quest ID")


def validate_configs_and_datapacks(repo: Path, errors: list[str]) -> None:
    for root_name in ("config", "defaultconfigs", "datapacks", "tools"):
        root = repo / root_name
        if not root.is_dir():
            continue
        for path in sorted(root.rglob("*")):
            if not path.is_file():
                continue
            rel = path.relative_to(repo).as_posix()
            if path.suffix == ".toml":
                try:
                    tomllib.loads(path.read_text(encoding="utf-8-sig"))
                except (tomllib.TOMLDecodeError, UnicodeDecodeError) as exc:
                    errors.append(f"{rel}: invalid TOML ({exc})")
            elif path.suffix == ".json" or path.name == "pack.mcmeta":
                try:
                    raw = path.read_text(encoding="utf-8-sig")
                    if rel == "config/ftbbackups2.json":
                        raw = _strip_json_comments(raw)
                    json.loads(raw)
                except (json.JSONDecodeError, UnicodeDecodeError) as exc:
                    errors.append(f"{rel}: invalid JSON ({exc})")
            elif path.suffix == ".xbt":
                try:
                    with gzip.open(path, "rb") as gz:
                        if not gz.read():
                            errors.append(f"{rel}: empty XBT payload")
                except OSError as exc:
                    errors.append(f"{rel}: invalid gzip XBT ({exc})")

    sem_cfg = repo / "config" / "sem-common.toml"
    if sem_cfg.is_file():
        sem_data = tomllib.loads(sem_cfg.read_text(encoding="utf-8-sig"))
        general = sem_data.get("general_settings") or {}
        # Server sync flips this flag on dedicated servers; tracked repo must stay false for SP/client.
        if general.get("enableVillageGarrison") is not False:
            errors.append("config/sem-common.toml: tracked [general_settings].enableVillageGarrison must be false")

    dp_dir = repo / "datapacks"
    if dp_dir.is_dir():
        for pack in sorted(p for p in dp_dir.iterdir() if p.is_dir()):
            meta = pack / "pack.mcmeta"
            if not meta.is_file():
                errors.append(f"datapacks/{pack.name}: missing pack.mcmeta")
            else:
                mcmeta = json.loads(meta.read_text(encoding="utf-8-sig"))
                if (mcmeta.get("pack") or {}).get("pack_format") != 15:
                    errors.append(f"datapacks/{pack.name}/pack.mcmeta: expected pack_format 15 for MC 1.20.1")
            if not (pack / "data").is_dir():
                errors.append(f"datapacks/{pack.name}: missing data/ directory")

    validate_ftb_quests(repo, errors)


def validate_server_files_and_secrets(repo: Path, errors: list[str]) -> None:
    props = repo / "server" / "server.properties"
    if props.is_file():
        kv = {}
        for line in props.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            kv[k] = v
        if kv.get("online-mode") != "true":
            errors.append("server/server.properties: online-mode must be true")
        if kv.get("level-name") != "world":
            errors.append("server/server.properties: level-name must be world")

    for folder in ("server", "config", "defaultconfigs", "tools", ".github"):
        base = repo / folder
        if not base.is_dir():
            continue
        for path in sorted(base.rglob("*")):
            if not path.is_file() or path.suffix in {".jar", ".zip", ".xbt", ".webp", ".png"}:
                continue
            if path.relative_to(repo).as_posix().startswith("tools/ci/"):
                continue
            try:
                text = path.read_text(encoding="utf-8")
            except UnicodeDecodeError:
                continue
            rel = path.relative_to(repo).as_posix()
            for label, pattern in FORBIDDEN_PATTERNS:
                if pattern.search(text):
                    errors.append(f"{rel}: contains forbidden {label}")


def run_validation(repo: Path, log_dir: Path | None = None) -> tuple[bool, list[str], str]:
    errors: list[str] = []
    manifest = validate_manifest(repo, errors)
    if manifest is not None:
        validate_version_pins(repo, manifest, errors)
        validate_resourcepacks(repo, manifest, errors)
    validate_configs_and_datapacks(repo, errors)
    validate_server_files_and_secrets(repo, errors)

    summary_lines = [f"Validated repository: {repo}"]
    if manifest:
        summary_lines.append(
            f"Manifest: {manifest.get('name')} (MC {manifest.get('minecraft')}, "
            f"Forge {manifest.get('forge_version')}, {len(manifest.get('mods', []))} mods)"
        )
    if errors:
        summary_lines.append(f"FAILED with {len(errors)} error(s):")
        summary_lines.extend(f"  - {err}" for err in errors)
    else:
        summary_lines.append("PASSED: all manifest, hash, packaging, config, and datapack checks succeeded.")

    report = "\n".join(summary_lines) + "\n"
    if log_dir is not None:
        log_dir.mkdir(parents=True, exist_ok=True)
        (log_dir / "validate-pack.log").write_text(report, encoding="utf-8")
    return not errors, errors, report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=Path(__file__).resolve().parents[2], help="Repository root")
    parser.add_argument("--log-dir", type=Path, help="Optional directory to write validate-pack.log")
    args = parser.parse_args()

    ok, _, report = run_validation(args.repo.resolve(), args.log_dir)
    sys.stdout.write(report)
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
