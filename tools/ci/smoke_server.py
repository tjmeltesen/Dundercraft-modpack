"""Bounded, isolated headless Forge server boot, status, and clean shutdown test."""

from __future__ import annotations

import argparse
import json
import os
import queue
import re
import shlex
import shutil
import socket
import struct
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

DONE_RE = re.compile(r'Done \([^)]+\)! For help, type "help"')
LIST_RE = re.compile(r"There are \d+ of a max of \d+ players online")
FATAL_MARKERS = (
    "Mod loading has failed",
    "Failed to start the minecraft server",
    "Missing or unsupported mandatory dependencies",
    "Fatal errors were detected",
)


def _varint_pack(value: int) -> bytes:
    out = bytearray()
    while True:
        byte = value & 0x7F
        value >>= 7
        if value:
            byte |= 0x80
        out.append(byte)
        if not value:
            return bytes(out)


def _read_varint(sock: socket.socket) -> int:
    num = 0
    for i in range(5):
        raw = sock.recv(1)
        if not raw:
            raise ConnectionError("Unexpected EOF reading VarInt")
        b = raw[0]
        num |= (b & 0x7F) << (7 * i)
        if not (b & 0x80):
            return num
    raise ValueError("VarInt too long")


def query_mc_status(host: str, port: int, timeout: float = 10.0) -> dict:
    """Query Minecraft Server List Ping (SLP) status JSON over TCP."""
    host_bytes = host.encode("utf-8")
    handshake = (
        b"\x00"
        + _varint_pack(763)
        + _varint_pack(len(host_bytes))
        + host_bytes
        + struct.pack(">H", port)
        + _varint_pack(1)
    )
    with socket.create_connection((host, port), timeout=timeout) as sock:
        sock.settimeout(timeout)
        sock.sendall(_varint_pack(len(handshake)) + handshake)
        sock.sendall(b"\x01\x00")
        _ = _read_varint(sock)
        packet_id = _read_varint(sock)
        if packet_id != 0:
            raise ValueError(f"Unexpected SLP packet id {packet_id}")
        str_len = _read_varint(sock)
        buf = bytearray()
        while len(buf) < str_len:
            chunk = sock.recv(str_len - len(buf))
            if not chunk:
                raise ConnectionError("Truncated SLP JSON payload")
            buf.extend(chunk)
    return json.loads(buf.decode("utf-8"))


def _patch_server_properties(path: Path, port: int) -> None:
    overrides = {
        "online-mode": "false",
        "server-port": str(port),
        "max-tick-time": "120000",
        "enable-rcon": "false",
    }
    lines = path.read_text(encoding="utf-8").splitlines() if path.is_file() else []
    seen: set[str] = set()
    updated: list[str] = []
    for line in lines:
        if line.strip() and not line.startswith("#") and "=" in line:
            key, _ = line.split("=", 1)
            if key in overrides:
                updated.append(f"{key}={overrides[key]}")
                seen.add(key)
                continue
        updated.append(line)
    for key, val in overrides.items():
        if key not in seen:
            updated.append(f"{key}={val}")
    path.write_text("\n".join(updated) + "\n", encoding="utf-8")


def _seed_cache(cache_dir: Path | None, server_dir: Path) -> None:
    if not cache_dir:
        return
    cached_libs = cache_dir / "libraries"
    if (cached_libs / "net/minecraftforge/forge").is_dir():
        shutil.copytree(cached_libs, server_dir / "libraries", dirs_exist_ok=True)
    cached_mods = cache_dir / "mods"
    if cached_mods.is_dir():
        dest_mods = server_dir / "mods"
        dest_mods.mkdir(parents=True, exist_ok=True)
        for jar in cached_mods.glob("*.jar"):
            shutil.copy2(jar, dest_mods / jar.name)


def _save_cache(cache_dir: Path | None, server_dir: Path) -> None:
    if not cache_dir:
        return
    cache_dir.mkdir(parents=True, exist_ok=True)
    if (server_dir / "libraries").is_dir():
        shutil.copytree(server_dir / "libraries", cache_dir / "libraries", dirs_exist_ok=True)
    if (server_dir / "mods").is_dir():
        dest_mods = cache_dir / "mods"
        dest_mods.mkdir(parents=True, exist_ok=True)
        for jar in (server_dir / "mods").glob("*.jar"):
            shutil.copy2(jar, dest_mods / jar.name)


def _install_server(repo: Path, server_dir: Path, log_dir: Path, cache_dir: Path | None) -> None:
    _seed_cache(cache_dir, server_dir)
    install_log = log_dir / "install.log"
    proc = subprocess.run(
        ["bash", str(repo / "server" / "install-oracle.sh"), str(server_dir)],
        cwd=repo,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    install_log.write_text(proc.stdout, encoding="utf-8")
    if proc.returncode != 0:
        if "403" in proc.stdout or "Cloudflare" in proc.stdout:
            raise RuntimeError(
                f"install-oracle.sh failed (possible CDN/Cloudflare 403 gate on runner IP); see {install_log}"
            )
        raise RuntimeError(f"install-oracle.sh failed with exit {proc.returncode}; see {install_log}")
    _save_cache(cache_dir, server_dir)

    pending_dp = server_dir / "datapacks-pending"
    if pending_dp.is_dir():
        world_dp = server_dir / "world" / "datapacks"
        world_dp.mkdir(parents=True, exist_ok=True)
        shutil.copytree(pending_dp, world_dp, dirs_exist_ok=True)


def _terminate_proc(proc: subprocess.Popen[str]) -> None:
    if proc.poll() is not None:
        return
    try:
        if os.name == "posix":
            os.killpg(proc.pid, 15)
        else:
            proc.terminate()
        proc.wait(timeout=10)
    except Exception:
        try:
            if os.name == "posix":
                os.killpg(proc.pid, 9)
            else:
                proc.kill()
        except Exception:
            pass


def _resolve_git_sha(repo: Path) -> str:
    proc = subprocess.run(
        ["git", "-C", str(repo), "rev-parse", "HEAD"],
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        text=True,
    )
    return proc.stdout.strip() if proc.returncode == 0 else ""


def _run_logged_cmd(cmd: list[str], cwd: Path, log_chunks: list[str], deploy_log: Path, label: str) -> None:
    proc = subprocess.run(
        cmd,
        cwd=cwd,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    log_chunks.append(proc.stdout)
    if proc.returncode != 0:
        raise RuntimeError(f"{label} failed with exit {proc.returncode}; see {deploy_log}")


def verify_staging_deploy(
    repo: Path,
    server_dir: Path,
    log_dir: Path,
    deploy_sha: str = "",
    skip_downloads: bool = False,
) -> dict:
    """Verify staged server payload using production deploy_oracle/deploy_sync logic."""
    log_dir.mkdir(parents=True, exist_ok=True)
    deploy_log = log_dir / "deploy-verify.log"
    world_dir = server_dir / "world"
    world_dir.mkdir(parents=True, exist_ok=True)
    backups_dir = server_dir.parent / "backups"
    backups_dir.mkdir(parents=True, exist_ok=True)
    stage_dir = server_dir.parent / "stage"

    result: dict = {
        "ok": False,
        "deploy_sha": deploy_sha,
        "deployed_mods": 0,
        "error": None,
    }

    deploy_sh = repo / "server" / "deploy-oracle.sh"
    deploy_py = repo / "server" / "deploy_sync.py"
    log_chunks: list[str] = []
    sha_args = ["--sha", deploy_sha] if deploy_sha else []

    try:
        if os.name == "posix" and deploy_sh.is_file():
            cmd = [
                "bash",
                str(deploy_sh),
                "--repo-dir",
                str(repo),
                "--server-dir",
                str(server_dir),
                "--world-dir",
                str(world_dir),
                "--backup-root",
                str(backups_dir),
                "--no-docker",
                *sha_args,
                *(["--skip-downloads"] if skip_downloads else []),
            ]
            _run_logged_cmd(cmd, repo, log_chunks, deploy_log, "deploy-oracle.sh --no-docker")
        else:
            _run_logged_cmd(
                [sys.executable, str(deploy_py), "validate-manifest", "--repo-dir", str(repo)],
                repo,
                log_chunks,
                deploy_log,
                "deploy_sync.py validate-manifest",
            )
            _run_logged_cmd(
                [
                    sys.executable,
                    str(deploy_py),
                    "plan-and-stage",
                    "--repo-dir",
                    str(repo),
                    "--server-dir",
                    str(server_dir),
                    "--world-dir",
                    str(world_dir),
                    "--stage-dir",
                    str(stage_dir),
                    *(["--skip-downloads"] if skip_downloads else []),
                ],
                repo,
                log_chunks,
                deploy_log,
                "deploy_sync.py plan-and-stage",
            )
            plan = json.loads((stage_dir / "plan.json").read_text(encoding="utf-8"))
            subcmd = "apply" if plan.get("changed") else "record-noop"
            apply_cmd = [
                sys.executable,
                str(deploy_py),
                subcmd,
                "--stage-dir",
                str(stage_dir),
                "--server-dir",
                str(server_dir),
                *(["--world-dir", str(world_dir)] if subcmd == "apply" else []),
                *sha_args,
            ]
            _run_logged_cmd(apply_cmd, repo, log_chunks, deploy_log, f"deploy_sync.py {subcmd}")
            _run_logged_cmd(
                [
                    sys.executable,
                    str(deploy_py),
                    "verify-live",
                    "--repo-dir",
                    str(repo),
                    "--server-dir",
                    str(server_dir),
                    "--world-dir",
                    str(world_dir),
                ],
                repo,
                log_chunks,
                deploy_log,
                "deploy_sync.py verify-live",
            )

        deployed_manifest_path = server_dir / ".dundercraft-deployed-manifest.json"
        if not deployed_manifest_path.is_file():
            raise RuntimeError(f"Missing deployed manifest marker: {deployed_manifest_path}")
        deployed_manifest = json.loads(deployed_manifest_path.read_text(encoding="utf-8"))
        repo_manifest = json.loads((repo / "mods-manifest.json").read_text(encoding="utf-8"))
        expected_mods = sum(1 for m in repo_manifest.get("mods", []) if m.get("side") in ("both", "server-only"))
        actual_mods = len(deployed_manifest.get("mods") or {})
        if actual_mods != expected_mods:
            raise RuntimeError(f"Deployed manifest mod count {actual_mods} != expected {expected_mods}")
        shutil.copy2(deployed_manifest_path, log_dir / "deployed-manifest.json")

        sha_marker = server_dir / ".dundercraft-deployed-sha"
        recorded_sha = sha_marker.read_text(encoding="utf-8").strip() if sha_marker.is_file() else ""
        if deploy_sha and recorded_sha != deploy_sha:
            raise RuntimeError(f"Deployed SHA marker {recorded_sha!r} != expected {deploy_sha!r}")

        result["deploy_sha"] = recorded_sha or deploy_sha
        result["deployed_mods"] = actual_mods
        result["ok"] = True
        log_chunks.append(
            f"Staging deploy verification OK: mods={actual_mods}, sha={result['deploy_sha'] or 'none'}\n"
        )
    except Exception as exc:
        result["error"] = str(exc)
        log_chunks.append(f"Staging deploy verification FAILED: {exc}\n")
    finally:
        deploy_log.write_text("".join(log_chunks), encoding="utf-8")

    return result


def run_smoke(
    repo: Path,
    work_dir: Path,
    log_dir: Path,
    port: int,
    boot_timeout: int,
    shutdown_timeout: int,
    cache_dir: Path | None = None,
    server_cmd: list[str] | None = None,
    deploy_sha: str = "",
) -> dict:
    log_dir.mkdir(parents=True, exist_ok=True)
    server_dir = work_dir / "server"
    server_dir.mkdir(parents=True, exist_ok=True)

    status: dict = {
        "ok": False,
        "deploy_ok": server_cmd is not None,
        "deploy_sha": deploy_sha,
        "deployed_mods": 0,
        "port": port,
        "boot_seconds": None,
        "slp": None,
        "list_ok": False,
        "exit_code": None,
        "error": None,
    }

    if server_cmd is None:
        try:
            _install_server(repo, server_dir, log_dir, cache_dir)
            deploy_res = verify_staging_deploy(repo, server_dir, log_dir, deploy_sha=deploy_sha)
            status["deploy_ok"] = deploy_res["ok"]
            status["deploy_sha"] = deploy_res["deploy_sha"]
            status["deployed_mods"] = deploy_res["deployed_mods"]
            if not deploy_res["ok"]:
                raise RuntimeError(deploy_res["error"] or "Staging deploy verification failed")
        except Exception as exc:
            status["error"] = str(exc)
            (log_dir / "status.json").write_text(json.dumps(status, indent=2) + "\n", encoding="utf-8")
            return status
        _patch_server_properties(server_dir / "server.properties", port)
        cmd = ["bash", str(server_dir / "start.sh")]
    else:
        cmd = server_cmd

    console_log = log_dir / "server-console.log"
    popen_kwargs: dict = {
        "cwd": server_dir,
        "stdin": subprocess.PIPE,
        "stdout": subprocess.PIPE,
        "stderr": subprocess.STDOUT,
        "text": True,
        "encoding": "utf-8",
        "errors": "replace",
        "bufsize": 1,
    }
    if os.name == "posix":
        popen_kwargs["start_new_session"] = True

    line_queue: queue.Queue[str | None] = queue.Queue()
    proc = subprocess.Popen(cmd, **popen_kwargs)

    def _reader() -> None:
        assert proc.stdout is not None
        with console_log.open("w", encoding="utf-8") as fh:
            for line in proc.stdout:
                fh.write(line)
                fh.flush()
                line_queue.put(line)
        line_queue.put(None)

    reader_thread = threading.Thread(target=_reader, daemon=True)
    reader_thread.start()

    start_ts = time.monotonic()
    try:
        booted = False
        while True:
            remaining = boot_timeout - (time.monotonic() - start_ts)
            if remaining <= 0:
                raise TimeoutError(f"Server did not reach Done within {boot_timeout}s")
            try:
                line = line_queue.get(timeout=min(1.0, remaining))
            except queue.Empty:
                if proc.poll() is not None:
                    raise RuntimeError(f"Server exited early with code {proc.returncode} before Done")
                continue
            if line is None:
                raise RuntimeError(f"Server output closed early (exit={proc.poll()}) before Done")
            if any(marker in line for marker in FATAL_MARKERS):
                raise RuntimeError(f"Fatal server log detected: {line.strip()}")
            if DONE_RE.search(line):
                booted = True
                status["boot_seconds"] = round(time.monotonic() - start_ts, 2)
                break

        if booted:
            # Forge mods (e.g. VillageSpawn) run ServerStartingEvent after Done; allow up to 60s for SLP players readiness.
            slp_deadline = min(start_ts + boot_timeout, time.monotonic() + 60.0)
            while True:
                try:
                    slp = query_mc_status("127.0.0.1", port, timeout=10.0)
                    status["slp"] = slp
                    if isinstance(slp, dict) and "players" in slp:
                        break
                except OSError as exc:
                    if time.monotonic() >= slp_deadline:
                        raise RuntimeError(f"SLP connection failed after Done: {exc}") from exc
                if time.monotonic() >= slp_deadline:
                    raise RuntimeError(f"SLP never became ready (last payload: {status['slp']!r})")
                time.sleep(0.5)
            assert proc.stdin is not None
            proc.stdin.write("list\n")
            proc.stdin.flush()

            # VillageSpawn relocates spawn on first load; allow up to 45s for Lost Cities chunk gen before 'list' runs.
            list_deadline = time.monotonic() + 45.0
            while time.monotonic() < list_deadline:
                try:
                    line = line_queue.get(timeout=0.5)
                except queue.Empty:
                    continue
                if line is None:
                    break
                if LIST_RE.search(line):
                    status["list_ok"] = True
                    break
            if not status["list_ok"]:
                raise RuntimeError("Server did not respond to 'list' console command")

            proc.stdin.write("stop\n")
            proc.stdin.flush()
            rc = proc.wait(timeout=shutdown_timeout)
            status["exit_code"] = rc
            if rc != 0:
                raise RuntimeError(f"Server exited with non-zero code {rc} after stop")
            status["ok"] = True
    except Exception as exc:
        status["error"] = str(exc)
        _terminate_proc(proc)
        if status["exit_code"] is None:
            status["exit_code"] = proc.poll()
    finally:
        if proc.stdin and not proc.stdin.closed:
            proc.stdin.close()
        reader_thread.join(timeout=5)
        if proc.stdout and not proc.stdout.closed:
            proc.stdout.close()
        latest_log = server_dir / "logs" / "latest.log"
        if latest_log.is_file():
            shutil.copy2(latest_log, log_dir / "latest.log")
        crash_dir = server_dir / "crash-reports"
        if crash_dir.is_dir():
            shutil.copytree(crash_dir, log_dir / "crash-reports", dirs_exist_ok=True)
        (log_dir / "status.json").write_text(json.dumps(status, indent=2) + "\n", encoding="utf-8")

    return status


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=Path(__file__).resolve().parents[2])
    parser.add_argument("--work-dir", type=Path)
    parser.add_argument("--log-dir", type=Path)
    parser.add_argument("--cache-dir", type=Path)
    parser.add_argument("--port", type=int, default=25565)
    parser.add_argument("--timeout", type=int, default=360)
    parser.add_argument("--shutdown-timeout", type=int, default=60)
    parser.add_argument("--sha", default="", help="Candidate commit SHA recorded in staging deploy markers")
    parser.add_argument("--server-cmd", help="Optional override command for smoke harness self-tests")
    args = parser.parse_args()

    repo = args.repo.resolve()
    deploy_sha = args.sha or _resolve_git_sha(repo)
    server_cmd = shlex.split(args.server_cmd) if args.server_cmd else None

    if args.work_dir:
        work_dir = args.work_dir.resolve()
        log_dir = (args.log_dir or (work_dir / "logs")).resolve()
        res = run_smoke(repo, work_dir, log_dir, args.port, args.timeout, args.shutdown_timeout, args.cache_dir, server_cmd, deploy_sha)
    else:
        with tempfile.TemporaryDirectory(prefix="dundercraft-smoke-") as tmp:
            work_dir = Path(tmp)
            log_dir = (args.log_dir or (Path.cwd() / "artifacts" / "smoke")).resolve()
            res = run_smoke(repo, work_dir, log_dir, args.port, args.timeout, args.shutdown_timeout, args.cache_dir, server_cmd, deploy_sha)

    print(json.dumps(res, indent=2))
    return 0 if res["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
