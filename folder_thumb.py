#!/usr/bin/env python3
"""
folder_thumb.py — Generate Windows-XP-style folder icons with image previews.

Every folder gets a yellow folder icon. Folders that contain pictures get a
2x2 grid of the newest thumbnails (1, 2, 3 or 4 images), folders without
pictures get a plain folder icon.

Supported thumbnail formats: png, jpg, jpeg, gif, svg, webp.

Dependencies:
    sudo apt install python3-pil python3-cairosvg gvfs-bin

Usage:
    python3 folder_thumb.py ~/Pictures                      # one folder
    python3 folder_thumb.py ~/Pictures --recursive         # recursive
    python3 folder_thumb.py --all-folders ~                 # all folders
    python3 folder_thumb.py --all-folders --force ~        # rebuild all
"""

import os, io, hashlib, subprocess, argparse, tempfile
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter, ImageOps

ICON_SIZE = 256

# --- Folder geometry (256px canvas) ----------------------------------------
BODY = (18, 32, 238, 232)      # left, top, right, bottom of the front panel
BODY_RADIUS = 18
TAB = (18, 12, 116, 60)        # folder tab bump (top-left)
TAB_RADIUS = 16
BORDER_W = 3

# --- Fixed 2x2 thumbnail grid ----------------------------------------------
CELL_W = 96
CELL_H = 60
GAP_X = 10
GAP_Y = 32
GRID_X = 27
GRID_Y = 56
FRAME_PAD = 2                  # light border around every thumbnail

CACHE_DIR = Path.home() / ".cache" / "folder-thumbs"
CACHE_VERSION = "v2"

IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".gif", ".svg", ".webp"}
VIDEO_EXTS = {".mp4", ".mkv", ".avi", ".mov", ".webm", ".flv"}

# --- Folder colors ----------------------------------------------------------
FOLDER_TOP = (255, 254, 176)
FOLDER_MID = (255, 250, 150)
FOLDER_BOTTOM = (255, 205, 85)
FOLDER_BORDER = (197, 160, 52)
SHADOW_COLOR = (50, 35, 0)
FRAME_COLOR = (255, 255, 255, 220)


# ---------------------------------------------------------------------------
# File discovery
# ---------------------------------------------------------------------------
def get_images_in_folder(folder: Path) -> list[Path]:
    """Return image files in *folder*, newest first (all of them)."""
    images = []
    try:
        for f in folder.iterdir():
            if f.is_file() and f.suffix.lower() in IMAGE_EXTS:
                images.append(f)
    except (PermissionError, OSError):
        return []
    try:
        images.sort(key=lambda p: p.stat().st_mtime, reverse=True)
    except OSError:
        pass
    return images


def get_videos_in_folder(folder: Path) -> list[Path]:
    videos = []
    try:
        for f in folder.iterdir():
            if f.is_file() and f.suffix.lower() in VIDEO_EXTS:
                videos.append(f)
    except (PermissionError, OSError):
        return []
    try:
        videos.sort(key=lambda p: p.stat().st_mtime, reverse=True)
    except OSError:
        pass
    return videos


# ---------------------------------------------------------------------------
# Image loading (raster + SVG)
# ---------------------------------------------------------------------------
def _load_svg(path: Path) -> Image.Image | None:
    # 1) cairosvg (best quality)
    try:
        import cairosvg
        png = cairosvg.svg2png(url=str(path), output_width=512)
        if png:
            return Image.open(io.BytesIO(png)).convert("RGBA")
    except Exception:
        pass

    # 2) rsvg-convert
    try:
        r = subprocess.run(["rsvg-convert", "-w", "512", str(path)],
                           capture_output=True, timeout=20)
        if r.returncode == 0 and r.stdout:
            return Image.open(io.BytesIO(r.stdout)).convert("RGBA")
    except Exception:
        pass

    # 3) ImageMagick
    tmp = None
    try:
        with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as tf:
            tmp = tf.name
        r = subprocess.run(
            ["convert", "-background", "none", "-density", "300",
             str(path), "-resize", "512x512", tmp],
            capture_output=True, timeout=20)
        if r.returncode == 0:
            return Image.open(tmp).convert("RGBA")
    except Exception:
        pass
    finally:
        if tmp:
            try:
                os.unlink(tmp)
            except OSError:
                pass

    # 4) Inkscape
    tmp = None
    try:
        with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as tf:
            tmp = tf.name
        r = subprocess.run(
            ["inkscape", str(path), "--export-type=png",
             f"--export-filename={tmp}", "-w", "512"],
            capture_output=True, timeout=30)
        if r.returncode == 0:
            return Image.open(tmp).convert("RGBA")
    except Exception:
        pass
    finally:
        if tmp:
            try:
                os.unlink(tmp)
            except OSError:
                pass

    return None


def _load_image(path: Path) -> Image.Image | None:
    try:
        if path.suffix.lower() == ".svg":
            return _load_svg(path)
        img = Image.open(path)
        img.load()
        img = ImageOps.exif_transpose(img)
        return img.convert("RGBA")
    except Exception:
        return None


# ---------------------------------------------------------------------------
# Thumbnail helpers
# ---------------------------------------------------------------------------
def _cover(img: Image.Image, w: int, h: int) -> Image.Image:
    """Scale + center-crop *img* so it fills exactly w x h (keeps aspect)."""
    iw, ih = img.size
    if iw <= 0 or ih <= 0:
        return None
    scale = max(w / iw, h / ih)
    nw = max(1, round(iw * scale))
    nh = max(1, round(ih * scale))
    img = img.resize((nw, nh), Image.LANCZOS)
    left = (nw - w) // 2
    top = (nh - h) // 2
    return img.crop((left, top, left + w, top + h))


def make_thumb(path: Path) -> Image.Image | None:
    """Load *path* and produce a CELL_W x CELL_H thumbnail (cover-cropped)."""
    img = _load_image(path)
    if img is None:
        return None

    # Flatten transparency onto white so transparent art looks clean on yellow.
    if img.mode in ("RGBA", "LA") or "transparency" in img.info:
        flat = Image.new("RGBA", img.size, (255, 255, 255, 255))
        flat.alpha_composite(img.convert("RGBA"))
        img = flat
    else:
        img = img.convert("RGBA")

    return _cover(img, CELL_W, CELL_H)


def _framed(img: Image.Image) -> Image.Image:
    """Add a light photo-frame border around a thumbnail."""
    w, h = img.size
    out = Image.new("RGBA", (w + 2 * FRAME_PAD, h + 2 * FRAME_PAD), (0, 0, 0, 0))
    d = ImageDraw.Draw(out)
    d.rectangle((0, 0, out.width - 1, out.height - 1), fill=FRAME_COLOR)
    out.alpha_composite(img, (FRAME_PAD, FRAME_PAD))
    return out


def get_video_thumb(video_path: Path) -> Image.Image | None:
    tmp = None
    try:
        with tempfile.NamedTemporaryFile(suffix=".jpg", delete=False) as tf:
            tmp = tf.name
        result = subprocess.run(
            ["ffmpeg", "-y", "-ss", "00:00:02", "-i", str(video_path),
             "-vframes", "1", "-q:v", "2", tmp],
            capture_output=True, timeout=10)
        if result.returncode == 0:
            img = Image.open(tmp).convert("RGBA")
            return _cover(img, CELL_W, CELL_H)
    except Exception:
        pass
    finally:
        if tmp:
            try:
                os.unlink(tmp)
            except OSError:
                pass
    return None


# ---------------------------------------------------------------------------
# Folder drawing
# ---------------------------------------------------------------------------
def _lerp(a, b, t):
    return tuple(round(a[i] + (b[i] - a[i]) * t) for i in range(3))


def _make_gradient(w: int, h: int, y_top: int, y_bot: int) -> Image.Image:
    """Vertical folder gradient: light top, saturated bottom."""
    col = Image.new("RGB", (1, h))
    px = col.load()
    span = max(1, y_bot - y_top)
    for y in range(h):
        t = (y - y_top) / span
        t = min(1.0, max(0.0, t))
        if t < 0.22:
            c = _lerp(FOLDER_TOP, FOLDER_MID, t / 0.22)
        else:
            c = _lerp(FOLDER_MID, FOLDER_BOTTOM, (t - 0.22) / 0.78)
        px[0, y] = c
    return col.resize((w, h), Image.NEAREST)


def draw_folder_base() -> Image.Image:
    """Draw the glossy yellow folder (no thumbnails) at ICON_SIZE."""
    S = 4                              # supersampling factor for smooth edges
    W = ICON_SIZE * S
    bw = BORDER_W * S

    # Border silhouette (filled with border color).
    outer = Image.new("RGBA", (W, W), (0, 0, 0, 0))
    d = ImageDraw.Draw(outer)
    d.rounded_rectangle(tuple(v * S for v in BODY),
                        radius=BODY_RADIUS * S, fill=FOLDER_BORDER)
    d.rounded_rectangle(tuple(v * S for v in TAB),
                        radius=TAB_RADIUS * S, fill=FOLDER_BORDER)

    # Gradient fill for the inset area (leaves a border ring visible).
    grad = _make_gradient(W, W, BODY[1] * S, BODY[3] * S).convert("RGBA")
    inner_mask = Image.new("L", (W, W), 0)
    dm = ImageDraw.Draw(inner_mask)
    for rect, radius in ((BODY, BODY_RADIUS), (TAB, TAB_RADIUS)):
        l, t, r, b = (v * S for v in rect)
        dm.rounded_rectangle(
            (l + bw, t + bw, r - bw, b - bw),
            radius=max(1, radius * S - bw), fill=255)

    inner = Image.new("RGBA", (W, W), (0, 0, 0, 0))
    inner.paste(grad, (0, 0), inner_mask)

    base = Image.alpha_composite(outer, inner)
    return base.resize((ICON_SIZE, ICON_SIZE), Image.LANCZOS)


def _add_shadow(base: Image.Image) -> Image.Image:
    alpha = base.getchannel("A")
    shadow = Image.new("RGBA", base.size, SHADOW_COLOR + (0,))
    shadow.putalpha(alpha.point(lambda a: int(a * 0.38)))
    shadow = shadow.filter(ImageFilter.GaussianBlur(4))

    out = Image.new("RGBA", base.size, (0, 0, 0, 0))
    out.alpha_composite(shadow, (3, 5))
    out.alpha_composite(base)
    return out


# ---------------------------------------------------------------------------
# Composite
# ---------------------------------------------------------------------------
GRID_POSITIONS = [
    (GRID_X, GRID_Y),
    (GRID_X + CELL_W + GAP_X, GRID_Y),
    (GRID_X, GRID_Y + CELL_H + GAP_Y),
    (GRID_X + CELL_W + GAP_X, GRID_Y + CELL_H + GAP_Y),
]


def build_composite(folder: Path) -> Image.Image:
    """Assemble a folder icon with up to 4 newest image previews."""
    thumbs: list[Image.Image] = []

    # Newest images first; skip files that fail to load, keep going.
    for path in get_images_in_folder(folder)[:16]:
        if len(thumbs) >= 4:
            break
        thumb = make_thumb(path)
        if thumb is not None:
            thumbs.append(_framed(thumb))

    # Fill remaining cells with video frames, if any.
    if len(thumbs) < 4:
        for path in get_videos_in_folder(folder)[:8]:
            if len(thumbs) >= 4:
                break
            thumb = get_video_thumb(path)
            if thumb is not None:
                thumbs.append(_framed(thumb))

    base = draw_folder_base()

    for thumb, (px, py) in zip(thumbs, GRID_POSITIONS):
        base.alpha_composite(thumb, (px - FRAME_PAD, py - FRAME_PAD))

    return _add_shadow(base)


# ---------------------------------------------------------------------------
# Icon application
# ---------------------------------------------------------------------------
def cache_path_for(folder: Path) -> Path:
    h = hashlib.md5(f"{CACHE_VERSION}:{folder.resolve()}".encode()).hexdigest()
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

    if out.exists() and not force:
        apply_icon(folder, out)
        return

    print(f"  {folder.name} …")
    composite = build_composite(folder)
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
                        help="Apply yellow folder icon to ALL folders")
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
