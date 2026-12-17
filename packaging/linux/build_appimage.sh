#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
DIST_DIR="$ROOT_DIR/dist/Shazam"
APPDIR="$ROOT_DIR/build/AppDir"
OUT_APPIMAGE="$ROOT_DIR/dist/Shazam-x86_64.AppImage"
TOOL="$ROOT_DIR/build/appimagetool-x86_64.AppImage"

if [ ! -d "$DIST_DIR" ]; then
  echo "PyInstaller output not found at $DIST_DIR" >&2
  exit 1
fi

rm -rf "$APPDIR"
mkdir -p "$APPDIR/usr/bin" "$APPDIR/usr/share/applications" "$APPDIR/usr/share/icons/hicolor/256x256/apps"

cp -a "$DIST_DIR"/. "$APPDIR/usr/bin/"
cp "$ROOT_DIR/packaging/shazam.png" "$APPDIR/shazam.png"
cp "$ROOT_DIR/packaging/shazam.png" "$APPDIR/.DirIcon"
cp "$ROOT_DIR/packaging/shazam.png" "$APPDIR/usr/share/icons/hicolor/256x256/apps/shazam.png"
cp "$ROOT_DIR/packaging/linux/shazam.desktop" "$APPDIR/shazam.desktop"
cp "$ROOT_DIR/packaging/linux/shazam.desktop" "$APPDIR/usr/share/applications/shazam.desktop"

cat > "$APPDIR/AppRun" <<'EOF'
#!/usr/bin/env bash
HERE="$(dirname "$(readlink -f "${0}")")"
exec "$HERE/usr/bin/Shazam" "$@"
EOF
chmod +x "$APPDIR/AppRun"

if [ ! -x "$TOOL" ]; then
  mkdir -p "$(dirname "$TOOL")"
  curl -fsSL -o "$TOOL" "https://github.com/AppImage/appimagetool/releases/download/continuous/appimagetool-x86_64.AppImage"
  chmod +x "$TOOL"
fi

ARCH=x86_64 APPIMAGE_EXTRACT_AND_RUN=1 "$TOOL" "$APPDIR" "$OUT_APPIMAGE"
chmod +x "$OUT_APPIMAGE"
echo "Built $OUT_APPIMAGE"
