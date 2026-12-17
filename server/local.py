#!/usr/bin/env python3
"""Cross-platform local Forge server launcher for Dundercraft contributors."""

from __future__ import annotations

import sys

sys.dont_write_bytecode = True

import argparse
import ctypes
from datetime import datetime
import json
import os
from pathlib import Path
import platform
import re
import shutil
import signal
import socket
import subprocess
import tarfile
import time
import urllib.request
from zipfile import ZIP_DEFLATED, ZipFile

REPO_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
import sync_pack  # noqa: E402

DEFAULT_SERVER_DIR = REPO_DIR / ".local-server"
STATE_FILENAME = ".server.json"
CMD_DIRNAME = ".cmd"


def _server_dir(arg_dir: str | None) -> Path:
    raw = arg_dir or os.environ.get("DUNDERCRAFT_SERVER_DIR")
    return Path(raw).expanduser().resolve() if raw else DEFAULT_SERVER_DIR.resolve()


def _manifest() -> dict:
    return json.loads((REPO_DIR / "mods-manifest.json").read_text(encoding="utf-8"))


def _read_properties(server_dir: Path) -> dict[str, str]:
    props: dict[str, str] = {}
    prop_file = server_dir / "server.properties"
    if not prop_file.is_file():
        return props
    for line in prop_file.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, val = line.split("=", 1)
        props[key.strip()] = val.strip()
    return props


def _level_name(server_dir: Path) -> str:
    return _read_properties(server_dir).get("level-name", "world") or "world"


def _server_port(server_dir: Path) -> int:
    raw = _read_properties(server_dir).get("server-port", "25565")
    try:
        return int(raw)
    except ValueError:
        return 25565


def _is_java_17(java_bin: Path) -> bool:
    if not java_bin.is_file():
        return False
    try:
        proc = subprocess.run(
            [str(java_bin), "-version"],
            capture_output=True,
            text=True,
            timeout=15,
            check=False,
        )
    except OSError:
        return False
    output = f"{proc.stdout}\n{proc.stderr}"
    return bool(re.search(r'version "17(?:\.|")', output))


def _adoptium_target() -> tuple[str, str, str]:
    if os.name == "nt":
        os_name, ext = "windows", "zip"
    elif sys.platform.startswith("linux"):
        os_name, ext = "linux", "tar.gz"
    else:
        raise RuntimeError(f"Unsupported OS for automatic Java 17 install: {sys.platform}")

    mach = platform.machine().lower()
    arch_map = {"x86_64": "x64", "amd64": "x64", "aarch64": "aarch64", "arm64": "aarch64"}
    arch = arch_map.get(mach)
    if not arch:
        raise RuntimeError(f"Unsupported CPU architecture: {mach}")
    return os_name, arch, ext


def _ensure_java17(server_dir: Path) -> Path:
    exe = "java.exe" if os.name == "nt" else "java"
    portable = server_dir / "java-17" / "bin" / exe
    if _is_java_17(portable):
        return portable

    candidates: list[Path] = []
    if os.environ.get("JAVA_HOME"):
        candidates.append(Path(os.environ["JAVA_HOME"]) / "bin" / exe)
    which_java = shutil.which("java")
    if which_java:
        candidates.append(Path(which_java))
    for cand in candidates:
        if _is_java_17(cand):
            return cand

    os_name, arch, ext = _adoptium_target()
    url = f"https://api.adoptium.net/v3/binary/latest/17/ga/{os_name}/{arch}/jre/hotspot/normal/eclipse"
    print(f"Installing portable Eclipse Temurin 17 JRE ({os_name}/{arch})...")
    server_dir.mkdir(parents=True, exist_ok=True)
    archive = server_dir / f".temurin-17.{ext}"
    stage = server_dir / ".java-17-stage"
    java_dir = server_dir / "java-17"
    try:
        req = urllib.request.Request(
            url,
            headers={"User-Agent": "Mozilla/5.0 (compatible; dundercraft-local-server/1.0)"},
        )
        with urllib.request.urlopen(req, timeout=300) as resp, archive.open("wb") as out:
            shutil.copyfileobj(resp, out)
        if stage.exists():
            shutil.rmtree(stage)
        stage.mkdir(parents=True, exist_ok=True)
        if ext == "zip":
            with ZipFile(archive) as zf:
                zf.extractall(stage)
        else:
            with tarfile.open(archive, "r:gz") as tf:
                tf.extractall(stage)
        roots = [p for p in stage.iterdir() if p.is_dir()]
        if len(roots) != 1:
            raise RuntimeError(f"Unexpected JRE archive layout in {archive}")
        if java_dir.exists():
            shutil.rmtree(java_dir)
        shutil.move(str(roots[0]), str(java_dir))
        if os.name != "nt":
            for bin_file in (java_dir / "bin").iterdir():
                if bin_file.is_file():
                    bin_file.chmod(0o755)
    finally:
        if archive.exists():
            archive.unlink()
        if stage.exists():
            shutil.rmtree(stage, ignore_errors=True)

    if not _is_java_17(portable):
        raise RuntimeError(f"Installed Java 17 failed verification at {portable}")
    return portable


def _forge_args_rel(manifest: dict) -> Path:
    mc = manifest["minecraft"]
    forge = manifest["forge_version"]
    args_name = "win_args.txt" if os.name == "nt" else "unix_args.txt"
    return Path("libraries/net/minecraftforge/forge") / f"{mc}-{forge}" / args_name


def _ensure_forge(server_dir: Path, java_bin: Path, manifest: dict) -> Path:
    args_rel = _forge_args_rel(manifest)
    if (server_dir / args_rel).is_file():
        return args_rel

    mc = manifest["minecraft"]
    forge = manifest["forge_version"]
    installer_name = f"forge-{mc}-{forge}-installer.jar"
    installer = server_dir / installer_name
    part = server_dir / f".{installer_name}.part"
    url = f"https://maven.minecraftforge.net/net/minecraftforge/forge/{mc}-{forge}/{installer_name}"
    print(f"Downloading Forge {mc}-{forge} installer...")
    try:
        req = urllib.request.Request(
            url,
            headers={"User-Agent": "Mozilla/5.0 (compatible; dundercraft-local-server/1.0)"},
        )
        with urllib.request.urlopen(req, timeout=300) as resp, part.open("wb") as out:
            shutil.copyfileobj(resp, out)
        os.replace(part, installer)
        print(f"Installing Forge {mc}-{forge} server...")
        subprocess.run(
            [str(java_bin), "-jar", str(installer), "--installServer"],
            cwd=str(server_dir),
            check=True,
        )
    finally:
        for cleanup in (part, installer, server_dir / f"{installer_name}.log"):
            if cleanup.exists():
                cleanup.unlink()

    if not (server_dir / args_rel).is_file():
        raise RuntimeError(f"Forge install completed without {args_rel}")
    return args_rel


def _init_server_files(server_dir: Path) -> None:
    eula = server_dir / "eula.txt"
    if not eula.is_file():
        eula.write_text("eula=true\n", encoding="utf-8")
        print("Created eula.txt (eula=true; see https://www.minecraft.net/en-us/eula)")

    prop_dst = server_dir / "server.properties"
    if not prop_dst.is_file():
        text = (REPO_DIR / "server" / "server.properties").read_text(encoding="utf-8")
        text = text.replace(
            "motd=Dundercraft 1.20.1 (Oracle Server)",
            "motd=Dundercraft 1.20.1 (Local Server)",
        )
        prop_dst.write_text(text, encoding="utf-8")

    jvm_dst = server_dir / "user_jvm_args.txt"
    if not jvm_dst.is_file():
        shutil.copy2(REPO_DIR / "server" / "user_jvm_args.txt", jvm_dst)


def _pid_alive(pid: int) -> bool:
    if pid <= 0:
        return False
    if os.name == "nt":
        PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
        STILL_ACTIVE = 259
        kernel32 = ctypes.windll.kernel32
        handle = kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
        if not handle:
            return False
        try:
            code = ctypes.c_ulong()
            if not kernel32.GetExitCodeProcess(handle, ctypes.byref(code)):
                return False
            return code.value == STILL_ACTIVE
        finally:
            kernel32.CloseHandle(handle)
    try:
        os.kill(pid, 0)
        return True
    except ProcessLookupError:
        return False
    except PermissionError:
        return True


def _port_open(port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.settimeout(0.5)
        return sock.connect_ex(("127.0.0.1", port)) == 0


def _read_state(server_dir: Path) -> dict | None:
    state_file = server_dir / STATE_FILENAME
    if not state_file.is_file():
        return None
    try:
        state = json.loads(state_file.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        state_file.unlink(missing_ok=True)
        return None
    java_pid = int(state.get("java_pid") or 0)
    sup_pid = int(state.get("supervisor_pid") or 0)
    if (java_pid and _pid_alive(java_pid)) or (sup_pid and _pid_alive(sup_pid)):
        return state
    state_file.unlink(missing_ok=True)
    return None


def _is_installed(server_dir: Path, manifest: dict) -> bool:
    return (
        (server_dir / _forge_args_rel(manifest)).is_file()
        and (server_dir / "mods").is_dir()
        and (server_dir / "eula.txt").is_file()
        and (server_dir / "server.properties").is_file()
        and (server_dir / "user_jvm_args.txt").is_file()
    )


def _setup(server_dir: Path) -> tuple[Path, Path, dict]:
    manifest = _manifest()
    server_dir.mkdir(parents=True, exist_ok=True)
    java_bin = _ensure_java17(server_dir)
    args_rel = _ensure_forge(server_dir, java_bin, manifest)
    _init_server_files(server_dir)
    level = _level_name(server_dir)
    # Create <level-name>/datapacks up front so bundled datapacks load on first world gen.
    (server_dir / level / "datapacks").mkdir(parents=True, exist_ok=True)
    pending = server_dir / "datapacks-pending"
    if pending.is_dir():
        shutil.rmtree(pending)
    sync_pack.sync(REPO_DIR, server_dir, level_name=level)
    print(f"Local server ready at {server_dir}")
    return java_bin, args_rel, manifest


def _queue_command(server_dir: Path, command: str) -> None:
    cmd_dir = server_dir / CMD_DIRNAME
    cmd_dir.mkdir(parents=True, exist_ok=True)
    stamp = time.time_ns()
    tmp = cmd_dir / f".tmp-{stamp}"
    target = cmd_dir / f"{stamp}.cmd"
    tmp.write_text(command.rstrip("\r\n") + "\n", encoding="utf-8")
    os.replace(tmp, target)


def _read_tail(path: Path, lines: int = 40) -> str:
    if not path.is_file():
        return ""
    content = path.read_text(encoding="utf-8", errors="replace").splitlines()
    return "\n".join(content[-lines:])


def _run_supervisor(server_dir: Path, foreground: bool = False) -> int:
    manifest = _manifest()
    java_bin = _ensure_java17(server_dir)
    args_rel = _forge_args_rel(manifest)
    if not (server_dir / args_rel).is_file():
        raise RuntimeError(f"Forge not installed at {server_dir}. Run setup first.")

    logs_dir = server_dir / "logs"
    logs_dir.mkdir(parents=True, exist_ok=True)
    launcher_log = logs_dir / "launcher.log"
    cmd_dir = server_dir / CMD_DIRNAME
    if cmd_dir.exists():
        shutil.rmtree(cmd_dir)
    cmd_dir.mkdir(parents=True, exist_ok=True)

    cmd = [str(java_bin), "@user_jvm_args.txt", f"@{args_rel.as_posix()}", "nogui"]
    state_file = server_dir / STATE_FILENAME

    if foreground:
        proc = subprocess.Popen(cmd, cwd=str(server_dir))
        state_file.write_text(
            json.dumps(
                {
                    "supervisor_pid": os.getpid(),
                    "java_pid": proc.pid,
                    "port": _server_port(server_dir),
                    "world": _level_name(server_dir),
                    "started_at": datetime.now().isoformat(timespec="seconds"),
                    "foreground": True,
                }
            ),
            encoding="utf-8",
        )
        try:
            return proc.wait()
        finally:
            state_file.unlink(missing_ok=True)

    with launcher_log.open("w", encoding="utf-8", buffering=1) as log_fh:
        proc = subprocess.Popen(
            cmd,
            cwd=str(server_dir),
            stdin=subprocess.PIPE,
            stdout=log_fh,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        state_file.write_text(
            json.dumps(
                {
                    "supervisor_pid": os.getpid(),
                    "java_pid": proc.pid,
                    "port": _server_port(server_dir),
                    "world": _level_name(server_dir),
                    "started_at": datetime.now().isoformat(timespec="seconds"),
                    "foreground": False,
                }
            ),
            encoding="utf-8",
        )

        stop_requested = False

        def _handle_sig(_signum, _frame) -> None:
            nonlocal stop_requested
            stop_requested = True

        signal.signal(signal.SIGTERM, _handle_sig)
        if hasattr(signal, "SIGINT"):
            signal.signal(signal.SIGINT, _handle_sig)

        try:
            while proc.poll() is None:
                if stop_requested and proc.stdin:
                    try:
                        proc.stdin.write("stop\n")
                        proc.stdin.flush()
                    except OSError:
                        pass
                    stop_requested = False

                for item in sorted(cmd_dir.glob("*.cmd")):
                    try:
                        text = item.read_text(encoding="utf-8")
                        item.unlink()
                    except OSError:
                        continue
                    if proc.stdin and text:
                        try:
                            proc.stdin.write(text)
                            proc.stdin.flush()
                        except OSError:
                            pass
                time.sleep(0.2)
            return proc.returncode or 0
        finally:
            state_file.unlink(missing_ok=True)
            shutil.rmtree(cmd_dir, ignore_errors=True)


def _cmd_setup(args: argparse.Namespace) -> int:
    server_dir = _server_dir(args.dir)
    if _read_state(server_dir):
        print("Stop the local server before running setup.", file=sys.stderr)
        return 1
    _setup(server_dir)
    return 0


def _cmd_sync(args: argparse.Namespace) -> int:
    server_dir = _server_dir(args.dir)
    if _read_state(server_dir):
        print("Stop the local server before syncing.", file=sys.stderr)
        return 1
    manifest = _manifest()
    if not _is_installed(server_dir, manifest):
        _setup(server_dir)
        return 0
    level = _level_name(server_dir)
    (server_dir / level / "datapacks").mkdir(parents=True, exist_ok=True)
    sync_pack.sync(REPO_DIR, server_dir, level_name=level)
    return 0


def _cmd_start(args: argparse.Namespace) -> int:
    server_dir = _server_dir(args.dir)
    state = _read_state(server_dir)
    if state:
        print(
            f"Server already running (PID {state['java_pid']}, port {state['port']}, world '{state['world']}')."
        )
        return 0

    manifest = _manifest()
    if args.sync or not _is_installed(server_dir, manifest):
        _setup(server_dir)
    else:
        level = _level_name(server_dir)
        (server_dir / level / "datapacks").mkdir(parents=True, exist_ok=True)

    port = _server_port(server_dir)
    if _port_open(port):
        print(
            f"Port {port} is already in use by another process. Stop it or change server-port in {server_dir / 'server.properties'}.",
            file=sys.stderr,
        )
        return 1

    if args.foreground:
        return _run_supervisor(server_dir, foreground=True)

    spawn_cmd = [sys.executable, str(Path(__file__).resolve()), "--dir", str(server_dir), "_run"]
    kwargs: dict = {
        "cwd": str(REPO_DIR),
        "stdin": subprocess.DEVNULL,
        "stdout": subprocess.DEVNULL,
        "stderr": subprocess.DEVNULL,
        "close_fds": True,
    }
    if os.name == "nt":
        kwargs["creationflags"] = (
            subprocess.CREATE_NEW_PROCESS_GROUP | subprocess.DETACHED_PROCESS
        )
    else:
        kwargs["start_new_session"] = True

    subprocess.Popen(spawn_cmd, **kwargs)

    # Wait briefly for supervisor to write runtime state.
    deadline_state = time.monotonic() + 10
    while time.monotonic() < deadline_state:
        state = _read_state(server_dir)
        if state:
            break
        time.sleep(0.1)

    if args.no_wait:
        print(f"Server starting in background at {server_dir} (logs: {server_dir / 'logs' / 'launcher.log'}).")
        return 0

    launcher_log = server_dir / "logs" / "launcher.log"
    print(f"Waiting for Forge startup (log: {launcher_log})...")
    deadline = time.monotonic() + args.timeout
    ready_re = re.compile(r"Done \([^)]+\)! For help, type")
    while time.monotonic() < deadline:
        state = _read_state(server_dir)
        if not state:
            print("Server exited before becoming ready. Recent log output:", file=sys.stderr)
            tail = _read_tail(launcher_log)
            if tail:
                print(tail, file=sys.stderr)
            return 1
        if launcher_log.is_file():
            text = launcher_log.read_text(encoding="utf-8", errors="replace")
            if ready_re.search(text) and _port_open(port):
                print(
                    f"Server ready at localhost:{port} (PID {state['java_pid']}, world '{state['world']}')."
                )
                print(f"Stop with: python server/local.py stop")
                return 0
        time.sleep(0.5)

    print(
        f"Timed out after {args.timeout}s waiting for server readiness. Check {launcher_log}.",
        file=sys.stderr,
    )
    return 1


def _cmd_status(args: argparse.Namespace) -> int:
    server_dir = _server_dir(args.dir)
    state = _read_state(server_dir)
    if not state:
        print(f"Stopped (dir: {server_dir})")
        return 1

    port = int(state.get("port") or _server_port(server_dir))
    launcher_log = server_dir / "logs" / "launcher.log"
    ready = _port_open(port)
    if not ready and launcher_log.is_file():
        ready = "Done (" in launcher_log.read_text(encoding="utf-8", errors="replace")
    phase = "Ready" if ready else "Starting"
    print(
        f"{phase} (PID {state['java_pid']}, port {port}, world '{state.get('world', 'world')}', dir: {server_dir})"
    )
    return 0


def _cmd_stop(args: argparse.Namespace) -> int:
    server_dir = _server_dir(args.dir)
    state = _read_state(server_dir)
    if not state:
        print("Server is not running.")
        return 0

    java_pid = int(state.get("java_pid") or 0)
    sup_pid = int(state.get("supervisor_pid") or 0)
    if state.get("foreground"):
        if os.name == "nt":
            print("Server is running in foreground; stop it from its console with 'stop'.", file=sys.stderr)
            return 1
        os.kill(java_pid, signal.SIGTERM)
    else:
        _queue_command(server_dir, "stop")

    print(f"Stopping server (PID {java_pid})...")
    deadline = time.monotonic() + args.timeout
    while time.monotonic() < deadline:
        java_alive = bool(java_pid and _pid_alive(java_pid))
        sup_alive = bool(sup_pid and _pid_alive(sup_pid))
        if not java_alive and not sup_alive:
            (server_dir / STATE_FILENAME).unlink(missing_ok=True)
            print("Server stopped cleanly.")
            return 0
        time.sleep(0.25)

    print(f"Timed out after {args.timeout}s waiting for clean stop (PID {java_pid}).", file=sys.stderr)
    return 1


def _cmd_send(args: argparse.Namespace) -> int:
    server_dir = _server_dir(args.dir)
    state = _read_state(server_dir)
    if not state:
        print("Server is not running.", file=sys.stderr)
        return 1
    if state.get("foreground"):
        print("Server is running in foreground; type commands directly in its console.", file=sys.stderr)
        return 1

    launcher_log = server_dir / "logs" / "launcher.log"
    offset = launcher_log.stat().st_size if launcher_log.is_file() else 0
    command = " ".join(args.command).strip()
    if not command:
        print("Command cannot be empty.", file=sys.stderr)
        return 2
    _queue_command(server_dir, command)

    if command.lower() != "stop":
        time.sleep(1.0)
        if launcher_log.is_file() and launcher_log.stat().st_size > offset:
            with launcher_log.open("r", encoding="utf-8", errors="replace") as fh:
                fh.seek(offset)
                output = fh.read().strip()
                if output:
                    print(output)
    return 0


def _zip_dir(source_dir: Path, dest_zip: Path) -> None:
    dest_zip.parent.mkdir(parents=True, exist_ok=True)
    with ZipFile(dest_zip, "w", compression=ZIP_DEFLATED) as zf:
        for path in sorted(source_dir.rglob("*")):
            if path.is_file():
                zf.write(path, path.relative_to(source_dir).as_posix())


def _cmd_backup(args: argparse.Namespace) -> int:
    server_dir = _server_dir(args.dir)
    if _read_state(server_dir):
        print("Stop the server before creating an offline backup (or run /backup in-game).", file=sys.stderr)
        return 1
    level = _level_name(server_dir)
    world_dir = server_dir / level
    if not world_dir.is_dir():
        print(f"No world directory found at {world_dir}.", file=sys.stderr)
        return 1
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    out = server_dir / "backups" / f"manual-{stamp}.zip"
    _zip_dir(world_dir, out)
    print(f"Saved world backup to {out}")
    return 0


def _cmd_reset(args: argparse.Namespace) -> int:
    server_dir = _server_dir(args.dir)
    if _read_state(server_dir):
        print("Stop the local server before resetting.", file=sys.stderr)
        return 1

    if args.full:
        if server_dir.exists():
            shutil.rmtree(server_dir)
            print(f"Removed local server directory {server_dir}")
        else:
            print(f"Nothing to remove at {server_dir}")
        return 0

    level = _level_name(server_dir)
    world_dir = server_dir / level
    if world_dir.is_dir():
        if not args.no_backup:
            stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
            backup_zip = server_dir / "backups" / f"pre-reset-{stamp}.zip"
            _zip_dir(world_dir, backup_zip)
            print(f"Saved pre-reset backup to {backup_zip}")
        shutil.rmtree(world_dir)
        print(f"Removed world directory {world_dir}")

    pending = server_dir / "datapacks-pending"
    if pending.is_dir():
        shutil.rmtree(pending)

    if _is_installed(server_dir, _manifest()):
        (server_dir / level / "datapacks").mkdir(parents=True, exist_ok=True)
        sync_pack.sync_configs_and_datapacks(REPO_DIR, server_dir, level_name=level)
    print("World reset complete (mods, libraries, Java 17, backups, and server.properties preserved).")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--dir",
        help="Override server directory (default: .local-server or DUNDERCRAFT_SERVER_DIR)",
    )
    sub = parser.add_subparsers(dest="subcommand", required=True)

    sub.add_parser("setup", help="Install Java 17, Forge, and sync server pack files")
    sub.add_parser("sync", help="Re-sync server mods, configs, datapacks, and AssetSync pack")

    p_start = sub.add_parser("start", help="Start the local Forge server")
    p_start.add_argument("--sync", action="store_true", help="Re-sync pack files before starting")
    p_start.add_argument("--foreground", action="store_true", help="Run attached to this terminal")
    p_start.add_argument("--no-wait", action="store_true", help="Return without waiting for readiness")
    p_start.add_argument("--timeout", type=int, default=300, help="Startup wait timeout in seconds")

    sub.add_parser("status", help="Show local server status")

    p_stop = sub.add_parser("stop", help="Gracefully stop the background local server")
    p_stop.add_argument("--timeout", type=int, default=90, help="Shutdown wait timeout in seconds")

    p_cmd = sub.add_parser("cmd", help="Send a console command to the running background server")
    p_cmd.add_argument("command", nargs="+", help="Server console command")

    sub.add_parser("backup", help="Archive the local world into .local-server/backups/")

    p_reset = sub.add_parser("reset", help="Reset the local world (preserving cached server files)")
    p_reset.add_argument("--no-backup", action="store_true", help="Skip pre-reset world backup")
    p_reset.add_argument("--full", action="store_true", help="Delete the entire local server directory")

    p_run = sub.add_parser("_run")
    p_run.set_defaults(_internal=True)

    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.subcommand == "_run":
        return _run_supervisor(_server_dir(args.dir), foreground=False)
    handlers = {
        "setup": _cmd_setup,
        "sync": _cmd_sync,
        "start": _cmd_start,
        "status": _cmd_status,
        "stop": _cmd_stop,
        "cmd": _cmd_send,
        "backup": _cmd_backup,
        "reset": _cmd_reset,
    }
    return handlers[args.subcommand](args)


if __name__ == "__main__":
    raise SystemExit(main())
