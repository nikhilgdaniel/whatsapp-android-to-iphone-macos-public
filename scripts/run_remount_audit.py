#!/usr/bin/env python3
"""Research worker: one read-only audit, private plan/progress/results, no retries."""
import fcntl
import json
import os
from pathlib import Path
import stat
import subprocess
import sys
import time

from wamigrate import __version__
from wamigrate.backup.catalog import _json
from wamigrate.backup.remount import audit_remount
from wamigrate.local import MigrationError, open_regular


def main():
    if len(sys.argv) != 2:
        print('Use an owned private research plan file.', flush=True)
        return 2
    plan_path = Path(sys.argv[1])
    with open_regular(plan_path) as file:
        info = os.fstat(file.fileno())
        if info.st_uid != os.getuid() or info.st_mode & 0o077 or info.st_nlink != 1:
            raise MigrationError('Research plan must be owned, private and single-linked.')
        encoded = file.read(65537)
    if len(encoded) > 65536:
        raise MigrationError('Research plan exceeds its limit.')
    plan = json.loads(encoded)
    run = plan_path.parent
    info = run.lstat()
    if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
        raise MigrationError('Research run must be an owned private real directory.')
    revision = subprocess.run(['git', 'rev-parse', 'HEAD'], capture_output=True, text=True, check=True, timeout=10).stdout.strip()
    if plan['engine_version'] != __version__ or plan['engine_commit'] != revision:
        raise MigrationError('Research plan and loaded engine revision do not match.')
    lock = os.open(Path(plan['work_dir']) / 'remount-audit.lock', os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW, 0o600)
    try:
        info = os.fstat(lock)
        if not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077 or info.st_nlink != 1:
            raise MigrationError('Audit worker lock is unsafe.')
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        _json(run / 'started.private.json', {'engine_version': __version__, 'engine_commit': revision,
                                           'pid': os.getpid(), 'started_unix': time.time()})
        journal = os.open(run / 'progress.jsonl', os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        started = time.monotonic()
        with os.fdopen(journal, 'w') as events:
            def progress(counts):
                event = {'elapsed_seconds': round(time.monotonic() - started), **counts}
                events.write(json.dumps(event) + '\n'); events.flush()
                print(json.dumps(event), flush=True)
            progress({'files_hashed': 0, 'directories': 0, 'bytes_hashed': 0})
            try:
                output, report = audit_remount(Path(plan['source']), Path(plan['catalog_run']), Path(plan['work_dir']),
                                               timeout_seconds=plan['timeout_seconds'], progress=progress)
            except BaseException as exc:
                _json(run / 'failure.private.json', {'status': 'failed', 'error_class': type(exc).__name__,
                                                    'elapsed_seconds': round(time.monotonic() - started)})
                print('Read-only audit stopped; private failure evidence retained. No retry performed.', flush=True)
                return 1
            progress({key: report[key] for key in ('files_hashed', 'directories', 'bytes_hashed')})
            _json(run / 'result.private.json', {'status': 'completed', 'output_run': str(output), 'report': report,
                                               'elapsed_seconds': round(time.monotonic() - started)})
            print('Read-only content audit completed; full backup, protection and recovery remain unverified.', flush=True)
        return 0
    finally:
        os.close(lock)


if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except (OSError, ValueError, KeyError, MigrationError, subprocess.SubprocessError) as error:
        print('Research audit could not start (' + type(error).__name__ + '); existing evidence preserved.', flush=True)
        raise SystemExit(1)
