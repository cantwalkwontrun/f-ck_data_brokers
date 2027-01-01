"""Resolve the package before the checkout's standalone CLI shim."""

from pathlib import Path


def pre_find_module_path(api):
    """Point PyInstaller at the package directory for this import."""
    api.search_dirs = [str(Path(__file__).resolve().parents[3] / 'src')]
