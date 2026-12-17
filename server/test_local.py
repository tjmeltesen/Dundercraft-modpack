"""Offline unit tests for server/sync_pack.py and server/local.py helpers."""

from __future__ import annotations

import sys

sys.dont_write_bytecode = True

import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parent))
import local as local_server  # noqa: E402
import sync_pack  # noqa: E402


class LocalServerTests(unittest.TestCase):
    def test_sync_pack_prunes_stale_mods_configs_and_sets_garrison(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            repo = root / "repo"
            srv = root / "srv"
            (repo / "mods-local").mkdir(parents=True)
            (repo / "config").mkdir(parents=True)
            (repo / "defaultconfigs").mkdir(parents=True)
            (repo / "datapacks" / "pack-a").mkdir(parents=True)
            (repo / "resourcepacks").mkdir(parents=True)

            jar_bytes = b"fake-jar-content"
            jar_sha = hashlib.sha512(jar_bytes).hexdigest()
            (repo / "mods-local" / "local-server.jar").write_bytes(jar_bytes)
            (repo / "mods-local" / "client-only.jar").write_bytes(b"client")
            (repo / "config" / "sem-common.toml").write_text(
                "[general_settings]\n\tenableVillageGarrison = false\n", encoding="utf-8"
            )
            (repo / "config" / "keep.toml").write_text("k=1\n", encoding="utf-8")
            (repo / "datapacks" / "pack-a" / "pack.mcmeta").write_text("{}", encoding="utf-8")
            (repo / "resourcepacks" / "Dundercraft-Required-Resources.zip").write_bytes(b"zip")

            manifest = {
                "minecraft": "1.20.1",
                "forge_version": "47.4.28",
                "mods": [
                    {
                        "slug": "srv-mod",
                        "file": "local-server.jar",
                        "sha512": jar_sha,
                        "side": "server-only",
                        "source": "local",
                    },
                    {
                        "slug": "cli-mod",
                        "file": "client-only.jar",
                        "sha512": hashlib.sha512(b"client").hexdigest(),
                        "side": "client-only",
                        "source": "local",
                    },
                ],
            }
            (repo / "mods-manifest.json").write_text(json.dumps(manifest), encoding="utf-8")

            # Seed stale files that must be removed on sync.
            (srv / "mods").mkdir(parents=True)
            (srv / "mods" / "stale.jar").write_bytes(b"old")
            (srv / "config").mkdir(parents=True)
            (srv / "config" / "removed.toml").write_text("old", encoding="utf-8")
            (srv / "config" / "firstaid-common.toml").write_text("legacy", encoding="utf-8")
            (srv / ".dundercraft-synced-files").write_text(
                "config/removed.toml\nconfig/keep.toml\n", encoding="utf-8"
            )
            (srv / "world").mkdir(parents=True)

            count = sync_pack.sync(repo, srv)
            self.assertEqual(count, 1)
            self.assertTrue((srv / "mods" / "local-server.jar").is_file())
            self.assertFalse((srv / "mods" / "stale.jar").exists())
            self.assertFalse((srv / "mods" / "client-only.jar").exists())
            self.assertFalse((srv / "config" / "removed.toml").exists())
            self.assertFalse((srv / "config" / "firstaid-common.toml").exists())
            self.assertIn(
                "enableVillageGarrison = true",
                (srv / "config" / "sem-common.toml").read_text(encoding="utf-8"),
            )
            self.assertTrue((srv / "world" / "datapacks" / "pack-a" / "pack.mcmeta").is_file())
            self.assertTrue(
                (srv / "server" / "assetsync" / "upload" / "packs" / "Dundercraft-Required-Resources.zip").is_file()
            )

    def test_backup_and_reset_preserve_server_files(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            srv = Path(tmp) / "srv"
            (srv / "world" / "region").mkdir(parents=True)
            (srv / "world" / "level.dat").write_bytes(b"save")
            (srv / "mods").mkdir(parents=True)
            (srv / "mods" / "keep.jar").write_bytes(b"mod")
            (srv / "server.properties").write_text("level-name=world\nserver-port=25565\n", encoding="utf-8")

            ns = local_server.argparse.Namespace(dir=str(srv), no_backup=False, full=False)
            self.assertEqual(local_server._cmd_backup(ns), 0)
            manual_zips = list((srv / "backups").glob("manual-*.zip"))
            self.assertEqual(len(manual_zips), 1)
            with ZipFile(manual_zips[0]) as zf:
                self.assertIn("level.dat", zf.namelist())

            self.assertEqual(local_server._cmd_reset(ns), 0)
            self.assertFalse((srv / "world").exists())
            self.assertTrue((srv / "mods" / "keep.jar").is_file())
            self.assertTrue((srv / "server.properties").is_file())
            self.assertEqual(len(list((srv / "backups").glob("pre-reset-*.zip"))), 1)

            ns_full = local_server.argparse.Namespace(dir=str(srv), no_backup=False, full=True)
            self.assertEqual(local_server._cmd_reset(ns_full), 0)
            self.assertFalse(srv.exists())


if __name__ == "__main__":
    unittest.main()
