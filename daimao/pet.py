"""Compatibility imports for the Codex terminal and Mini atlas installer."""

from .adapters.pet import (
    DIR_FLAGS,
    LEGACY_MANIFEST,
    LIMITS,
    MANIFEST,
    MINI_COUNTS,
    MINI_MANIFEST,
    RECEIPT,
    SHEET,
    install,
    installed_name,
    status,
    uninstall,
)

__all__ = [
    "DIR_FLAGS", "LEGACY_MANIFEST", "LIMITS", "MANIFEST", "MINI_COUNTS", "MINI_MANIFEST",
    "RECEIPT", "SHEET", "install", "installed_name", "status", "uninstall",
]
