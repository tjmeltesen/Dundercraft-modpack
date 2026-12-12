"""Build the server-only Dundercraft SEM rules JAR from its Forge resources."""

from pathlib import Path
from zipfile import ZipFile, ZipInfo


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "tools" / "sem-rules"
DESTINATION = ROOT / "mods-local" / "dundercraft-sem-rules-1.0.0.jar"


if __name__ == "__main__":
    with ZipFile(DESTINATION, "w") as jar:
        for path in sorted(SOURCE.rglob("*")):
            if path.is_file():
                entry = ZipInfo(path.relative_to(SOURCE).as_posix())
                content = path.read_bytes().replace(b"\r\n", b"\n")
                if entry.filename == "META-INF/MANIFEST.MF":
                    content = content.rstrip(b"\n") + b"\n\n"
                jar.writestr(entry, content)
