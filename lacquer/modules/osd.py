"""Noctalia on-screen display (volume, brightness, ...) look: opacity, border
and scale. Which kinds show, position and timing are behaviour.
"""
from ..noctalia import ConfigModule

LOOK = {"background_opacity", "border", "border_color", "border_width", "scale"}


class Osd(ConfigModule):
	name = "osd"
	title = "On-screen display"
	order = 46
	table = "osd"

	def wanted(self, key):
		return key in LOOK


MODULE = Osd()
