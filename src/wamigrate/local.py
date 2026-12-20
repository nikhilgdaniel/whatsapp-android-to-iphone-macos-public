"""Private local staging and sanitized failures shared by source-only commands."""
from __future__ import annotations

import hashlib
import os
import stat
import uuid
from pathlib import Path


class MigrationError(Exception):
    """Only fixed, content-free messages should cross the CLI boundary."""


def new_run(work: Path, stage: str) -> Path:
    if work.is_symlink():
        raise MigrationError("The work directory must not be a symlink.")
    work.mkdir(mode=0o700, parents=True, exist_ok=True)
    info = work.stat()
    if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
        raise MigrationError("Use an owned private work directory with permissions 0700.")
    run = work / f"{stage}-{uuid.uuid4().hex}"
    run.mkdir(mode=0o700)
    return run


def open_regular(path: Path):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    try:
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            raise MigrationError("Input must be a regular file, not a symlink or special file.")
        return os.fdopen(fd, "rb")
    except BaseException:
        os.close(fd)
        raise


def signature(file) -> tuple[int, ...]:
    value = os.fstat(file.fileno())
    return value.st_dev, value.st_ino, value.st_size, value.st_mtime_ns, value.st_ctime_ns


def sha256_file(path: Path) -> str:
    result = hashlib.sha256()
    with open_regular(path) as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            result.update(chunk)
    return result.hexdigest()


def publish_without_overwrite(temporary: Path, destination: Path) -> None:
    # A hard link is atomic and fails if destination already exists, including a symlink.
    os.link(temporary, destination)
    temporary.unlink()
