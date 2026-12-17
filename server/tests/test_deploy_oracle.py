#!/usr/bin/env python3
"""Tests for Dundercraft Oracle deployment staging, no-op, apply, and rollback."""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
HELPER = REPO_ROOT / "server" / "deploy_sync.py"
DEPLOY_SH = REPO_ROOT / "server" / "deploy-oracle.sh"


def run_helper(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(HELPER), *args],
        check=True,
        text=True,
        capture_output=True,
    )


def make_jar(path: Path, content: bytes) -> str:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(content)
    return hashlib.sha512(content).hexdigest()


def build_fixture_repo(root: Path, mod_bytes: bytes = b"mod-v1") -> None:
    (root / "mods-local").mkdir(parents=True, exist_ok=True)
    (root / "config" / "ftbquests" / "quests").mkdir(parents=True, exist_ok=True)
    (root / "defaultconfigs").mkdir(parents=True, exist_ok=True)
    (root / "datapacks" / "pack1").mkdir(parents=True, exist_ok=True)
    (root / "resourcepacks").mkdir(parents=True, exist_ok=True)

    sha = make_jar(root / "mods-local" / "example-mod-1.0.jar", mod_bytes)
    client_sha = make_jar(root / "mods-local" / "client-only-1.0.jar", b"client-only")
    manifest = {
        "mods": [
            {"file": "example-mod-1.0.jar", "side": "both", "source": "local", "sha512": sha},
            {"file": "client-only-1.0.jar", "side": "client-only", "source": "local", "sha512": client_sha},
        ]
    }
    (root / "mods-manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    (root / "config" / "sem-common.toml").write_text(
        "[general_settings]\n\tenableVillageGarrison = false\n", encoding="utf-8"
    )
    (root / "config" / "ftbquests" / "quests" / "data.snbt").write_text("{ version: 13 }\n", encoding="utf-8")
    (root / "defaultconfigs" / "tacz-server.toml").write_text("dmg = 1.0\n", encoding="utf-8")
    (root / "datapacks" / "pack1" / "pack.mcmeta").write_text('{"pack":{"pack_format":15}}', encoding="utf-8")
    (root / "resourcepacks" / "Dundercraft-Required-Resources.zip").write_bytes(b"zip-v1")


def seed_live_server(repo: Path, server: Path, world: Path) -> None:
    (server / "mods").mkdir(parents=True, exist_ok=True)
    (server / "config" / "ftbquests" / "quests").mkdir(parents=True, exist_ok=True)
    (server / "defaultconfigs").mkdir(parents=True, exist_ok=True)
    (server / "datapacks-pending" / "pack1").mkdir(parents=True, exist_ok=True)
    (server / "server" / "assetsync" / "upload" / "packs").mkdir(parents=True, exist_ok=True)
    (world / "datapacks" / "pack1").mkdir(parents=True, exist_ok=True)
    (world / "region").mkdir(parents=True, exist_ok=True)

    shutil.copy2(repo / "mods-local" / "example-mod-1.0.jar", server / "mods" / "example-mod-1.0.jar")
    (server / "config" / "sem-common.toml").write_text(
        "[general_settings]\n\tenableVillageGarrison = true\n", encoding="utf-8"
    )
    # Simulate runtime mod re-serialization of quest SNBT without repo change.
    (server / "config" / "ftbquests" / "quests" / "data.snbt").write_text("{ version: 13, edited: true }\n", encoding="utf-8")
    shutil.copy2(repo / "defaultconfigs" / "tacz-server.toml", server / "defaultconfigs" / "tacz-server.toml")
    shutil.copy2(repo / "datapacks" / "pack1" / "pack.mcmeta", server / "datapacks-pending" / "pack1" / "pack.mcmeta")
    shutil.copy2(repo / "datapacks" / "pack1" / "pack.mcmeta", world / "datapacks" / "pack1" / "pack.mcmeta")
    shutil.copy2(
        repo / "resourcepacks" / "Dundercraft-Required-Resources.zip",
        server / "server" / "assetsync" / "upload" / "packs" / "Dundercraft-Required-Resources.zip",
    )

    # Host-local and world files that must never be overwritten.
    (server / "server.properties").write_text("motd=Oracle Live\nwhite-list=true\n", encoding="utf-8")
    (server / "whitelist.json").write_text('[{"name":"Billydog1234"}]', encoding="utf-8")
    (world / "region" / "r.0.0.mca").write_bytes(b"world-chunk-data")


class DeploySyncTests(unittest.TestCase):
    def test_repo_manifest_is_valid(self) -> None:
        res = run_helper("validate-manifest", "--repo-dir", str(REPO_ROOT))
        self.assertIn("Manifest OK:", res.stdout)

    def test_initial_noop_preserves_runtime_reformatted_configs_and_world(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            t = Path(tmp)
            baseline = t / "baseline"
            repo = t / "repo"
            server = t / "server"
            world = t / "world"
            stage = t / "stage"

            build_fixture_repo(baseline)
            shutil.copytree(baseline, repo)
            seed_live_server(baseline, server, world)

            res = run_helper(
                "plan-and-stage",
                "--repo-dir", str(repo),
                "--server-dir", str(server),
                "--world-dir", str(world),
                "--stage-dir", str(stage),
                "--baseline-repo-dir", str(baseline),
                "--skip-downloads",
            )
            plan = json.loads(res.stdout)
            self.assertFalse(plan["changed"])
            run_helper("record-noop", "--stage-dir", str(stage), "--server-dir", str(server), "--sha", "a" * 40)
            self.assertEqual((server / "config" / "ftbquests" / "quests" / "data.snbt").read_text(encoding="utf-8"), "{ version: 13, edited: true }\n")
            self.assertEqual((server / "server.properties").read_text(encoding="utf-8"), "motd=Oracle Live\nwhite-list=true\n")
            self.assertEqual((world / "region" / "r.0.0.mca").read_bytes(), b"world-chunk-data")

    def test_changed_files_apply_prunes_stale_and_preserves_host_local(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            t = Path(tmp)
            baseline = t / "baseline"
            repo = t / "repo"
            server = t / "server"
            world = t / "world"
            stage1 = t / "stage1"
            stage2 = t / "stage2"

            build_fixture_repo(baseline)
            seed_live_server(baseline, server, world)
            run_helper(
                "plan-and-stage",
                "--repo-dir", str(baseline),
                "--server-dir", str(server),
                "--world-dir", str(world),
                "--stage-dir", str(stage1),
                "--baseline-repo-dir", str(baseline),
                "--skip-downloads",
            )
            run_helper("record-noop", "--stage-dir", str(stage1), "--server-dir", str(server), "--sha", "1" * 40)

            # Next commit changes a config, adds a datapack, swaps local mod, removes pack1?
            shutil.copytree(baseline, repo)
            new_sha = make_jar(repo / "mods-local" / "example-mod-2.0.jar", b"mod-v2")
            (repo / "mods-local" / "example-mod-1.0.jar").unlink()
            (repo / "mods-manifest.json").write_text(
                json.dumps({"mods": [{"file": "example-mod-2.0.jar", "side": "both", "source": "local", "sha512": new_sha}]}),
                encoding="utf-8",
            )
            (repo / "config" / "sem-common.toml").write_text(
                "[general_settings]\n\tenableVillageGarrison = false\n\tdifficulty = \"ADVANCED\"\n",
                encoding="utf-8",
            )
            shutil.rmtree(repo / "datapacks" / "pack1")
            (repo / "datapacks" / "pack2").mkdir(parents=True)
            (repo / "datapacks" / "pack2" / "pack.mcmeta").write_text('{"pack":{"pack_format":15}}', encoding="utf-8")

            res = run_helper(
                "plan-and-stage",
                "--repo-dir", str(repo),
                "--server-dir", str(server),
                "--world-dir", str(world),
                "--stage-dir", str(stage2),
                "--skip-downloads",
            )
            plan = json.loads(res.stdout)
            self.assertTrue(plan["changed"])
            run_helper("apply", "--stage-dir", str(stage2), "--server-dir", str(server), "--world-dir", str(world), "--sha", "2" * 40)

            self.assertFalse((server / "mods" / "example-mod-1.0.jar").exists())
            self.assertTrue((server / "mods" / "example-mod-2.0.jar").is_file())
            self.assertIn("enableVillageGarrison = true", (server / "config" / "sem-common.toml").read_text(encoding="utf-8"))
            self.assertFalse((world / "datapacks" / "pack1" / "pack.mcmeta").exists())
            self.assertTrue((world / "datapacks" / "pack2" / "pack.mcmeta").is_file())
            # Unchanged runtime-reformatted SNBT preserved; host-local & world untouched.
            self.assertEqual((server / "config" / "ftbquests" / "quests" / "data.snbt").read_text(encoding="utf-8"), "{ version: 13, edited: true }\n")
            self.assertEqual((server / "server.properties").read_text(encoding="utf-8"), "motd=Oracle Live\nwhite-list=true\n")
            self.assertEqual((server / "whitelist.json").read_text(encoding="utf-8"), '[{"name":"Billydog1234"}]')
            self.assertEqual((world / "region" / "r.0.0.mca").read_bytes(), b"world-chunk-data")

            # Re-running on same SHA must now be a no-op.
            stage3 = t / "stage3"
            res3 = run_helper(
                "plan-and-stage",
                "--repo-dir", str(repo),
                "--server-dir", str(server),
                "--world-dir", str(world),
                "--stage-dir", str(stage3),
                "--skip-downloads",
            )
            self.assertFalse(json.loads(res3.stdout)["changed"])

    def test_backup_and_restore_recovers_managed_state(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            t = Path(tmp)
            repo = t / "repo"
            server = t / "server"
            world = t / "world"
            backup_dir = t / "backups" / "pre-test"

            build_fixture_repo(repo)
            seed_live_server(repo, server, world)

            run_helper(
                "backup",
                "--server-dir", str(server),
                "--world-dir", str(world),
                "--backup-dir", str(backup_dir),
            )
            self.assertTrue((backup_dir / "state.tar.gz").is_file())
            self.assertTrue((backup_dir / "state.tar.gz.sha256").is_file())

            # Corrupt managed files after backup, then restore.
            (server / "defaultconfigs" / "tacz-server.toml").write_text("broken\n", encoding="utf-8")
            (server / "mods" / "example-mod-1.0.jar").unlink()
            (world / "datapacks" / "pack1" / "pack.mcmeta").unlink()

            run_helper(
                "restore",
                "--server-dir", str(server),
                "--world-dir", str(world),
                "--backup-dir", str(backup_dir),
            )
            self.assertEqual((server / "defaultconfigs" / "tacz-server.toml").read_text(encoding="utf-8"), "dmg = 1.0\n")
            self.assertTrue((server / "mods" / "example-mod-1.0.jar").is_file())
            self.assertTrue((world / "datapacks" / "pack1" / "pack.mcmeta").is_file())
            self.assertEqual((world / "region" / "r.0.0.mca").read_bytes(), b"world-chunk-data")

    @unittest.skipIf(os.name == "nt", "POSIX shell/tar/fake-docker test runs on Linux CI")
    def test_deploy_oracle_sh_backup_and_rollback_on_unhealthy(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            t = Path(tmp)
            repo = t / "repo"
            server = t / "server"
            world = t / "world"
            backups = t / "backups"
            bin_dir = t / "bin"
            bin_dir.mkdir()
            state_file = t / "docker_state"
            state_file.write_text("running|healthy", encoding="utf-8")
            start_count = t / "start_count"
            start_count.write_text("0", encoding="utf-8")

            build_fixture_repo(repo)
            seed_live_server(repo, server, world)
            # Mutate repo config so deploy triggers update + restart.
            (repo / "defaultconfigs" / "tacz-server.toml").write_text("dmg = 2.0\n", encoding="utf-8")

            fake_docker = bin_dir / "docker"
            fake_docker.write_text(
                f"""#!/usr/bin/env bash
set -euo pipefail
STATE_FILE="{state_file}"
COUNT_FILE="{start_count}"
case "${{1:-}}" in
  inspect)
    cat "$STATE_FILE"
    ;;
  exec)
    echo "There are 0 of a max of 20 players online:"
    ;;
  logs)
    echo "Simulated boot failure"
    ;;
  stop)
    echo "stopped|none" > "$STATE_FILE"
    ;;
  start)
    n=$(($(cat "$COUNT_FILE") + 1))
    echo "$n" > "$COUNT_FILE"
    if [ "$n" -eq 1 ]; then
      echo "exited|unhealthy" > "$STATE_FILE"
    else
      echo "running|healthy" > "$STATE_FILE"
    fi
    ;;
  *)
    echo "Unexpected docker command: $*" >&2
    exit 97
    ;;
esac
""",
                encoding="utf-8",
            )
            fake_docker.chmod(0o755)

            env = os.environ.copy()
            env["PATH"] = f"{bin_dir}:{env['PATH']}"
            proc = subprocess.run(
                [
                    "bash",
                    str(DEPLOY_SH),
                    "--repo-dir", str(repo),
                    "--server-dir", str(server),
                    "--world-dir", str(world),
                    "--backup-root", str(backups),
                    "--sha", "3" * 40,
                    "--health-timeout", "10",
                    "--skip-downloads",
                ],
                env=env,
                text=True,
                capture_output=True,
            )
            self.assertNotEqual(proc.returncode, 0)
            self.assertIn("[ROLLBACK] Complete.", proc.stderr)
            # Rolled back to original dmg = 1.0 and container recovered to healthy.
            self.assertEqual((server / "defaultconfigs" / "tacz-server.toml").read_text(encoding="utf-8"), "dmg = 1.0\n")
            self.assertEqual(state_file.read_text(encoding="utf-8").strip(), "running|healthy")
            self.assertTrue(list(backups.glob("dundercraft-pre-3333333-*/state.tar.gz.sha256")))

    def test_ftbranks_existing_world_config_is_preserved(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            repo, server, world = root / "repo", root / "server", root / "world"
            build_fixture_repo(repo)
            (repo / "defaultconfigs" / "ftbessentials-server.snbt").write_text("cooldown: 60\n", encoding="utf-8")
            (repo / "defaultconfigs" / "ftbranks").mkdir(parents=True, exist_ok=True)
            (repo / "defaultconfigs" / "ftbranks" / "ranks.snbt").write_text("ftbessentials.tpa.cooldown: 0\n", encoding="utf-8")
            seed_live_server(repo, server, world)
            # FTB Ranks world config contains live rank policy. It can differ from
            # the template and must never be overwritten during an existing-world deploy.
            (server / "defaultconfigs" / "ftbranks").mkdir(parents=True, exist_ok=True)
            shutil.copy2(repo / "defaultconfigs" / "ftbranks" / "ranks.snbt", server / "defaultconfigs" / "ftbranks" / "ranks.snbt")
            live_ranks = world / "serverconfig" / "ftbranks" / "ranks.snbt"
            live_ranks.parent.mkdir(parents=True, exist_ok=True)
            live_ranks.write_text("member: { power: 1 }\nadmin: { power: 1000 }\n", encoding="utf-8")

            stage = root / "stage"
            plan = json.loads(
                run_helper(
                    "plan-and-stage",
                    "--repo-dir", str(repo),
                    "--server-dir", str(server),
                    "--world-dir", str(world),
                    "--stage-dir", str(stage),
                ).stdout
            )
            self.assertTrue(plan["changed"])
            self.assertNotIn("ftbranks/ranks.snbt", plan["groups"]["defaultconfigs"]["copy"])
            run_helper("apply", "--stage-dir", str(stage), "--server-dir", str(server), "--world-dir", str(world), "--sha", "4" * 40)
            run_helper("verify-live", "--repo-dir", str(repo), "--server-dir", str(server), "--world-dir", str(world))

            self.assertEqual((server / "defaultconfigs" / "ftbessentials-server.snbt").read_text(encoding="utf-8"), "cooldown: 60\n")
            self.assertEqual((world / "serverconfig" / "ftbessentials.snbt").read_text(encoding="utf-8"), "cooldown: 60\n")
            self.assertEqual((server / "defaultconfigs" / "ftbranks" / "ranks.snbt").read_text(encoding="utf-8"), "ftbessentials.tpa.cooldown: 0\n")
            self.assertEqual(live_ranks.read_text(encoding="utf-8"), "member: { power: 1 }\nadmin: { power: 1000 }\n")


if __name__ == "__main__":
    unittest.main()
