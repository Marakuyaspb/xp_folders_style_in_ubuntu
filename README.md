# XP-Style Folder Thumbnails for Ubuntu 24

This project gives your folders yellow square icons with 4 image previews,
like Windows XP, when the folder contains pictures.

## Features

- Yellow square folder icon for ALL directories
- 4 thumbnail previews inside folders with images
- Auto-runs on Ubuntu startup
- Watches for changes and updates icons automatically

## Prerequisites

```bash
sudo apt install python3-pil gir1.2-nautilus-4.0 gvfs-bin inotify-tools ffmpeg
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
# Apply to all folders (yellow icons with 4 previews)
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
