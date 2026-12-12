#!/usr/bin/env bash
set -euo pipefail

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SERVER_DIR="${1:-$HOME/dundercraft-server}"
MC_VER="1.20.1"
FORGE_VER="47.4.28"

mkdir -p "$SERVER_DIR"

# 1. Ensure Java 17 is available (uses system java 17 or installs portable Temurin 17 in $SERVER_DIR/java-17)
JAVA_BIN=""
if command -v java >/dev/null 2>&1; then
  if java -version 2>&1 | grep -qE '"17\.'; then
    JAVA_BIN="$(command -v java)"
  fi
fi

if [ -z "$JAVA_BIN" ] && [ -x "$SERVER_DIR/java-17/bin/java" ]; then
  JAVA_BIN="$SERVER_DIR/java-17/bin/java"
fi

if [ -z "$JAVA_BIN" ]; then
  ARCH="$(uname -m)"
  case "$ARCH" in
    x86_64|amd64) ADOPTIUM_ARCH="x64" ;;
    aarch64|arm64) ADOPTIUM_ARCH="aarch64" ;;
    *) echo "Unsupported CPU arch: $ARCH" >&2; exit 1 ;;
  esac
  echo "Installing portable Eclipse Temurin 17 JRE ($ADOPTIUM_ARCH)..."
  TMP_TAR="$(mktemp)"
  curl -fsSL "https://api.adoptium.net/v3/binary/latest/17/ga/linux/${ADOPTIUM_ARCH}/jre/hotspot/normal/eclipse" -o "$TMP_TAR"
  rm -rf "$SERVER_DIR/java-17"
  mkdir -p "$SERVER_DIR/java-17"
  tar -xzf "$TMP_TAR" -C "$SERVER_DIR/java-17" --strip-components=1
  rm -f "$TMP_TAR"
  JAVA_BIN="$SERVER_DIR/java-17/bin/java"
fi

echo "Using Java: $JAVA_BIN"

# 2. Install Forge 1.20.1 dedicated server if missing
if [ ! -d "$SERVER_DIR/libraries/net/minecraftforge/forge/${MC_VER}-${FORGE_VER}" ]; then
  INSTALLER="$SERVER_DIR/forge-${MC_VER}-${FORGE_VER}-installer.jar"
  echo "Downloading Forge ${MC_VER}-${FORGE_VER} installer..."
  curl -fsSL "https://maven.minecraftforge.net/net/minecraftforge/forge/${MC_VER}-${FORGE_VER}/forge-${MC_VER}-${FORGE_VER}-installer.jar" -o "$INSTALLER"
  (cd "$SERVER_DIR" && "$JAVA_BIN" -jar "$INSTALLER" --installServer)
  rm -f "$INSTALLER" "$INSTALLER.log"
fi

# 3. Sync server mods + configs
bash "$REPO_DIR/server/sync-mods.sh" "$SERVER_DIR"

# 4. Write server files (do not overwrite existing world or customized server.properties)
echo "eula=true" > "$SERVER_DIR/eula.txt"
if [ ! -f "$SERVER_DIR/server.properties" ]; then
  cp "$REPO_DIR/server/server.properties" "$SERVER_DIR/server.properties"
fi
cp "$REPO_DIR/server/user_jvm_args.txt" "$SERVER_DIR/user_jvm_args.txt"

cat > "$SERVER_DIR/start.sh" <<EOF
#!/usr/bin/env bash
set -euo pipefail
cd "$SERVER_DIR"
exec "$JAVA_BIN" @user_jvm_args.txt @libraries/net/minecraftforge/forge/${MC_VER}-${FORGE_VER}/unix_args.txt nogui "\$@"
EOF
chmod +x "$SERVER_DIR/start.sh"

cat > "$SERVER_DIR/update.sh" <<EOF
#!/usr/bin/env bash
set -euo pipefail
git -C "$REPO_DIR" pull --ff-only
bash "$REPO_DIR/server/sync-mods.sh" "$SERVER_DIR"
EOF
chmod +x "$SERVER_DIR/update.sh"

echo "Server ready at $SERVER_DIR"
echo "Start with: $SERVER_DIR/start.sh"
echo "Update from GitHub anytime with: $SERVER_DIR/update.sh"
