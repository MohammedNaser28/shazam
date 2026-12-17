"""Backend interface and implementations for Shazam."""
from .base import FingerprintBackend
from .mock import MockBackend
from .logic_adapter import LogicBackend

__all__ = ["FingerprintBackend", "MockBackend", "LogicBackend"]
