# Photo Fit

Gets photos under an upload size limit, on your own computer.

![Photo Fit shrinking three photos to under 200 KB, and making a 413x531 photo for a form](screenshot.png)

## The problem

Job, exam, visa and school forms often say something like "photo must be 413x531 pixels and
under 50 KB". Phone photos are far bigger than that, and the usual answer is to upload a
personal photo to a website you don't know. Photo Fit does it on your computer: you give it
the limit, and it saves a copy that is under it.

## Features

- Keeps the best quality and size it can while staying under the limit
- Makes an exact pixel size if the form asks for one, cropping the edges instead of stretching
- Does one photo, several, or a whole folder
- Turns sideways phone photos the right way up
- Removes hidden details such as location and camera model
- Never changes or overwrites your photos. Copies go in a separate folder
- Tells you when a photo is damaged, too small, or can't meet the limit

## Tech

Python, with [Pillow](https://pillow.readthedocs.io/) for reading and saving images.

## Install and run

You need Python 3.10 or newer.

```
git clone -b photo-fit https://github.com/d3vpankaj/tools_and_apps
cd tools_and_apps/photo-fit
pip install -r requirements.txt
python photo_fit.py my-photo.jpg --max 200KB
```

The copy is saved in a folder called `fitted`.

## Examples

A form that wants 413x531 pixels, between 20 KB and 50 KB:

```
python photo_fit.py me.jpg --max 50KB --min 20KB --size 413x531
```

A whole folder, each photo under 1 MB, saved somewhere else:

```
python photo_fit.py holiday-photos --max 1MB --out to-send
```

No photo handy? `python make_samples.py` draws the three made-up pictures in the screenshot
into a `samples` folder.

| Option | What it does |
| --- | --- |
| `--max` | Largest file size allowed, such as `200KB` or `1.5MB`. Required |
| `--min` | Smallest file size allowed. Warns you if a photo ends up below it |
| `--size` | Exact pixel size, width x height, such as `413x531` |
| `--out` | Folder for the results. The default is `fitted` |

Run the tests with `python -m unittest discover -s tests`.

## Limitations

- It always saves as JPG. See-through areas become white, and only the first frame of an
  animation is kept.
- iPhone HEIC photos are not supported. Export them as JPG first.
- `--size` crops from the middle. It does not look for faces, so check the result.
- `--min` only warns. It does not pad a file to make it bigger.
- It does not check other rules a form may have, such as background colour or head size.
- Folders inside a folder are not searched.
- It has been tested on Windows only.
