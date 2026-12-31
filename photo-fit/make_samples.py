"""Draw a few made-up pictures in ./samples so you can try photo-fit."""

import random
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFilter

FOLDER = Path("samples")


def gradient(size, top, bottom):
    mask = Image.linear_gradient("L").resize(size)
    return Image.composite(Image.new("RGB", size, bottom), Image.new("RGB", size, top), mask)


def add_grain(image):
    """Camera-like grain, which is what makes real photos large."""
    grain = Image.effect_noise(image.size, 14).convert("RGB")
    return ImageChops.add(image, grain, offset=-128)


def hills(size, sky, colours, seed):
    rng = random.Random(seed)
    width, height = size
    image = gradient(size, *sky)
    draw = ImageDraw.Draw(image)
    sun = height // 9
    draw.ellipse((width * .68, height * .16, width * .68 + 2 * sun, height * .16 + 2 * sun),
                 fill=(255, 236, 190))
    for layer, colour in enumerate(colours):
        base = height * (.5 + .15 * layer)
        points = [(0, height)]
        for step in range(9):
            points.append((width * step / 8, base + rng.uniform(-.08, .08) * height))
        draw.polygon(points + [(width, height)], fill=colour)
    return add_grain(image.filter(ImageFilter.GaussianBlur(3)))


def portrait(size):
    width, height = size
    image = gradient(size, (214, 226, 236), (178, 198, 214))
    draw = ImageDraw.Draw(image)
    middle = width / 2

    def oval(x, y, rx, ry, fill):
        draw.ellipse((middle + (x - rx) * width, (y - ry) * height,
                      middle + (x + rx) * width, (y + ry) * height), fill=fill)

    oval(0, 1.02, .38, .32, (44, 92, 110))
    draw.rectangle((middle - .08 * width, .55 * height, middle + .08 * width, .75 * height),
                   fill=(176, 122, 92))
    oval(0, .38, .21, .23, (52, 38, 34))
    oval(0, .43, .17, .2, (196, 142, 108))
    oval(-.065, .41, .018, .013, (40, 30, 28))
    oval(.065, .41, .018, .013, (40, 30, 28))
    draw.arc((middle - .07 * width, .46 * height, middle + .07 * width, .54 * height),
             20, 160, fill=(130, 70, 62), width=max(2, width // 150))
    return add_grain(image.filter(ImageFilter.GaussianBlur(2)))


def main():
    FOLDER.mkdir(exist_ok=True)
    portrait((2400, 3000)).save(FOLDER / "portrait.jpg", quality=95)
    hills((4000, 3000), ((250, 176, 120), (253, 226, 190)),
          [(150, 110, 130), (104, 78, 108), (58, 48, 78)], 4).save(
              FOLDER / "sunset.jpg", quality=95)
    hills((1600, 1200), ((130, 186, 226), (226, 240, 246)),
          [(134, 176, 140), (84, 140, 100), (44, 96, 70)], 9).save(FOLDER / "hills.png")
    print("Made 3 pictures in samples")


if __name__ == "__main__":
    main()
