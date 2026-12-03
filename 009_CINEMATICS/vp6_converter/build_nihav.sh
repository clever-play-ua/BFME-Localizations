#!/usr/bin/env bash
# Build nihav-encoder (the VP6 encoder used by vp6_convert.py) for the current Linux or macOS machine and put it into
# bin/<platform>/nihav-encoder. Needs: curl, tar, Rust (https://rustup.rs - `curl https://sh.rustup.rs -sSf | sh`).
#
#   ./build_nihav.sh            # build for this machine
#
# nihav is written in pure Rust (no C libraries), so the build is a plain `cargo build --release`.
# Source: https://git.nihav.org (Kostya Shishkov), fetched as gitweb snapshots.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"

case "$(uname -s)" in
  Linux)  OS=linux ;;
  Darwin) OS=macos ;;
  *) echo "unsupported system: $(uname -s) (on Windows use bin/windows-x64/nihav-encoder.exe)"; exit 1 ;;
esac
case "$(uname -m)" in
  x86_64|amd64)  ARCH=x64 ;;
  arm64|aarch64) ARCH=arm64 ;;
  *) echo "unsupported CPU: $(uname -m)"; exit 1 ;;
esac
DEST="$HERE/bin/$OS-$ARCH"

command -v cargo >/dev/null || { echo "Rust is not installed: curl https://sh.rustup.rs -sSf | sh"; exit 1; }

WORK="$(mktemp -d)"
trap 'rm -rf "$WORK"' EXIT
cd "$WORK"
for repo in nihav nihav-encoder; do
  curl -sSL -o "$repo.tgz" "https://git.nihav.org/?p=$repo.git;a=snapshot;h=HEAD;sf=tgz"
  mkdir "$repo" && tar -xzf "$repo.tgz" -C "$repo" --strip-components=1
done
mv nihav-encoder nihav/          # nihav-encoder refers to the nihav crates as ../nihav-core etc.
cd nihav/nihav-encoder
cargo build --release

mkdir -p "$DEST"
cp target/release/nihav-encoder "$DEST/nihav-encoder"
chmod +x "$DEST/nihav-encoder" "$DEST/ffmpeg" 2>/dev/null || true
echo "built: $DEST/nihav-encoder"
"$DEST/nihav-encoder" --query-encoder-options vp6 | head -3
