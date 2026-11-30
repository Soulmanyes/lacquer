"""The interface every area module fills in."""
from .. import values


class Module:
	# Section name in the theme file, and the first part of every key.
	name = ""
	# For front-ends: the section's title and its place in the list (low first).
	title = ""
	order = 100

	def detect(self) -> bool:
		"""Is the target installed and usable? If not the module is hidden."""
		return False

	def schema(self):
		"""Returns {key: values.Key} for everything this module can set."""
		return {}

	def needs(self, key, schema):
		"""Returns what must hold for `key` to do anything, as {other key:
		[values it may have]}; empty when nothing (`schema` is schema()).
		Front-ends hide the key while one of them has another value.
		Default: `enabled` of the nearest table above the key must be on."""
		parts = key.split(".")[:-1]
		while parts:
			switch = ".".join([*parts, "enabled"])
			if switch != key and switch in schema and schema[switch].type == "bool":
				return {switch: [True]}
			parts.pop()
		return {}

	def read(self, keys=None):
		"""Returns the live value of each key (all keys if None)."""
		return {}

	def validate(self, key, value):
		"""Returns the value in stored form, or raises values.Invalid."""
		return values.normalize(self.schema()[key], value)

	def risk(self, key, value) -> str | None:
		"""Returns why this value could leave the desktop unusable, or None."""

	def preview(self, changes):
		"""Shows {key: value} live without saving."""
		raise NotImplementedError

	def check(self, changes):
		"""Raises if the target did not take a value as given (it clamped or
		dropped it). Run after a preview; core then reverts the whole preview."""
		live = self.read(list(changes))
		off = [f"{k}: asked {v!r}, got {live.get(k)!r}" for k, v in changes.items() if not values.same(live.get(k), v)]
		if off:
			raise values.LacquerError(f"{self.name} did not take the values as given (out of range?): " + "; ".join(off))

	def keep(self, section):
		"""Makes {key: value} (the whole section) the saved config.

		Returns a list of warnings. On failure it restores what was saved
		before and raises LacquerError.
		"""
		raise NotImplementedError

	def revert(self):
		"""Puts back what was there before the preview."""
		raise NotImplementedError

	def unchanged(self, changes):
		"""The preview ends because every previewed value is to go back to
		what it was; `changes` holds the last of them, not yet shown."""
		self.revert()

	def sync(self):
		"""Something outside Lacquer changed what the kept look depends on
		(Noctalia's dark/light mode): bring the module's targets in line.
		Only called with no preview running. Returns a list of what it did."""
		return []

	def followed(self):
		"""Keys that another program's own UI also changes (Noctalia's
		wallpaper picker). For these the live value is the truth: Lacquer
		saves the live value whenever it saves the look or a theme, and a
		snapshot restore leaves them as they are, so an older saved copy
		never undoes a change made there."""
		return []

	def owns(self):
		"""What this module is the one writer of in other programs' config,
		for tools that edit the same config (hypr-dashboard reads it through
		`lacquer owned`): {program: {kind: {their name: full Lacquer key}}},
		or a list of file paths as a kind's value."""
		return {}

	def doctor(self, section):
		"""Returns findings: [{"level": "ok"|"warn"|"error", "check", "detail"}]."""
		return []

	def install(self, section):
		"""Hooks the module into the system. Returns a list of what it did."""
		return []
