"""Noctalia notification look: opacity, border, width and scale. Filters,
history, position and the daemon are behaviour.
"""
from ..noctalia import ConfigModule

LOOK = {
	"background_opacity", "border", "border_color", "border_width",
	"colorize_icons", "width", "scale",
}


class Notification(ConfigModule):
	name = "notification"
	title = "Notifications"
	order = 44
	table = "notification"

	def wanted(self, key):
		return key in LOOK


MODULE = Notification()
