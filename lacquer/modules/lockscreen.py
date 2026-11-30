"""Noctalia lock screen look: the blurred desktop behind it. Its widgets are
per monitor and stay in Noctalia's own settings.
"""
from ..noctalia import ConfigModule

LOOK = {"blurred_desktop", "blur_intensity"}


class Lockscreen(ConfigModule):
	name = "lockscreen"
	title = "Lock screen"
	order = 48
	table = "lockscreen"

	def wanted(self, key):
		return key in LOOK

	def needs(self, key, schema):
		return {"blurred_desktop": [True]} if key == "blur_intensity" else {}


MODULE = Lockscreen()
