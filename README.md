# XP-Style Folder Thumbnails for Ubuntu 24

This project gives your folders yellow folder icons, like Windows XP. Folders
that contain pictures show a 2x2 grid of the newest image previews; folders
without pictures get a plain folder icon.

## Features

- Yellow folder icon for ALL directories
- Up to 4 previews (newest images first) in a 2x2 grid
- 1, 2 or 3 images fill the grid top-left first
- Supports png, jpg, jpeg, gif, svg and webp thumbnails
- Auto-runs on Ubuntu startup
- Watches for changes and updates icons automatically

## Prerequisites

```bash
sudo apt install python3-pil python3-cairosvg gir1.2-nautilus-4.0 gvfs-bin inotify-tools ffmpeg
```

## Quick Start

1. Run the install script:
   ```bash
   ./install.sh
   ```

2. Apply icons to all folders NOW:
   ```bash
   python3 folder_thumb.py --all-folders --recursive ~
   ```

3. On next login, icons auto-apply automatically.

## Commands

```bash
# Apply to all folders (yellow icons with image previews)
python3 folder_thumb.py --all-folders --recursive ~

# Rebuild all icons (clear cache first)
rm -rf ~/.cache/folder-thumbs/
python3 folder_thumb.py --all-folders --force ~

# Watch folder for changes (auto-update icons)
./watch_folders.sh ~/Pictures

# Apply to single folder
python3 folder_thumb.py ~/Pictures

# Recursive
python3 folder_thumb.py ~/Pictures --recursive
```

## Startup

The autostart file is at:
```
~/.config/autostart/folder-thumb.desktop
```

To disable: delete that file or set `X-GNOME-Autostart-enabled=false`

## Cache

Cached icons: `~/.cache/folder-thumbs/`

Delete cache to rebuild all icons from scratch.

## Uninstall

```bash
rm ~/.config/autostart/folder-thumb.desktop
rm -rf ~/.cache/folder-thumbs/
```
