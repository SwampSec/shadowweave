# shadowweave/labs/__init__.py
"""Interactive OSAI practice labs powered by local LM Studio inference."""

from shadowweave.labs.registry import all_definitions, available_labs, load_lab

__all__ = ["all_definitions", "available_labs", "load_lab"]
