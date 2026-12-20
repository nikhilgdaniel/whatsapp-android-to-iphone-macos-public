#!/usr/bin/env python3
"""Offline, read-only high-signal privacy checks. Never print matched values.

Default scans tracked working-tree files. --history also inspects reachable Git
blobs and commit email metadata; it never edits history or changes visibility.
This is a limited release check, not a general secret detector or certification.
"""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path
import re
import subprocess

MAX_BLOB = 2 * 1024**2
MAX_OBJECTS = 20000
PATTERNS = {
    "personal_home_path": re.compile(r"/(?:Users|home)/(?!USER(?:/|\b)|USERNAME(?:/|\b)|example(?:/|\b))[A-Za-z0-9_.-]+"),
    "device_identifier": re.compile(r"\b[0-9a-fA-F]{8}-[0-9a-fA-F]{16}\b"),
    "phone_identity": re.compile(r"\b[0-9]{7,}@(s\.whatsapp\.net|lid)\b"),
    "email_address": re.compile(r"(?<![\w.+-])[\w.+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}"),
}
RESERVED_DEVICE = re.compile(r"00000000-000000000000000[0-9A-Fa-f]\Z")
PRIVATE_SUFFIXES = ('.db','.sqlite','.sqlite3','.crypt15','.crypt14','.ipa','.key','.pem','.p12','.log')


def inspect_path(name: str) -> list[str]:
    path = Path(name)
    if (any(p in {'work','backups','.venv'} for p in path.parts) or
            path.name in {'HANDOFF.local.md','observations.json'} or
            path.name.startswith(('.env','migration-report')) or
            any(path.name.endswith(s) for s in PRIVATE_SUFFIXES) or
            any(suffix in path.name for suffix in ('.sqlite-wal','.sqlite-shm','.db-wal','.db-shm'))):
        return ['private_artifact_path']
    return []


def safe_email(value: str) -> bool:
    local,domain = value.rsplit('@',1)
    # A diff's +@decorator is source syntax, not a person's email identity.
    return (not any(c.isalnum() or c=='_' for c in local) or
            domain.lower().endswith(('.invalid','.test','.example','.localhost')) or
            domain.lower() in {'example.com','example.org','example.net','users.noreply.github.com',
                               's.whatsapp.net','g.us','github.com'} or
            domain.lower().endswith('.users.noreply.github.com'))


def inspect_text(text: str) -> list[dict]:
    # GitHub evidence JSON can embed escaped source patches. Split escaped
    # whitespace so a decorator is not mistaken for an email after a literal n,
    # and actual addresses embedded after escaped newlines are still inspected.
    text = text.replace(r'\n','\n').replace(r'\r','\r').replace(r'\t','\t')
    findings = []
    for line_no,line in enumerate(text.splitlines(),1):
        for rule,pattern in PATTERNS.items():
            for match in pattern.finditer(line):
                value = match.group(0)
                if rule=='device_identifier' and RESERVED_DEVICE.fullmatch(value):
                    continue
                if rule=='email_address' and safe_email(value):
                    continue
                findings.append({'rule':rule,'line':line_no})
                break
    return findings


def git(root: Path, *args: str) -> bytes:
    return subprocess.check_output(['git',*args],cwd=root,stderr=subprocess.DEVNULL)


def scan_current(root: Path) -> list[dict]:
    findings = []
    for raw in git(root,'ls-files','-z').split(b'\0'):
        if not raw:
            continue
        name = raw.decode('utf-8','surrogateescape')
        # Report only rule/line counts, never contents or identifying filenames.
        findings.extend({'scope':'current','rule':rule} for rule in inspect_path(name))
        path = root/name
        if path.is_symlink() or not path.is_file():
            findings.append({'scope':'current','rule':'linked_or_missing_tracked_file'})
            continue
        if path.stat().st_size>MAX_BLOB:
            findings.append({'scope':'current','rule':'oversized_blob_manual_review'})
            continue
        text = path.read_bytes().decode('utf-8','replace')
        findings.extend({'scope':'current',**item} for item in inspect_text(text))
    return findings


def scan_history(root: Path) -> list[dict]:
    findings = []
    metadata = git(root,'log','--all','--format=%ae%x00%ce').decode('utf-8','replace')
    for row in metadata.splitlines():
        if any(not e.endswith('@users.noreply.github.com') for e in row.split('\0')):
            findings.append({'scope':'history','rule':'non_noreply_commit_email'})
    objects = git(root,'rev-list','--objects','--all').splitlines()
    if len(objects)>MAX_OBJECTS:
        return findings+[{'scope':'history','rule':'object_limit_manual_review'}]
    process = subprocess.Popen(['git','cat-file','--batch'],cwd=root,stdin=subprocess.PIPE,stdout=subprocess.PIPE,
                               stderr=subprocess.DEVNULL)
    try:
        for row in objects:
            ident,_,name = row.partition(b' ')
            if name:
                findings.extend({'scope':'history','rule':r} for r in inspect_path(name.decode('utf-8','replace')))
            process.stdin.write(ident+b'\n')
            process.stdin.flush()
            header = process.stdout.readline().split()
            if len(header)!=3:
                raise ValueError('unreadable Git object')
            kind,size = header[1],int(header[2])
            if size>MAX_BLOB:
                if kind==b'blob':
                    findings.append({'scope':'history','rule':'oversized_blob_manual_review'})
                remaining = size
                while remaining:
                    chunk = process.stdout.read(min(remaining,1024**2))
                    if not chunk:
                        raise ValueError('truncated Git object')
                    remaining -= len(chunk)
            else:
                content = process.stdout.read(size)
                if len(content)!=size:
                    raise ValueError('truncated Git object')
                if kind==b'blob':
                    findings.extend({'scope':'history',**item} for item in inspect_text(content.decode('utf-8','replace')))
            if process.stdout.read(1)!=b'\n':
                raise ValueError('invalid Git object framing')
        process.stdin.close()
        if process.wait()!=0:
            raise ValueError('Git object scan failed')
    finally:
        if not process.stdin.closed:
            process.stdin.close()
        if process.poll() is None:
            process.terminate()
            process.wait()
        process.stdout.close()

    return findings


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--history',action='store_true',help='Include reachable Git history and author/committer emails')
    parser.add_argument('--repo',type=Path,default=Path('.'))
    args = parser.parse_args(argv)
    try:
        findings = scan_current(args.repo)
        if args.history:
            findings += scan_history(args.repo)
        counts = Counter(item['scope']+':'+item['rule'] for item in findings)
        print(json.dumps({'status':'review_required' if findings else 'passed',
                          'scope':'current_and_reachable_history' if args.history else 'tracked_current_files_only',
                          'findings':dict(sorted(counts.items())),
                          'matched_values_included':False,'history_rewritten':False,
                          'repository_visibility_changed':False},indent=2))
        return 1 if findings else 0
    except (OSError,ValueError,subprocess.SubprocessError):
        print('Privacy check could not complete; no matched values were printed.')
        return 2


if __name__=='__main__':
    raise SystemExit(main())
