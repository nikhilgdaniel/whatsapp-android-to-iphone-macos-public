"""Journaled, byte-preserving host operations for a newly allocated capture only.

No reopen/resume API, unlink, rmdir, overwrite rename, protocol replay or restore.
Retention sits outside the protocol's data tree. An interrupted operation poisons
the session; its journal and every partially produced object remain for inspection.
"""
from __future__ import annotations

from contextlib import ExitStack, contextmanager, suppress
import ctypes
import ctypes.util
import json
import os
from pathlib import Path, PurePosixPath
import re
import stat
import sys
import threading
import time

from ..local import MigrationError

MAX_ENTRIES = 1_000_000
_TOKEN = object()


class OperationStop(MigrationError):
    """Fixed reason only: do not interpolate device paths or upstream messages."""


def rename_exclusive(source_fd: int, source: str, target_fd: int, target: str):
    """Kernel no-replace rename; there is deliberately no check-then-rename fallback."""
    library = ctypes.CDLL(ctypes.util.find_library("c"), use_errno=True)
    if sys.platform == "darwin" and hasattr(library, "renameatx_np"):
        function, flag = library.renameatx_np, 0x00000004  # SDK sys/stdio.h: RENAME_EXCL
    elif sys.platform.startswith("linux") and hasattr(library, "renameat2"):
        function, flag = library.renameat2, 1  # RENAME_NOREPLACE
    else:
        raise OperationStop("exclusive_rename_unavailable")
    function.argtypes = [ctypes.c_int, ctypes.c_char_p, ctypes.c_int, ctypes.c_char_p, ctypes.c_uint]
    function.restype = ctypes.c_int
    if function(source_fd, os.fsencode(source), target_fd, os.fsencode(target), flag) != 0:
        code = ctypes.get_errno()
        raise OSError(code, os.strerror(code))  # No private filename in the exception.


def _identity(info):
    return info.st_dev, info.st_ino


def _signature(info):
    return (_identity(info), info.st_mode, info.st_nlink, info.st_size,
            info.st_mtime_ns, info.st_ctime_ns)


class CaptureOperations:
    def __init__(self, token, root: Path, device: str, descriptors: list[int], timeout: float):
        if token is not _TOKEN:
            raise OperationStop("fresh_allocation_required")
        self.root, self.device, self.timeout = root, device, timeout
        self.data = root / "data"
        self._parent_fd, self._root_fd, self._data_fd, self._retained_fd, self._journal_fd = descriptors
        self._bindings = {name: _identity(os.fstat(fd)) for name, fd in (
            ("root", self._root_fd), ("data", self._data_fd),
            ("retained", self._retained_fd), ("journal", self._journal_fd))}
        fd = os.open("operations.private.jsonl", os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,
                     0o600, dir_fd=self._journal_fd)
        self._log = os.fdopen(fd, "w", encoding="utf-8")
        self._lock = threading.Lock()
        self.failed = self.closed = False
        self.completed_operations = self.retained_objects = 0
        self._counter = 0
        self._record("fresh_session", device_directory=device, no_reopen=True,
                     deletions_permitted=False, transport_completion_claimed=False)
        os.fsync(self._journal_fd)

    @classmethod
    def create(cls, root: Path, device: str, *, timeout_seconds: float = 120):
        import math
        if (not isinstance(device, str) or not re.fullmatch(r"[A-Za-z0-9-]{1,128}", device)
                or not math.isfinite(timeout_seconds) or timeout_seconds <= 0):
            raise OperationStop("invalid_capture_binding")
        root = root.parent.resolve(strict=True) / root.name
        descriptors = []
        try:
            parent = os.open(root.parent, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
            descriptors.append(parent)
            os.mkdir(root.name, mode=0o700, dir_fd=parent)  # Existing attempt always refused.
            attempt = os.open(root.name, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=parent)
            descriptors.append(attempt)
            for name in ("data", "retained", "journal"):
                os.mkdir(name, mode=0o700, dir_fd=attempt)
                descriptors.append(os.open(name, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=attempt))
            os.fsync(attempt)
            os.fsync(parent)
            return cls(_TOKEN, root, device, descriptors, timeout_seconds)
        except BaseException:
            for fd in descriptors:
                os.close(fd)
            # Partial allocation remains. Never clean up or reuse it automatically.
            raise

    def _record(self, stage, **values):
        self._log.write(json.dumps({"stage": stage, **values}, ensure_ascii=True) + "\n")
        self._log.flush()
        os.fsync(self._log.fileno())
        self._journal_signature = _signature(os.fstat(self._log.fileno()))

    def _bound(self):
        if self.closed or self.failed:
            raise OperationStop("capture_session_not_active")
        for name, parent, binding in ((self.root.name, self._parent_fd, "root"), ("data", self._root_fd, "data"),
                                      ("retained", self._root_fd, "retained"), ("journal", self._root_fd, "journal")):
            info = os.stat(name, dir_fd=parent, follow_symlinks=False)
            if not stat.S_ISDIR(info.st_mode) or _identity(info) != self._bindings[binding]:
                raise OperationStop("capture_directory_binding_changed")
        journal = os.stat("operations.private.jsonl", dir_fd=self._journal_fd, follow_symlinks=False)
        if (_signature(journal) != self._journal_signature or journal.st_nlink != 1
                or not stat.S_ISREG(journal.st_mode)):
            raise OperationStop("capture_journal_binding_changed")

    def _parts(self, value):
        if (not isinstance(value, str) or not value or len(os.fsencode(value)) > 4096
                or any(c in value for c in ("\x00", "\\", ":"))):
            raise OperationStop("invalid_operation_path")
        path = PurePosixPath(value)
        parts = path.parts
        if (path.is_absolute() or str(path) != value or len(parts) < 2
                or any(part in (".", "..") for part in parts) or parts[0] != self.device):
            raise OperationStop("operation_outside_device_tree")
        return parts

    @contextmanager
    def _parent(self, parts, *, create=False, missing_ok=False):
        fd = os.dup(self._data_fd)
        try:
            for index, part in enumerate(parts[:-1]):
                try:
                    child = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=fd)
                except FileNotFoundError:
                    if not create:
                        if missing_ok:
                            yield None, parts[-1]
                            return
                        raise
                    self._record("create_parent_intent", path="/".join(parts[:index + 1]))
                    os.mkdir(part, mode=0o700, dir_fd=fd)
                    os.fsync(fd)
                    child = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=fd)
                if os.fstat(child).st_dev != os.fstat(self._data_fd).st_dev:
                    os.close(child)
                    raise OperationStop("operation_crosses_filesystem")
                os.close(fd)
                fd = child
            yield fd, parts[-1]
        finally:
            os.close(fd)

    @staticmethod
    def _info(parent, name):
        try:
            return os.stat(name, dir_fd=parent, follow_symlinks=False)
        except FileNotFoundError:
            return None

    def _tree(self, parent, name, *, sync=False):
        """Validate all descendants without following links, including directory targets."""
        count = 0
        def visit(at, leaf, prefix):
            nonlocal count
            count += 1
            if count > MAX_ENTRIES or time.monotonic() > self._deadline:
                raise OperationStop("operation_budget_exceeded")
            before = os.stat(leaf, dir_fd=at, follow_symlinks=False)
            if (before.st_dev != os.fstat(self._data_fd).st_dev or before.st_uid != os.getuid()
                    or not (stat.S_ISREG(before.st_mode) or stat.S_ISDIR(before.st_mode))
                    or (stat.S_ISREG(before.st_mode) and before.st_nlink != 1)):
                raise OperationStop("unsafe_operation_object")
            flags = os.O_RDONLY | os.O_NOFOLLOW | (os.O_DIRECTORY if stat.S_ISDIR(before.st_mode) else 0)
            fd = os.open(leaf, flags, dir_fd=at)
            try:
                if _signature(before) != _signature(os.fstat(fd)):
                    raise OperationStop("operation_source_changed")
                result = [(prefix, _signature(before))]
                if stat.S_ISDIR(before.st_mode):
                    with os.scandir(fd) as listing:
                        names = []
                        for child in listing:
                            if count + len(names) >= MAX_ENTRIES or time.monotonic() > self._deadline:
                                raise OperationStop("operation_budget_exceeded")
                            names.append(child.name)
                    for child in sorted(names):
                        result.extend(visit(fd, child, prefix + "/" + child))
                if _signature(before) != _signature(os.fstat(fd)):
                    raise OperationStop("operation_source_changed")
                if sync:
                    os.fsync(fd)
                return result
            finally:
                os.close(fd)
        return visit(parent, name, "")

    @contextmanager
    def _request(self, kind, paths):
        if not self._lock.acquire(blocking=False):
            raise OperationStop("parallel_host_operation_refused")
        operation_fd = None
        try:
            self._bound()
            if (not paths and kind != "retain_removal") or len(paths) > MAX_ENTRIES:
                raise OperationStop("invalid_operation_plan")
            parts = [self._parts(value) for value in paths]
            unique = sorted(set(parts))
            for left, right in zip(unique, unique[1:]):
                if right[:len(left)] == left:
                    raise OperationStop("overlapping_operation_paths")
            self._counter += 1
            op = f"{self._counter:08d}"
            self._deadline = time.monotonic() + self.timeout
            self._record("operation_intent", operation=op, kind=kind, paths=paths)
            os.mkdir(op, mode=0o700, dir_fd=self._retained_fd)
            os.fsync(self._retained_fd)
            operation_fd = os.open(op, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=self._retained_fd)
            yield op, operation_fd, parts
            self._bound()
            self._record("host_operation_complete", operation=op, kind=kind)
            self.completed_operations += 1
        except BaseException as error:
            self.failed = True
            with suppress(Exception):
                self._record("host_operation_failed", reason=type(error).__name__,
                             host_errno=error.errno if isinstance(error, OSError) else None)
            raise
        finally:
            if operation_fd is not None:
                os.close(operation_fd)
            self._lock.release()

    def _preserve(self, parent, name, op, retained, slot, original):
        if self._info(parent, name) is None:
            return
        self._tree(parent, name, sync=True)
        previous = f"previous-{slot:08d}"
        self._record("retain_intent", operation=op, path=original, retained=previous)
        rename_exclusive(parent, name, retained, previous)
        os.fsync(parent)
        os.fsync(retained)
        self.retained_objects += 1
        self._record("retained", operation=op, retained=previous)

    def move_many(self, moves):
        if not isinstance(moves, dict) or not moves:
            raise OperationStop("invalid_move_plan")
        paths = [path for pair in moves.items() for path in pair]
        with self._request("move", paths) as (op, retained, parts):
            for index, (source, target) in enumerate(moves.items()):
                a, b = parts[index * 2:index * 2 + 2]
                if a == b:
                    raise OperationStop("same_object_operation")
                with self._parent(a) as (src, name), self._parent(b, create=True) as (dst, dest):
                    before = self._info(src, name)
                    if before is None:
                        raise OperationStop("operation_source_missing")
                    other = self._info(dst, dest)
                    if other is not None and _identity(before) == _identity(other):
                        raise OperationStop("same_object_operation")
                    self._tree(src, name, sync=True)
                    self._preserve(dst, dest, op, retained, index, target)
                    self._record("move_intent", operation=op, source=source, target=target)
                    rename_exclusive(src, name, dst, dest)
                    os.fsync(src)
                    os.fsync(dst)
                    self._record("moved", operation=op, source=source, target=target)

    def remove_many(self, paths):
        if not isinstance(paths, list):
            raise OperationStop("invalid_remove_plan")
        with self._request("retain_removal", paths) as (op, retained, parts):
            for index, (path, relative) in enumerate(zip(paths, parts)):
                with self._parent(relative, missing_ok=True) as (parent, name):
                    if parent is not None:
                        self._preserve(parent, name, op, retained, index, path)
                    else:
                        self._record("absent_removal_noop", operation=op)

    def _copy_tree(self, source, name, destination, target):
        before = os.stat(name, dir_fd=source, follow_symlinks=False)
        if time.monotonic() > self._deadline:
            raise OperationStop("operation_budget_exceeded")
        if stat.S_ISDIR(before.st_mode):
            os.mkdir(target, mode=0o700, dir_fd=destination)
            with ExitStack() as stack:
                src = os.open(name, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=source)
                stack.callback(os.close, src)
                dst = os.open(target, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=destination)
                stack.callback(os.close, dst)
                if _signature(os.fstat(src)) != _signature(before):
                    raise OperationStop("operation_source_changed")
                with os.scandir(src) as entries:
                    for child in entries:
                        self._copy_tree(src, child.name, dst, child.name)
                if _signature(os.fstat(src)) != _signature(before):
                    raise OperationStop("operation_source_changed")
                os.fsync(dst)
        elif stat.S_ISREG(before.st_mode) and before.st_nlink == 1:
            with ExitStack() as stack:
                src = os.open(name, os.O_RDONLY | os.O_NOFOLLOW, dir_fd=source)
                stack.callback(os.close, src)
                if _signature(os.fstat(src)) != _signature(before):
                    raise OperationStop("operation_source_changed")
                dst = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600, dir_fd=destination)
                stack.callback(os.close, dst)
                copied = 0
                while block := os.read(src, 1024 * 1024):
                    copied += len(block)
                    if copied > before.st_size or time.monotonic() > self._deadline:
                        raise OperationStop("operation_source_changed_or_budget_exceeded")
                    view = memoryview(block)
                    while view:
                        written = os.write(dst, view)
                        if written <= 0:
                            raise OperationStop("copy_write_failed")
                        view = view[written:]
                if copied != before.st_size or _signature(os.fstat(src)) != _signature(before):
                    raise OperationStop("operation_source_changed")
                os.fsync(dst)
        else:
            raise OperationStop("unsafe_operation_object")

    def copy(self, source, target):
        with self._request("copy", [source, target]) as (op, retained, parts):
            if parts[0] == parts[1]:
                raise OperationStop("same_object_operation")
            with self._parent(parts[0]) as (src, name), self._parent(parts[1], create=True) as (dst, dest):
                before = self._tree(src, name)
                other = self._info(dst, dest)
                if other is not None and _identity(self._info(src, name)) == _identity(other):
                    raise OperationStop("same_object_operation")
                self._copy_tree(src, name, retained, "incoming")
                if self._tree(src, name) != before:
                    raise OperationStop("operation_source_changed")
                self._tree(retained, "incoming", sync=True)
                self._preserve(dst, dest, op, retained, 0, target)
                self._record("copy_publish_intent", operation=op, target=target)
                rename_exclusive(retained, "incoming", dst, dest)
                os.fsync(retained)
                os.fsync(dst)
                self._record("copied", operation=op, source=source, target=target)

    def close(self):
        if self.closed:
            return
        try:
            self._record("session_closed", failed=self.failed, host_operations=self.completed_operations,
                         retained_objects=self.retained_objects, transport_completion_claimed=False)
        finally:
            self.closed = True
            self._log.close()
            for fd in (self._journal_fd, self._retained_fd, self._data_fd, self._root_fd, self._parent_fd):
                os.close(fd)
