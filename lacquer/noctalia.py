"""Talking to Noctalia through `noctalia msg`.

Facts (v5.4.1): `config-get <path>` prints a value or a whole table as TOML.
`config-set <path> <TOML value>` saves to ~/.local/state/noctalia/settings.toml
and applies at once; there is no live-only mode and no unset. Errors come as
`error: ...` on stdout with exit code 0. Noctalia checks keys, types and
choices itself and clamps numbers that are out of range.
"""
import functools
import shutil
import subprocess
import tomllib
from typing import ClassVar

from . import tomlio
from .persistent import Persistent
from .values import COLOR, Invalid, Key, LacquerError, same

TYPES = {bool: "bool", int: "int", float: "float", str: "str"}

# Color settings take one of these role names or a "#rrggbb" color. The
# names are the palette keys of Noctalia's src/theme/fixed_palette.h.
ROLES = (
	"primary", "on_primary", "secondary", "on_secondary", "tertiary", "on_tertiary",
	"error", "on_error", "surface", "on_surface", "surface_container", "on_surface_variant",
	"outline_variant", "shadow", "hover", "on_hover",
)
ROLE_CHOICES = {role.replace("_", " ").capitalize(): role for role in ROLES}
# The settings (last part of a key) that hold such a color.
COLOR_SETTINGS = {"border", "border_color", "capsule_fill"}


def tokens(*values):
	"""{shown name: stored value} for tokens like `m3-tonal-spot`."""
	return {v.replace("-", " ").replace("_", " ").capitalize(): v for v in values}


def msg(*args):
	"""Runs one `noctalia msg` command and returns its output."""
	try:
		out = subprocess.run(["noctalia", "msg", *args], check=False, capture_output=True, text=True, timeout=5)
	except (OSError, subprocess.TimeoutExpired) as e:
		raise LacquerError(f"Noctalia did not answer `msg {args[0]}`: {e}") from e
	text = (out.stdout or out.stderr).strip()
	if out.returncode or text.startswith("error:"):
		raise LacquerError(f"Noctalia refused `{' '.join(args)}`: {text.removeprefix('error:').strip()}")
	return text


@functools.cache
def running():
	if shutil.which("noctalia") is None:
		return False
	try:
		msg("status")
	except LacquerError:
		return False
	return True


def config_get(path):
	"""A config value, or a table as a dict."""
	text = msg("config-get", path)
	try:
		return tomllib.loads(f"v = {text}")["v"]
	except tomllib.TOMLDecodeError:
		return tomllib.loads(text)


def config_set(path, value):
	msg("config-set", path, tomlio.literal(value))


def get(path):
	"""Place form (`noctalia:<config path>`): the value, or None if unset."""
	try:
		return config_get(path)
	except LacquerError:
		return None


def put(path, value):
	"""Place form. Noctalia has no unset, so None leaves the value alone.
	A value that is already live is skipped: every config-set makes Noctalia
	reload its config and plugins."""
	if value is not None and not same(get(path), value):
		config_set(path, value)


def scalars(table, wanted, prefix=""):
	"""Flattens a config table to {dotted key: value}, plain values only."""
	out = {}
	for name, value in table.items():
		key = prefix + name
		if isinstance(value, dict):
			out.update(scalars(value, wanted, key + "."))
		elif type(value) in TYPES and wanted(key):
			out[key] = round(value, 6) if isinstance(value, float) else value
	return out


class ConfigModule(Persistent):
	"""A module whose keys are plain values of one Noctalia config table.

	Subclasses set `name`, `table` and `wanted(key)`. Noctalia does not report
	ranges or choices, so those are checked by Noctalia on write. `choices`
	and `hints` add a value list or a picker, by whole key or by its last
	part (`position` for every bar); a key with choices refuses other values.
	The color settings get the "role" picker on their own.
	"""
	table = ""
	choices: ClassVar[dict] = {}
	hints: ClassVar[dict] = {}

	def __init__(self):
		self._schema = None

	def detect(self):
		return running()

	def wanted(self, key):
		return True

	def config_values(self):
		return scalars(config_get(self.table), self.wanted)

	def config_schema(self):
		schema = {}
		for key, value in self.config_values().items():
			kind = TYPES[type(value)]
			setting = key.rsplit(".", 1)[-1]
			hint = self.hints.get(key) or self.hints.get(setting) or ""
			listed = self.choices.get(key) or self.choices.get(setting)
			if kind == "str" and setting in COLOR_SETTINGS and not hint:
				hint, listed = "role", listed or ROLE_CHOICES
			schema[key] = Key(name=key, type=kind, choices=listed, hint=hint)
		return schema

	def validate(self, key, value):
		value = super().validate(key, value)
		spec = self.schema()[key]
		if spec.hint == "role" and value.startswith("#"):
			if not COLOR.match(value):
				raise Invalid(f"{key}: a color is \"#rrggbb\" or \"#rrggbbaa\", got {value!r}")
			return value.upper()  # Noctalia's own form
		if spec.choices and spec.hint != "role" and value not in spec.choices.values():
			raise Invalid(f"{key}: pick one of {', '.join(map(str, spec.choices.values()))}, got {value!r}")
		return value

	def schema(self):
		if self._schema is None:
			self._schema = self.config_schema()
		return self._schema

	def read(self, keys=None):
		live = self.config_values()
		return live if keys is None else {k: live[k] for k in keys if k in live}

	def write(self, changes):
		# Values that are already live are skipped (see put()).
		live = self.config_values()
		for key, value in changes.items():
			if not same(live.get(key), value):
				config_set(f"{self.table}.{key}", value)
