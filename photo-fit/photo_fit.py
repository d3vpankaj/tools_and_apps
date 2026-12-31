"""photo-fit: get photos under an upload size limit, on your own computer."""

import argparse
import io
import math
import re
import sys
from dataclasses import dataclass
from pathlib import Path

from PIL import Image, ImageCms, ImageOps, UnidentifiedImageError

PHOTO_TYPES = {".jpg", ".jpeg", ".png", ".webp", ".bmp", ".tif", ".tiff", ".gif"}
BEST_QUALITY = 95
GOOD_QUALITY = 60  # below this, shrinking the photo looks better than squeezing it
LOWEST_QUALITY = 15  # only used when the pixel size is fixed by --size
SMALLEST_SIDE = 32


class PhotoError(Exception):
    """A problem with one photo, worded for the person using the tool."""


@dataclass
class Fitted:
    data: bytes
    width: int
    height: int
    quality: int


def parse_bytes(text, kilo):
    match = re.fullmatch(r"\s*(\d+(?:\.\d+)?)\s*(kb|k|mb|m)\s*", text, re.IGNORECASE)
    if not match:
        raise argparse.ArgumentTypeError(f"'{text}' is not a size. Try 200KB or 1.5MB.")
    power = 1 if match[2].lower().startswith("k") else 2
    size = int(float(match[1]) * kilo**power)
    if size <= 0:
        raise argparse.ArgumentTypeError("the size must be more than zero.")
    return size


# Some sites count a KB as 1000 bytes and some as 1024. Using the stricter
# reading for each limit means the result passes on both.
def max_bytes(text):
    return parse_bytes(text, 1000)


def min_bytes(text):
    return parse_bytes(text, 1024)


def pixel_size(text):
    match = re.fullmatch(r"\s*(\d+)\s*[xX]\s*(\d+)\s*", text)
    if not match:
        raise argparse.ArgumentTypeError(
            f"'{text}' is not a pixel size. Try 413x531 (width x height)."
        )
    size = int(match[1]), int(match[2])
    if not all(1 <= side <= 10000 for side in size):
        raise argparse.ArgumentTypeError("width and height must be from 1 to 10000.")
    return size


def to_srgb(image):
    """Convert wide-colour photos so colours survive dropping the profile."""
    profile = image.info.get("icc_profile")
    if not profile or image.mode not in ("RGB", "CMYK"):
        return image
    try:
        return ImageCms.profileToProfile(
            image,
            ImageCms.ImageCmsProfile(io.BytesIO(profile)),
            ImageCms.createProfile("sRGB"),
            outputMode="RGB",
        )
    except (ImageCms.PyCMSError, OSError):
        return image


def load_photo(path):
    """Open a photo the right way up, as plain RGB, on white if see-through."""
    try:
        with Image.open(path) as opened:
            image = to_srgb(ImageOps.exif_transpose(opened))
            if image.mode.startswith("I;16"):
                # Pillow clips 16-bit greys to white unless they are scaled down.
                image = image.convert("I").point(lambda grey: grey * (1 / 256)).convert("L")
            if image.has_transparency_data:
                image = image.convert("RGBA")
                page = Image.new("RGBA", image.size, "white")
                image = Image.alpha_composite(page, image)
            return image.convert("RGB")
    except UnidentifiedImageError:
        raise PhotoError("not a photo this tool can read") from None
    except Image.DecompressionBombError:
        raise PhotoError("the picture is too large to open safely") from None
    except (OSError, ValueError, SyntaxError):
        raise PhotoError("the file is damaged or can't be opened") from None


def encode(image, quality):
    # Copying the pixels into a new image leaves location and camera data behind.
    clean = Image.new("RGB", image.size)
    clean.paste(image)
    buffer = io.BytesIO()
    clean.save(buffer, "JPEG", quality=quality, optimize=True)
    return buffer.getvalue()


def best_quality(image, limit, lowest):
    """Highest JPEG quality that fits the limit, or None if none does."""
    best = None
    low, high = lowest, BEST_QUALITY
    while low <= high:
        quality = (low + high) // 2
        data = encode(image, quality)
        if len(data) <= limit:
            best = Fitted(data, *image.size, quality)
            low = quality + 1
        else:
            high = quality - 1
    return best


def fit_photo(image, limit, size=None):
    if size:
        image = ImageOps.fit(image, size, Image.Resampling.LANCZOS)
        result = best_quality(image, limit, LOWEST_QUALITY)
        if result is None:
            raise PhotoError(
                f"{size[0]}x{size[1]} pixels can't fit in {show_size(limit)}"
            )
        return result

    def shrink(scale):
        if scale == 1:
            return image
        size = max(1, round(image.width * scale)), max(1, round(image.height * scale))
        return image.resize(size, Image.Resampling.LANCZOS)

    # Shrink until it fits, jumping by how far over the limit the file is.
    scale, too_big = 1.0, None
    while True:
        smaller = shrink(scale)
        needed = len(encode(smaller, GOOD_QUALITY))
        if needed <= limit:
            break
        if max(smaller.size) <= SMALLEST_SIDE:
            raise PhotoError(f"can't be made as small as {show_size(limit)}")
        too_big = scale
        scale *= min(0.95, math.sqrt(limit / needed))

    # The jump can go too far, so step back up to keep as many pixels as possible.
    if too_big:
        for _ in range(5):
            middle = (scale + too_big) / 2
            candidate = shrink(middle)
            if len(encode(candidate, GOOD_QUALITY)) <= limit:
                scale, smaller = middle, candidate
            else:
                too_big = middle
    return best_quality(smaller, limit, GOOD_QUALITY)


def show_size(count):
    if count >= 1_000_000:
        return f"{count / 1_000_000:.1f} MB"
    if count >= 1000:
        return f"{count / 1000:.0f} KB"
    return f"{count} bytes"


def find_photos(inputs):
    """Expand folders. Files named directly are always tried."""
    found = []
    for item in inputs:
        if item.is_dir():
            found += sorted(
                p for p in item.iterdir()
                if p.is_file() and p.suffix.lower() in PHOTO_TYPES
            )
        else:
            found.append(item)
    return list(dict.fromkeys(found))


def save_new(folder, stem, data):
    """Write to a name that isn't taken, so nothing is ever overwritten."""
    number = 1
    while True:
        name = f"{stem}.jpg" if number == 1 else f"{stem}-{number}.jpg"
        try:
            with open(folder / name, "xb") as file:
                file.write(data)
            return folder / name
        except FileExistsError:
            number += 1


def build_parser():
    parser = argparse.ArgumentParser(
        prog="photo_fit.py",
        description="Get photos under an upload size limit. Originals are never changed.",
        epilog="Example: python photo_fit.py me.jpg --max 200KB --size 413x531",
    )
    parser.add_argument("photos", nargs="+", type=Path, help="photos, or folders of photos")
    parser.add_argument("--max", required=True, type=max_bytes, metavar="SIZE",
                        help="largest file size allowed, such as 200KB or 1.5MB")
    parser.add_argument("--min", type=min_bytes, metavar="SIZE",
                        help="smallest file size allowed; warns if a photo ends up below it")
    parser.add_argument("--size", type=pixel_size, metavar="WxH",
                        help="exact pixel size, such as 413x531; crops the edges to fit")
    parser.add_argument("--out", type=Path, default=Path("fitted"), metavar="FOLDER",
                        help="where to save the results (default: fitted)")
    return parser


def main(argv=None):
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="replace")

    parser = build_parser()
    args = parser.parse_args(argv)
    if args.min and args.min > args.max:
        parser.error("--min must be smaller than --max.")

    photos = find_photos(args.photos)
    if not photos:
        print("No photos found there.")
        return 1
    try:
        args.out.mkdir(parents=True, exist_ok=True)
    except OSError:
        parser.error(f"can't create the folder '{args.out}'.")

    print(f"Limit: {show_size(args.max)} per photo\n")
    name_width = min(32, max(len(p.name) for p in photos))
    done = problems = 0
    for path in photos:
        label = path.name.ljust(name_width)
        try:
            if not path.exists():
                raise PhotoError("file not found")
            before = path.stat().st_size
            image = load_photo(path)
            result = fit_photo(image, args.max, args.size)
            try:
                saved = save_new(args.out, path.stem, result.data)
            except OSError:
                raise PhotoError(f"couldn't save to '{args.out}'") from None
        except PhotoError as error:
            print(f"  FAILED  {label}  {error}")
            problems += 1
            continue

        too_small = args.min and len(result.data) < args.min
        print(
            f"  {'CHECK ' if too_small else 'OK    '}  {label}"
            f"  {show_size(before):>7} -> {show_size(len(result.data)):>7}"
            f"   {image.width}x{image.height} -> {result.width}x{result.height}"
            f"   {saved.name}"
        )
        notes = []
        if too_small:
            notes.append("this is below your --min size")
        if result.quality < GOOD_QUALITY:
            notes.append("squeezed hard, so check it still looks clear")
        if args.size and (image.width < args.size[0] or image.height < args.size[1]):
            notes.append("enlarged from a smaller photo, so it may look soft")
        for note in notes:
            print(f"          Note: {note}")
        problems += bool(too_small)
        done += 1

    print(f"\n{done} of {len(photos)} saved in {args.out}. Your originals were not changed.")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
