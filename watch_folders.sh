#!/usr/bin/env bash
# watch_folders.sh — Re-apply icons when folder contents change.
# Requires: inotify-tools  (sudo apt install inotify-tools)
#
# Usage: ./watch_folders.sh ~/Pictures ~/Downloads

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
PYTHON="python3"
THUMB_SCRIPT="$SCRIPT_DIR/folder_thumb.py"

if [ $# -eq 0 ]; then
    echo "Usage: $0 <folder> [folder2 …]"
    exit 1
fi

echo "Watching: $*"
echo "Press Ctrl+C to stop."

inotifywait -m -r \
    --event create,delete,moved_to,moved_from \
    --format '%w%f %e' \
    "$@" |
while read -r path event; do
    # Only care about image/video files
    ext="${path##*.}"
    ext="${ext,,}"
    case "$ext" in
        jpg|jpeg|png|gif|bmp|webp|tiff|heic|avif|mp4|mkv|avi|mov|webm)
            folder="$(dirname "$path")"
            echo "[$(date +%H:%M:%S)] Change in $folder ($event)"
            $PYTHON "$THUMB_SCRIPT" --force "$folder" &
            ;;
    esac
done
