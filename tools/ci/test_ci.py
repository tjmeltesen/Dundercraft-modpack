"""Unit tests for Dundercraft CI validation and smoke-test harnesses."""

from __future__ import annotations

import hashlib
import json
import shutil
import socket
import sys
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile, ZipInfo

sys.path.insert(0, str(Path(__file__).resolve().parent))
import smoke_server  # noqa: E402
import validate_pack  # noqa: E402

REPO_ROOT = Path(__file__).resolve().parents[2]

MOCK_SERVER_CODE = """
import json, socket, struct, sys, threading

mode, port_str = sys.argv[1], sys.argv[2]
port = int(port_str)

def varint(v):
    out = bytearray()
    while True:
        b = v & 0x7F
        v >>= 7
        if v:
            b |= 0x80
        out.append(b)
        if not v:
            return bytes(out)

if mode == "fail":
    print("[main/ERROR]: Mod loading has failed", flush=True)
    sys.exit(2)

srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
srv.bind(("127.0.0.1", port))
srv.listen(4)

def serve():
    while True:
        try:
            conn, _ = srv.accept()
        except OSError:
            break
        with conn:
            conn.recv(4096)
            payload = json.dumps({"version": {"name": "1.20.1", "protocol": 763}, "players": {"max": 20, "online": 0}}).encode()
            inner = b"\\x00" + varint(len(payload)) + payload
            conn.sendall(varint(len(inner)) + inner)

threading.Thread(target=serve, daemon=True).start()
print('[Server thread/INFO]: Done (0.05s)! For help, type "help"', flush=True)
for line in sys.stdin:
    cmd = line.strip()
    if cmd == "list":
        print("[Server thread/INFO]: There are 0 of a max of 20 players online:", flush=True)
    elif cmd == "stop":
        print("[Server thread/INFO]: Stopping the server", flush=True)
        srv.close()
        break
"""


def _build_valid_fixture(root: Path) -> None:
    (root / "mods-local").mkdir(parents=True)
    (root / "resourcepacks").mkdir(parents=True)
    (root / "config").mkdir(parents=True)
    (root / "defaultconfigs").mkdir(parents=True)
    (root / "datapacks" / "testpack" / "data" / "test" / "tags").mkdir(parents=True)
    (root / "server").mkdir(parents=True)

    jar_path = root / "mods-local" / "example-server-1.0.0.jar"
    with ZipFile(jar_path, "w") as zf:
        zf.writestr("META-INF/mods.toml", 'modLoader="javafml"\n')
    jar_bytes = jar_path.read_bytes()

    rp_path = root / "resourcepacks" / "Dundercraft-Required-Resources.zip"
    with ZipFile(rp_path, "w") as zf:
        zf.writestr("pack.mcmeta", json.dumps({"pack": {"pack_format": 15, "description": "test"}}))
    rp_bytes = rp_path.read_bytes()

    manifest = {
        "name": "Fixture",
        "minecraft": "1.20.1",
        "loader": "forge",
        "forge_version": "47.4.28",
        "mods": [
            {
                "slug": "example-server",
                "file": "example-server-1.0.0.jar",
                "sha1": hashlib.sha1(jar_bytes).hexdigest(),
                "sha512": hashlib.sha512(jar_bytes).hexdigest(),
                "size": len(jar_bytes),
                "side": "server-only",
                "source": "local",
            }
        ],
        "resourcepacks": [
            {
                "slug": "dundercraft-required-resources",
                "file": "Dundercraft-Required-Resources.zip",
                "sha1": hashlib.sha1(rp_bytes).hexdigest(),
                "sha512": hashlib.sha512(rp_bytes).hexdigest(),
                "size": len(rp_bytes),
                "required": True,
            }
        ],
        "required_resource_pack": {
            "file": "Dundercraft-Required-Resources.zip",
            "sha1": hashlib.sha1(rp_bytes).hexdigest(),
        },
    }
    (root / "mods-manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    (root / "server" / "install-oracle.sh").write_text('MC_VER="1.20.1"\nFORGE_VER="47.4.28"\n', encoding="utf-8")
    (root / "server" / "server.properties").write_text("online-mode=true\nlevel-name=world\n", encoding="utf-8")
    (root / "config" / "sem-common.toml").write_text("[general_settings]\nenableVillageGarrison = false\n", encoding="utf-8")
    (root / "datapacks" / "testpack" / "pack.mcmeta").write_text(
        json.dumps({"pack": {"pack_format": 15, "description": "dp"}}), encoding="utf-8"
    )


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class ValidatePackTests(unittest.TestCase):
    def test_real_repo_passes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            log_dir = Path(tmp) / "logs"
            ok, errors, _ = validate_pack.run_validation(REPO_ROOT, log_dir)
            self.assertTrue(ok, f"Expected real repo to pass, got: {errors}")
            self.assertTrue((log_dir / "validate-pack.log").is_file())

    def test_intentional_hash_mismatch_fails_and_logs(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp) / "repo"
            logs = Path(tmp) / "logs"
            _build_valid_fixture(repo)
            ok, errors, _ = validate_pack.run_validation(repo, logs)
            self.assertTrue(ok, errors)

            manifest = json.loads((repo / "mods-manifest.json").read_text(encoding="utf-8"))
            manifest["mods"][0]["sha512"] = "0" * 128
            (repo / "mods-manifest.json").write_text(json.dumps(manifest), encoding="utf-8")

            ok, errors, _ = validate_pack.run_validation(repo, logs)
            self.assertFalse(ok)
            self.assertTrue(any("size/hash mismatch" in e for e in errors))
            self.assertIn("FAILED", (logs / "validate-pack.log").read_text(encoding="utf-8"))

    def test_intentional_packaging_and_config_mistakes_fail(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp) / "repo"
            _build_valid_fixture(repo)
            # Orphan jar, bad TOML, and unsafe tracked garrison flag.
            (repo / "mods-local" / "orphan.jar").write_bytes(b"not-a-manifest-mod")
            (repo / "config" / "broken.toml").write_text("[broken\n", encoding="utf-8")
            (repo / "config" / "sem-common.toml").write_text("[general_settings]\nenableVillageGarrison = true\n", encoding="utf-8")

            ok, errors, _ = validate_pack.run_validation(repo)
            self.assertFalse(ok)
            joined = "\n".join(errors)
            self.assertIn("orphan jar", joined)
            self.assertIn("invalid TOML", joined)
            self.assertIn("enableVillageGarrison", joined)

    def test_intentional_backslash_resourcepack_fails(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp) / "repo"
            _build_valid_fixture(repo)
            rp_path = repo / "resourcepacks" / "Dundercraft-Required-Resources.zip"
            with ZipFile(rp_path, "w") as zf:
                zf.writestr("pack.mcmeta", json.dumps({"pack": {"pack_format": 15, "description": "test"}}))
                bad_entry = ZipInfo("assets/minecraft/test.png")
                bad_entry.filename = "assets\\minecraft\\test.png"
                zf.writestr(bad_entry, b"png")
            rp_bytes = rp_path.read_bytes()
            manifest = json.loads((repo / "mods-manifest.json").read_text(encoding="utf-8"))
            manifest["resourcepacks"][0]["size"] = len(rp_bytes)
            manifest["resourcepacks"][0]["sha1"] = hashlib.sha1(rp_bytes).hexdigest()
            manifest["resourcepacks"][0]["sha512"] = hashlib.sha512(rp_bytes).hexdigest()
            manifest["required_resource_pack"]["sha1"] = hashlib.sha1(rp_bytes).hexdigest()
            (repo / "mods-manifest.json").write_text(json.dumps(manifest), encoding="utf-8")

            ok, errors, _ = validate_pack.run_validation(repo)
            self.assertFalse(ok)
            self.assertTrue(any("backslash" in e for e in errors))

    def test_intentional_ftb_quests_and_legacy_bq_mistakes_fail(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp) / "repo"
            _build_valid_fixture(repo)
            (repo / "config" / "betterquesting").mkdir(parents=True)
            qdir = repo / "config" / "ftbquests" / "quests" / "chapters"
            qdir.mkdir(parents=True)
            (repo / "config" / "ftbquests" / "quests" / "data.snbt").write_text("{\n\tversion: 13\n}\n", encoding="utf-8")
            (repo / "config" / "ftbquests" / "quests" / "chapter_groups.snbt").write_text(
                '{\n\tchapter_groups: [{ id: "1000000000000001", title: "Main & More" }]\n}\n', encoding="utf-8"
            )
            (qdir / "start.snbt").write_text(
                '{\n\tfilename: "start"\n\tgroup: "1000000000000001"\n\tid: "2000000000000001"\n\tquests: [\n\t\t{\n\t\t\tdependencies: ["9999999999999999"]\n\t\t\tid: "3000000000000001"\n\t\t}\n\t]\n}\n',
                encoding="utf-8",
            )
            ok, errors, _ = validate_pack.run_validation(repo)
            self.assertFalse(ok)
            joined = "\n".join(errors)
            self.assertIn("legacy BetterQuesting", joined)
            self.assertIn("9999999999999999", joined)
            self.assertIn("unescaped '&' before whitespace", joined)


class SmokeHarnessTests(unittest.TestCase):
    def test_staging_deploy_verify_passes_and_records_manifest(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            repo = root / "repo"
            server_dir = root / "work" / "server"
            log_dir = root / "logs"
            _build_valid_fixture(repo)
            shutil.copy2(REPO_ROOT / "server" / "deploy_sync.py", repo / "server" / "deploy_sync.py")
            shutil.copy2(REPO_ROOT / "server" / "deploy-oracle.sh", repo / "server" / "deploy-oracle.sh")

            res = smoke_server.verify_staging_deploy(
                repo=repo,
                server_dir=server_dir,
                log_dir=log_dir,
                deploy_sha="a" * 40,
                skip_downloads=True,
            )
            self.assertTrue(res["ok"], res)
            self.assertEqual(res["deployed_mods"], 1)
            self.assertEqual((server_dir / ".dundercraft-deployed-sha").read_text(encoding="utf-8").strip(), "a" * 40)
            self.assertIn("enableVillageGarrison = true", (server_dir / "config" / "sem-common.toml").read_text(encoding="utf-8"))
            self.assertTrue((log_dir / "deploy-verify.log").is_file())
            self.assertTrue((log_dir / "deployed-manifest.json").is_file())

    def test_staging_deploy_verify_fails_on_hash_mismatch_and_keeps_logs(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            repo = root / "repo"
            server_dir = root / "work" / "server"
            log_dir = root / "logs"
            _build_valid_fixture(repo)
            shutil.copy2(REPO_ROOT / "server" / "deploy_sync.py", repo / "server" / "deploy_sync.py")
            shutil.copy2(REPO_ROOT / "server" / "deploy-oracle.sh", repo / "server" / "deploy-oracle.sh")

            manifest = json.loads((repo / "mods-manifest.json").read_text(encoding="utf-8"))
            manifest["mods"][0]["sha512"] = "0" * 128
            (repo / "mods-manifest.json").write_text(json.dumps(manifest), encoding="utf-8")

            res = smoke_server.verify_staging_deploy(
                repo=repo,
                server_dir=server_dir,
                log_dir=log_dir,
                deploy_sha="b" * 40,
                skip_downloads=True,
            )
            self.assertFalse(res["ok"])
            self.assertTrue(res["error"])
            self.assertIn("FAILED", (log_dir / "deploy-verify.log").read_text(encoding="utf-8"))

    def test_smoke_harness_boot_status_clean_stop(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            mock_script = root / "mock_server.py"
            mock_script.write_text(MOCK_SERVER_CODE, encoding="utf-8")
            port = _free_port()
            log_dir = root / "logs"
            res = smoke_server.run_smoke(
                repo=REPO_ROOT,
                work_dir=root / "work",
                log_dir=log_dir,
                port=port,
                boot_timeout=15,
                shutdown_timeout=10,
                server_cmd=[sys.executable, str(mock_script), "ok", str(port)],
            )
            self.assertTrue(res["ok"], res)
            self.assertTrue(res["list_ok"])
            self.assertEqual(res["exit_code"], 0)
            self.assertEqual(res["slp"]["version"]["name"], "1.20.1")
            self.assertTrue((log_dir / "server-console.log").is_file())
            self.assertTrue((log_dir / "status.json").is_file())

    def test_smoke_harness_retains_logs_on_failure(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            mock_script = root / "mock_server.py"
            mock_script.write_text(MOCK_SERVER_CODE, encoding="utf-8")
            port = _free_port()
            log_dir = root / "logs"
            res = smoke_server.run_smoke(
                repo=REPO_ROOT,
                work_dir=root / "work",
                log_dir=log_dir,
                port=port,
                boot_timeout=15,
                shutdown_timeout=10,
                server_cmd=[sys.executable, str(mock_script), "fail", str(port)],
            )
            self.assertFalse(res["ok"])
            self.assertIn("Mod loading has failed", res["error"])
            self.assertIn("Mod loading has failed", (log_dir / "server-console.log").read_text(encoding="utf-8"))
            self.assertTrue((log_dir / "status.json").is_file())


if __name__ == "__main__":
    unittest.main()
