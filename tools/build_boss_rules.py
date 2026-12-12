"""Build the boss rules JAR against the pack's Forge 47.4.28 SRG runtime."""

import argparse
import json
import os
from pathlib import Path
import subprocess
import tempfile
from zipfile import ZipFile, ZipInfo


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "tools" / "boss-rules"
FILENAME = "dundercraft-boss-rules-1.0.0.jar"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("server", type=Path, help="Forge server with the pack's TaCZ jar")
    parser.add_argument("--javac", default="javac", help="JDK 17 compiler")
    args = parser.parse_args()
    server = args.server.resolve()
    libraries = server / "libraries"
    forge = libraries / "net/minecraftforge/forge/1.20.1-47.4.28"
    forge_args = (forge / ("win_args.txt" if os.name == "nt" else "unix_args.txt")).read_text()
    runtime = next(line.split("=", 1)[1] for line in forge_args.splitlines() if line.startswith("-DlegacyClassPath="))
    dependencies = [
        forge / "forge-1.20.1-47.4.28-server.jar",
        forge / "forge-1.20.1-47.4.28-universal.jar",
        libraries / "net/minecraftforge/javafmllanguage/1.20.1-47.4.28/javafmllanguage-1.20.1-47.4.28.jar",
        libraries / "net/minecraftforge/fmlcore/1.20.1-47.4.28/fmlcore-1.20.1-47.4.28.jar",
        libraries / "net/minecraft/server/1.20.1-20230612.114412/server-1.20.1-20230612.114412-srg.jar",
        server / "mods/tacz-forge-1.20.1-1.2.0-hotfix2.jar",
        *(server / path for path in runtime.split(os.pathsep)),
    ]
    with tempfile.TemporaryDirectory() as directory:
        output = Path(directory)
        flags = ["--release", "17", "-proc:none", "-g:none", "-classpath",
                 os.pathsep.join(map(str, dependencies)), "-d", str(output),
                 *map(str, sorted((SOURCE / "src").rglob("*.java")))]
        argfile = output / "compile.args"
        argfile.write_text("\n".join(json.dumps(arg) for arg in flags), encoding="utf-8")
        subprocess.run([args.javac, f"@{argfile}"], check=True)
        resources = SOURCE / "resources"
        with ZipFile(ROOT / "mods-local" / FILENAME, "w") as jar:
            for root, paths in ((resources, resources.rglob("*")), (output, output.rglob("*.class"))):
                for path in sorted(p for p in paths if p.is_file()):
                    content = path.read_bytes()
                    if root == resources:
                        content = content.replace(b"\r\n", b"\n")
                    jar.writestr(ZipInfo(path.relative_to(root).as_posix()), content)


if __name__ == "__main__":
    main()
