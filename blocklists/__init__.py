"""Turns open block lists into checked, signed files. Python standard library only."""


class StopRelease(Exception):
    """Something looks wrong, so nothing new may be published."""
