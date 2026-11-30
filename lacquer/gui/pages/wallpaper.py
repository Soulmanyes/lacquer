"""Wallpaper page: the generic rows, plus a "Crop…" button per monitor while
the fill mode is crop, to pick which part of the image that monitor shows.
"""
from gi.repository import Adw, Gtk

from ... import core
from ..cropdialog import CropDialog, load_preview
from ..rows import CENTER
from ..sectionpage import SectionPage

SECTION = "wallpaper"
PREFIX = "wallpaper.monitors."


class Page(SectionPage):
	def build(self):
		super().build()
		group = self.group("Crop", "Pick which part of the image each monitor shows. Lacquer saves that part as its own image.")
		for key in self.schema:
			if key.startswith(PREFIX):
				output = key[len(PREFIX):]
				button = Gtk.Button(label="Crop…", valign=CENTER)
				button.connect("clicked", lambda _b, o=output: self._open(o))
				row = Adw.ActionRow(title=output, subtitle="Which part of the image shows", use_markup=False)
				row.add_suffix(button)
				self.add_item(group, row, self._cropping, f"crop {output} position zoom part")

	@staticmethod
	def _cropping(values):
		return values.get("wallpaper.fill_mode") == "crop"

	def _open(self, output):
		def read():
			info = core.crop_info(output)
			return info, load_preview(info["source"])

		def show(result):
			info, pixbuf = result
			dialog = CropDialog(output, info, pixbuf, lambda box: self._crop(output, box))
			dialog.present(self.get_root())
		self.app.run(read, then=show)

	def _crop(self, output, box):
		self.app.toast(f"Cropping for {output}…")
		self.app.run(core.crop, output, box, then=self.app.previewed)
