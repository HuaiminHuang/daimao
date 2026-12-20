"""Compatibility imports for the DSH profile installer."""

from .adapters.dsh import DIRECTORY, FILES, RECEIPT, SOURCE, UI_DIRECTORY, install, status, uninstall

__all__ = ["DIRECTORY", "FILES", "RECEIPT", "SOURCE", "UI_DIRECTORY", "install", "status", "uninstall"]
