"""Which part of an image a monitor's wallpaper shows.

Noctalia's `crop` fill always keeps the middle of the image. To show another
part, Lacquer cuts that part out at the monitor's shape and size into a file
of its own, and that file becomes the monitor's wallpaper. Each cut gets a
new name, so a preview, keep or revert never sees a file change under it.

`crops.json` maps each cut file to the image and box it came from, so a
second crop starts from the original image, not from the earlier cut.
A box is [x, y, w, h] in pixels of the original image.
"""
import hashlib
import json
import os
import subprocess

from . import paths, wallcolor
from .hypr import hyprctl_json
from .values import LacquerError

CROPS = os.path.join(paths.STATE, "crops")
INDEX = os.path.join(CROPS, "crops.json")


def monitor_size(output):
	"""(width, height) in pixels of a monitor as it stands (a rotated one swapped)."""
	for mon in hyprctl_json("monitors"):
		if mon.get("name") == output:
			w, h = mon["width"], mon["height"]
			return (h, w) if mon.get("transform", 0) % 2 else (w, h)
	raise LacquerError(f"no monitor called {output}")


def image_size(path):
	"""(width, height) of the image's first frame, turned the way it is meant
	to be seen (a phone photo's rotation tag applied, as in make())."""
	_need_magick()
	try:
		out = subprocess.run(["magick", f"{path}[0]", "-auto-orient", "-format", "%w %h", "info:"],
			check=False, capture_output=True, text=True, timeout=30)
	except (OSError, subprocess.TimeoutExpired) as e:
		raise LacquerError(f"ImageMagick could not read {path}: {e}") from e
	if out.returncode:
		raise LacquerError(f"ImageMagick could not read {path}: {out.stderr.strip()}")
	w, h = out.stdout.split()
	return int(w), int(h)


def centred_box(image, screen):
	"""The biggest box of the screen's shape in the middle: what Noctalia's own crop shows."""
	(iw, ih), (sw, sh) = image, screen
	if iw * sh > ih * sw:  # image wider than the screen
		w, h = round(ih * sw / sh), ih
	else:
		w, h = iw, round(iw * sh / sw)
	return [(iw - w) // 2, (ih - h) // 2, w, h]


def fit_box(box, image, screen):
	"""The box made whole: the screen's shape (height follows width), at
	least 16 px wide, inside the image."""
	(iw, ih), (sw, sh) = image, screen
	x, y, w = (round(v) for v in box[:3])
	w = max(16, min(w, iw, round(ih * sw / sh)))
	h = round(w * sh / sw)
	x = max(0, min(x, iw - w))
	y = max(0, min(y, ih - h))
	return [x, y, w, h]


def origin(path):
	"""(original image, box) for a cut Lacquer made, else (path, None)."""
	entry = _index().get(os.path.abspath(path)) if path else None
	if entry and os.path.isfile(entry["source"]):
		return entry["source"], entry["box"]
	return path, None


def current(output, path):
	"""What the crop dialog needs for this monitor showing `path`: the
	original image, its size, the monitor's size and the box (the centred
	one when the image was not cut by Lacquer)."""
	source, box = origin(path)
	if not source or not os.path.isfile(source):
		raise LacquerError(f"{output} has no wallpaper image to crop")
	screen, image = monitor_size(output), image_size(source)
	return {"source": source, "image": image, "screen": screen,
		"box": fit_box(box, image, screen) if box else centred_box(image, screen)}


def make(source, output, box=None):
	"""Cuts `box` (default: the centred one) out of `source` at the size of
	`output` and returns the new file's path. Sets nothing."""
	source = os.path.abspath(os.path.expanduser(source))
	if not os.path.isfile(source):
		raise LacquerError(f"no such file {source}")
	source = origin(source)[0]  # cropping a cut again starts from its original
	screen, image = monitor_size(output), image_size(source)
	box = fit_box(box, image, screen) if box else centred_box(image, screen)
	stamp = os.stat(source).st_mtime_ns
	name = hashlib.sha1(json.dumps([source, stamp, box, screen]).encode()).hexdigest()[:12]
	out = os.path.join(CROPS, f"{output}-{name}.png")
	if not os.path.isfile(out):
		os.makedirs(CROPS, exist_ok=True)
		x, y, w, h = box
		tmp = f"{out}.tmp-{os.getpid()}.png"
		try:
			done = subprocess.run(
				["magick", f"{source}[0]", "-auto-orient", "-crop", f"{w}x{h}+{x}+{y}", "+repage",
					"-resize", f"{screen[0]}x{screen[1]}!", tmp],
				check=False, capture_output=True, text=True, timeout=120)
		except (OSError, subprocess.TimeoutExpired) as e:
			raise LacquerError(f"ImageMagick could not crop {source}: {e}") from e
		if done.returncode:
			raise LacquerError(f"ImageMagick could not crop {source}: {done.stderr.strip()}")
		os.replace(tmp, out)
	index = _index()
	index[out] = {"source": source, "box": box}
	paths.atomic_write(INDEX, json.dumps(index, indent=1))
	return out


def _index():
	try:
		with open(INDEX) as f:
			return json.load(f)
	except (OSError, ValueError):
		return {}


def _need_magick():
	if not wallcolor.available():
		raise LacquerError("cropping a wallpaper needs ImageMagick (`magick`), which is not installed")
