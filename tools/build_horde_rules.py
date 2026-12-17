"""Build the horde rules JAR against the installed Forge 47.4.28 SRG runtime."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile
from zipfile import ZipFile, ZipInfo


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "tools" / "horde-rules"
FILENAME = "dundercraft-horde-rules-1.0.0.jar"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("server", type=Path, help="Forge server with baseline mod jars")
    parser.add_argument("--javac", default="javac", help="JDK 17 compiler")
    parser.add_argument("--ecj", type=Path, help="ECJ jar for builds with a Java 17 JRE")
    parser.add_argument("--java", default="java", help="Java executable for --ecj")
    args = parser.parse_args()

    libraries = args.server / "libraries"
    forge = libraries / "net/minecraftforge/forge/1.20.1-47.4.28"
    patched = forge / "forge-1.20.1-47.4.28-server.jar"
    vanilla = libraries / "net/minecraft/server/1.20.1-20230612.114412/server-1.20.1-20230612.114412-srg.jar"
    mods = args.server / "mods"
    dependencies = [
        patched, vanilla, forge / "forge-1.20.1-47.4.28-universal.jar",
        libraries / "net/minecraftforge/javafmllanguage/1.20.1-47.4.28/javafmllanguage-1.20.1-47.4.28.jar",
        mods / "UndeadNights-2.3.0-Forge-mc1.20.1.jar",
        mods / "simpleenemymod-1.20.1-0.1.7-beta.jar",
        mods / "tacz-forge-1.20.1-1.2.0-hotfix2.jar",
        mods / "ftb-chunks-forge-2001.3.9.jar", mods / "ftb-library-forge-2001.2.13.jar",
    ]
    for dependency in dependencies:
        if not dependency.is_file():
            parser.error(f"Missing build dependency {dependency}")

    # Windows cannot pass the entire Forge install classpath as process arguments.
    args_file = "win_args.txt" if os.name == "nt" else "unix_args.txt"
    forge_args = (forge / args_file).read_text()
    runtime = next(line for line in forge_args.splitlines() if line.startswith("-DlegacyClassPath="))
    jars = [args.server / path for path in runtime.split("=", 1)[1].split(os.pathsep)]
    classpath = os.pathsep.join(str(path.resolve()) for path in dependencies + jars)
    compiler = [args.java, "-jar", str(args.ecj)] if args.ecj else [args.javac]
    compiler_flags = ["-17"] if args.ecj else ["--release", "17"]

    target = ROOT / "mods-local" / FILENAME
    with tempfile.TemporaryDirectory() as directory:
        output = Path(directory)
        sources = sorted((SOURCE / "src").rglob("*.java"))
        flags = compiler_flags + ["-proc:none", "-g:none", "-classpath", classpath,
                                  "-d", str(output), *map(str, sources)]
        argfile = output / "compile.args"
        argfile.write_text("\n".join(json.dumps(arg) for arg in flags), encoding="utf-8")
        subprocess.run([*compiler, f"@{argfile}"], check=True)
        resources = SOURCE / "resources"
        with ZipFile(target, "w") as jar:
            for root, paths in ((resources, resources.rglob("*")), (output, output.rglob("*.class"))):
                for path in sorted(p for p in paths if p.is_file()):
                    relative = path.relative_to(root).as_posix()
                    content = path.read_bytes()
                    if root == resources:
                        content = content.replace(b"\r\n", b"\n")
                    jar.writestr(ZipInfo(relative), content)

    content = target.read_bytes()
    print(f"{FILENAME} ({len(content)} bytes)")
    print(f"SHA-1   {hashlib.sha1(content).hexdigest()}")
    print(f"SHA-512 {hashlib.sha512(content).hexdigest()}")


if __name__ == "__main__":
    main()
