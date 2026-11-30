"""Noctalia dock look: opacity, blur, border, corners, shadow, icon size and
spacing. Which apps it shows, position, auto-hide and layer are behaviour.
"""
from ..noctalia import ConfigModule

LOOK = {
	"background_opacity", "active_opacity", "inactive_opacity", "compositor_blur",
	"border", "border_width", "shadow", "icon_shadow", "concave_edge_corners",
	"radius", "radius_top_left", "radius_top_right", "radius_bottom_left", "radius_bottom_right",
	"icon_size", "icon_saturation", "colorize_icons", "active_scale", "inactive_scale",
	"magnification", "magnification_scale", "item_spacing", "main_axis_padding",
	"cross_axis_padding", "margin_edge", "margin_ends", "show_dots",
}


class Dock(ConfigModule):
	name = "dock"
	title = "Dock"
	order = 42
	table = "dock"

	def wanted(self, key):
		return key in LOOK


MODULE = Dock()
