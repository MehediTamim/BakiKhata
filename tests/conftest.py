"""Pytest setup shared by every test.
Hypothesis has no per-example deadline because CPU timing varies under parallel load."""

from hypothesis import settings

settings.register_profile("baki-khata", deadline=None)
settings.load_profile("baki-khata")
