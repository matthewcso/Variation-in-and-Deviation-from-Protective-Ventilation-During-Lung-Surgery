"""Vendored offline PII/secret auditing utilities (`shush`, MIT)."""

from __future__ import annotations

from typing import Any

__all__ = [
    "HASH_COL_IGNORED_LABELS",
    "assert_shush_clean",
    "scan_dataframe_with_shush",
    "scan_file_with_shush",
    "scan_text_with_shush",
    "scrub_dataframe_with_shush",
]


def __getattr__(name: str) -> Any:
    if name in __all__:
        from utils import shush_audit

        return getattr(shush_audit, name)
    raise AttributeError(f"module 'utils' has no attribute {name!r}")
