"""The crop dialog: the image with a box shaped like the monitor.

Drag inside the box to move it, drag its corner handle (or scroll) to make
it bigger or smaller. The box is kept in pixels of the original image; the
rules for a valid box are `wallcrop.fit_box()`, shared with the CLI.
"""
from gi.repository import Adw, Gdk, GdkPixbuf, Gtk

from ..wallcrop import centred_box, fit_box

MAX_W, MAX_H = 960, 600  # biggest size the image is shown at
HANDLE = 14  # corner handle size, in shown pixels
ZOOM_STEP = 1.08  # one scroll step


def load_preview(path):
	"""The image scaled down for the dialog, turned by its rotation tag like
	the cut itself. Slow on big files: run it on the worker."""
	pixbuf = GdkPixbuf.Pixbuf.new_from_file_at_scale(path, MAX_W, MAX_H, True)
	return pixbuf.apply_embedded_orientation() or pixbuf


class CropDialog(Adw.Dialog):
	def __init__(self, output, info, pixbuf, done):
		"""info: `core.crop_info()`; done(box) runs on "Use this part"."""
		super().__init__(title=f"Crop for {output}")
		self.image, self.screen = tuple(info["image"]), tuple(info["screen"])
		self.box = list(info["box"])
		self.pixbuf, self.done = pixbuf, done
		self.scale = pixbuf.get_width() / self.image[0]
		self._start, self._mode = None, None

		self.area = Gtk.DrawingArea(content_width=pixbuf.get_width(), content_height=pixbuf.get_height(),
			halign=Gtk.Align.CENTER, valign=Gtk.Align.CENTER)
		self.area.set_draw_func(self._draw)
		drag = Gtk.GestureDrag()
		drag.connect("drag-begin", self._begin)
		drag.connect("drag-update", self._update)
		self.area.add_controller(drag)
		scroll = Gtk.EventControllerScroll(flags=Gtk.EventControllerScrollFlags.VERTICAL)
		scroll.connect("scroll", self._scroll)
		self.area.add_controller(scroll)
		motion = Gtk.EventControllerMotion()
		motion.connect("motion", self._hover)
		self.area.add_controller(motion)

		cancel = Gtk.Button(label="Cancel")
		cancel.connect("clicked", lambda *_: self.close())
		use = Gtk.Button(label="Use this part", css_classes=["suggested-action"])
		use.connect("clicked", self._use)
		middle = Gtk.Button(label="Middle", tooltip_text="Back to the middle of the image, as big as it goes")
		middle.connect("clicked", self._middle)
		header = Adw.HeaderBar(show_start_title_buttons=False, show_end_title_buttons=False)
		header.pack_start(cancel)
		header.pack_end(use)
		header.pack_end(middle)

		self.size_label = Gtk.Label(css_classes=["dim-label"], margin_bottom=12)
		body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12, margin_top=12, margin_start=12, margin_end=12)
		body.append(self.area)
		body.append(Gtk.Label(label="Drag the box to move it. Drag its corner or scroll to resize it.", css_classes=["dim-label"]))
		body.append(self.size_label)
		view = Adw.ToolbarView(content=body)
		view.add_top_bar(header)
		self.set_child(view)
		self._changed()

	# -- drawing --

	def _shown(self):
		"""The box in shown pixels."""
		return [v * self.scale for v in self.box]

	def _draw(self, _area, cr, width, height):
		Gdk.cairo_set_source_pixbuf(cr, self.pixbuf, 0, 0)
		cr.paint()
		x, y, w, h = self._shown()
		# Dim what will be cut off.
		cr.set_source_rgba(0, 0, 0, 0.6)
		cr.rectangle(0, 0, width, height)
		cr.rectangle(x, y, w, h)
		cr.set_fill_rule(1)  # even-odd: the box stays clear
		cr.fill()
		cr.set_source_rgba(1, 1, 1, 0.95)
		cr.set_line_width(2)
		cr.rectangle(x + 1, y + 1, w - 2, h - 2)
		cr.stroke()
		cr.rectangle(x + w - HANDLE, y + h - HANDLE, HANDLE, HANDLE)
		cr.fill()

	def _changed(self):
		self.box = fit_box(self.box, self.image, self.screen)
		x, y, w, h = self.box
		sharp = "" if w >= self.screen[0] else f" · smaller than the screen ({self.screen[0]}×{self.screen[1]}), so it is stretched"
		self.size_label.set_label(f"{w}×{h} of {self.image[0]}×{self.image[1]} at {x}, {y}{sharp}")
		self.area.queue_draw()

	# -- input --

	def _on_handle(self, px, py):
		x, y, w, h = self._shown()
		return x + w - HANDLE * 1.5 <= px <= x + w + 4 and y + h - HANDLE * 1.5 <= py <= y + h + 4

	def _hover(self, _ctl, px, py):
		x, y, w, h = self._shown()
		if self._on_handle(px, py):
			name = "se-resize"
		elif x <= px <= x + w and y <= py <= y + h:
			name = "move"
		else:
			name = "default"
		self.area.set_cursor_from_name(name)

	def _begin(self, _gesture, px, py):
		x, y, w, h = self._shown()
		if self._on_handle(px, py):
			self._mode = "size"
		else:
			self._mode = "move"
			if not (x <= px <= x + w and y <= py <= y + h):
				# A press outside the box brings the box there.
				self.box[0] = px / self.scale - self.box[2] / 2
				self.box[1] = py / self.scale - self.box[3] / 2
				self._changed()
		self._start = list(self.box)

	def _update(self, _gesture, dx, dy):
		x, y, w, _h = self._start
		if self._mode == "size":
			# The corner follows the pointer along the box's diagonal; the top left stays put.
			sw, sh = self.screen
			grow = (dx * sw + dy * sh) / (sw * sw + sh * sh) * sw
			self.box = [x, y, w + grow / self.scale]
		else:
			self.box = [x + dx / self.scale, y + dy / self.scale, w]
		self._changed()

	def _scroll(self, _ctl, _dx, dy):
		x, y, w, h = self.box
		new_w = w * (ZOOM_STEP if dy > 0 else 1 / ZOOM_STEP)
		new_h = new_w * self.screen[1] / self.screen[0]
		# Keep the middle of the box where it is.
		self.box = [x + (w - new_w) / 2, y + (h - new_h) / 2, new_w]
		self._changed()
		return True

	def _middle(self, *_):
		self.box = centred_box(self.image, self.screen)
		self._changed()

	def _use(self, *_):
		box = list(self.box)
		self.close()
		self.done(box)
