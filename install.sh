#!/usr/bin/env bash
set -e

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
AUTOSTART_DIR="$HOME/.config/autostart"

echo "=== XP Folder Icons — Ubuntu 24 Setup ==="

echo "[1/5] Installing packages…"
sudo apt-get update -q
sudo apt-get install -y python3-pil python3-cairosvg gir1.2-nautilus-4.0 gvfs-bin inotify-tools ffmpeg

echo "[2/5] Making executable…"
chmod +x "$SCRIPT_DIR/folder_thumb.py"
chmod +x "$SCRIPT_DIR/watch_folders.sh"

echo "[3/5] Autostart on login…"
mkdir -p "$AUTOSTART_DIR"
cat > "$AUTOSTART_DIR/folder-thumb.desktop" << EOF
[Desktop Entry]
Type=Application
Name=XP Folder Icons
Comment=Apply yellow XP-style folder icons to all directories
Exec=python3 $SCRIPT_DIR/folder_thumb.py --all-folders --force ~
Hidden=false
NoDisplay=true
X-GNOME-Autostart-enabled=true
Priority=10
EOF

echo "[4/5] Done!"
echo ""
echo "=== Run now ==="
echo "  python3 $SCRIPT_DIR/folder_thumb.py --all-folders --recursive ~"
echo ""
echo "Next login: icons auto-apply on startup."
