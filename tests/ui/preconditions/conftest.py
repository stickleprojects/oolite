"""Every test in this folder is a precondition: the matrix's "preconditions" column, part of the smoke test, measuring no window.
pytest does not apply a pytestmark set here, so the plugin reads ui_defaults instead (#109)."""
from oolite_ui_test_framework.markers import Column, smoke

ui_defaults = smoke(Column.PRECONDITIONS, window=[])
