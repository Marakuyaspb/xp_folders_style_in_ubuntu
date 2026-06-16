#!/usr/bin/env python3
"""
folder_thumb.py — Generate Windows-XP-style folder icons with 4 image previews.
Yellow square folders for all directories, 4-thumbnails for folders with images.

Dependencies:
    sudo apt install python3-pil gir1.2-nautilus-4.0 gvfs-bin

Usage:
    python3 folder_thumb.py ~/Pictures                      # one folder
    python3 folder_thumb.py ~/Pictures --recursive         # recursive
    python3 folder_thumb.py --all-folders ~               # ALL folders yellow
    python3 folder_thumb.py --all-folders --force ~       # rebuild all
"""

import sys, os, hashlib, subprocess, argparse
from pathlib import Path
from PIL import Image, ImageDraw

ICON_SIZE   = 256
THUMB_SIZE  = 80
GRID_OFFSET = (46, 52)
GRID_GAP    = 6
CACHE_DIR   = Path.home() / ".cache" / "folder-thumbs"

IMAGE_EXTS  = {".jpg", ".jpeg", ".png", ".gif", ".bmp", ".webp", ".tiff", ".tif"}
VIDEO_EXTS  = {".mp4", ".mkv", ".avi", ".mov", ".webm", ".flv"}

FOLDER_COLOR     = (255, 199, 92)
FOLDER_TAB_COLOR = (255, 220, 130)
FOLDER_BORDER    = (180, 130, 30)
FOLDER_SHADOW    = (160, 110, 20, 60)


def get_images_in_folder(folder: Path) -> list[Path]:
    images = []
    try:
        for f in folder.iterdir():
            if f.is_file() and f.suffix.lower() in IMAGE_EXTS:
                images.append(f)
    except PermissionError:
        return []
    images.sort(key=lambda p: p.stat().st_mtime, reverse=True)
    return images[:4]


def get_video_thumb(video_path: Path, size: int) -> Image.Image | None:
    try:
        import tempfile
        with tempfile.NamedTemporaryFile(suffix=".jpg", delete=False) as tmp:
            tmp_path = tmp.name
        result = subprocess.run(
            ["ffmpeg", "-y", "-ss", "00:00:02", "-i", str(video_path),
             "-vframes", "1", "-q:v", "2", tmp_path],
            capture_output=True, timeout=10
        )
        if result.returncode == 0:
            img = Image.open(tmp_path).convert("RGBA")
            img.thumbnail((size, size), Image.LANCZOS)
            os.unlink(tmp_path)
            return img
    except Exception:
        pass
    return None


def draw_yellow_square_folder() -> Image.Image:
    """Draw a yellow square folder icon with rounded corners (Ubuntu style)."""
    img = Image.new("RGBA", (ICON_SIZE, ICON_SIZE), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    r = 64

    draw.rounded_rectangle((26, 32, 230, 236), radius=r, fill=FOLDER_COLOR, outline=FOLDER_BORDER)

    tab_pts = [
        (26, 32), (26, 12), (90, 12), (116, 32),
        (230, 32), (230, 236), (26, 236)
    ]
    draw.polygon(tab_pts, fill=FOLDER_TAB_COLOR, outline=FOLDER_BORDER)

    for i in range(5):
        alpha = 40 - i * 7
        draw.line([(27, 33 + i), (229, 33 + i)], fill=(0, 0, 0, max(0, alpha)), width=1)

    mask = Image.new("L", (ICON_SIZE, ICON_SIZE), 0)
    mask_draw = ImageDraw.Draw(mask)
    mask_draw.polygon(tab_pts, fill=255)
    mask_draw.rounded_rectangle((26, 32, 230, 236), radius=r, fill=255)
    img.putalpha(mask)

    return img


def make_rounded_thumb(img_path: Path, size: int, radius: int = 6) -> Image.Image | None:
    try:
        img = Image.open(img_path).convert("RGBA")
    except Exception:
        return None
    w, h = img.size
    min_dim = min(w, h)
    left = (w - min_dim) // 2
    top = (h - min_dim) // 2
    img = img.crop((left, top, left + min_dim, top + min_dim))
    img = img.resize((size, size), Image.LANCZOS)

    mask = Image.new("L", (size, size), 0)
    mask_draw = ImageDraw.Draw(mask)
    mask_draw.rounded_rectangle([0, 0, size - 1, size - 1], radius=radius, fill=255)
    img.putalpha(mask)
    return img


def build_composite(folder: Path) -> Image.Image | None:
    """Assemble 256x256 folder icon with up to 4 image previews."""
    images = get_images_in_folder(folder)

    if len(images) < 4:
        try:
            videos = [f for f in folder.iterdir()
                      if f.is_file() and f.suffix.lower() in VIDEO_EXTS]
        except PermissionError:
            videos = []
        videos.sort(key=lambda p: p.stat().st_mtime, reverse=True)
    else:
        videos = []

    if not images and not videos:
        return None

    base = draw_yellow_square_folder()

    thumbs: list[Image.Image] = []
    for img_path in images[:4]:
        t = make_rounded_thumb(img_path, THUMB_SIZE)
        if t:
            thumbs.append(t)

    for vid_path in videos:
        if len(thumbs) >= 4:
            break
        t = get_video_thumb(vid_path, THUMB_SIZE)
        if t:
            t = t.resize((THUMB_SIZE, THUMB_SIZE), Image.LANCZOS)
            thumbs.append(t)

    if not thumbs:
        return None

    ox, oy = GRID_OFFSET
    positions = [
        (ox,                      oy),
        (ox + THUMB_SIZE + GRID_GAP, oy),
        (ox,                      oy + THUMB_SIZE + GRID_GAP),
        (ox + THUMB_SIZE + GRID_GAP, oy + THUMB_SIZE + GRID_GAP),
    ]

    for i, thumb in enumerate(thumbs[:4]):
        px, py = positions[i]
        base.paste(thumb, (px, py), mask=thumb)

    return base


def cache_path_for(folder: Path) -> Path:
    h = hashlib.md5(str(folder.resolve()).encode()).hexdigest()
    return CACHE_DIR / f"{h}.png"


def apply_icon(folder: Path, icon_file: Path):
    uri = f"file://{icon_file.resolve()}"
    try:
        subprocess.run(
            ["gio", "set", "-t", "string", str(folder.resolve()),
             "metadata::custom-icon", uri],
            check=True, capture_output=True
        )
        print(f"  OK {folder.name}")
    except subprocess.CalledProcessError as e:
        print(f"  ERR gio: {e.stderr.decode().strip()}")
    except FileNotFoundError:
        print("  ERR: gio not found — install gvfs-bin")


def process_folder(folder: Path, force: bool = False):
    folder = folder.resolve()
    if not folder.is_dir():
        return

    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    out = cache_path_for(folder)

    images = get_images_in_folder(folder)

    if out.exists() and not force:
        apply_icon(folder, out)
        return

    print(f"  {folder.name} …")
    composite = build_composite(folder)

    if composite is None:
        composite = draw_yellow_square_folder()

    composite.save(out, "PNG")
    apply_icon(folder, out)


def scan_and_process(root: Path, force: bool = False):
    count = 0
    for folder in sorted(root.rglob("*")):
        if not folder.is_dir():
            continue
        process_folder(folder, force=force)
        count += 1
    print(f"\nDone: {count} folders")


def main():
    parser = argparse.ArgumentParser(description="XP-style folder icons")
    parser.add_argument("folders", nargs="+", type=Path, help="Folders to process")
    parser.add_argument("--recursive", "-r", action="store_true", help="Recurse subfolders")
    parser.add_argument("--force", "-f", action="store_true", help="Rebuild icons")
    parser.add_argument("--all-folders", "-a", action="store_true",
                        help="Apply yellow square icon to ALL folders")
    args = parser.parse_args()

    folders = args.folders
    recursive = args.recursive or args.all_folders

    if args.all_folders:
        scan_and_process(Path.home(), force=args.force)
    else:
        for folder in folders:
            process_folder(folder, force=args.force)
            if recursive:
                for sub in sorted(folder.rglob("*")):
                    if sub.is_dir():
                        process_folder(sub, force=args.force)

    subprocess.run(["nautilus", "--quit"], capture_output=True, timeout=5)
    subprocess.Popen(["nautilus"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


if __name__ == "__main__":
    main()
