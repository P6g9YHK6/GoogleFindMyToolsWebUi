"""Shared read/write primitives for the small locked YAML config/state files
under webui/ (settings_store.py, device_location_store.py,
forwarders/config_store.py, forwarders/latest_values_store.py) - one
implementation instead of four near-identical copies, and atomic writes.
"""

import contextlib
import errno
import os
from pathlib import Path

import yaml


class StoreUnreadable(Exception):
    """A file that couldn't be read is about to be written over. Refused, so
    whatever is still in it can be repaired by hand."""

    def __init__(self, path: Path):
        super().__init__(f"{path.name} can't be read, so nothing was saved. Fix the file or restore a copy of it.")


def read_yaml_dict(path: Path) -> tuple[dict, bool]:
    """(data, ok). Missing/empty file -> ({}, True) - a legitimate "nothing
    saved yet" state, not a failure. Unreadable/corrupt/non-mapping file ->
    ({}, False)."""
    if not path.exists():
        return {}, True
    try:
        with path.open(encoding="utf-8") as f:
            data = yaml.safe_load(f)
    except (yaml.YAMLError, OSError, UnicodeDecodeError):
        return {}, False
    if data is None:
        return {}, True
    if not isinstance(data, dict):
        return {}, False
    return data, True


def write_yaml_dict(path: Path, data: dict, private: bool = False) -> None:
    """Atomic write (tempfile + rename) so a crash or a full disk mid-write
    can't leave a truncated/corrupt file behind. private: readable by the
    owner only, for the files that hold credentials."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path = Path(os.path.realpath(path))
    text = yaml.safe_dump(data, sort_keys=False, allow_unicode=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    try:
        with open(tmp, "w", encoding="utf-8", opener=_private_opener if private else None) as f:
            f.write(text)
            f.flush()
            os.fsync(f.fileno())
        tmp.replace(path)
    except OSError as e:
        tmp.unlink(missing_ok=True)
        # A file mounted on its own (docker -v auth.yaml:...) can't be replaced
        if e.errno not in (errno.EBUSY, errno.EXDEV):
            raise
        path.write_text(text, encoding="utf-8")


def _private_opener(path, flags):
    fd = os.open(path, flags, 0o600)
    with contextlib.suppress(OSError):  # not every network share has modes
        os.fchmod(fd, 0o600)
    return fd
