"""Versioned source-only adapter over independently verified relationship evidence.

This is deliberately a partial source representation, not semantic normalization
or an iOS writer. The exact input bundle is retained without format changes.
"""
from __future__ import annotations

from contextlib import contextmanager
from itertools import zip_longest
import json
import math
import os
from pathlib import Path
import re
import sqlite3
import tempfile
import time

from .. import __version__
from ..doctor import write_report
from ..local import MigrationError, new_run, open_regular, publish_without_overwrite, sha256_file, signature
from .archive import copy_private, schema_digest, REPORT_LIMIT
from .inspect import inspect_database
from .normalization import disposition_rows
from .relationships import FILES as INPUT_FILES, verify_relationships

FORMAT = 'wamigrate-normalized-source-relationships-v1'
APPLICATION_ID = 0x57414D4E
MAX_OUTPUT = 16 * 1024**3
INPUT = 'relationship-input'
FILES = {INPUT, 'normalized.sqlite', 'migration-report.json'}
SCHEMA = """
CREATE TABLE metadata (key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE source_message (
    source_row_id INTEGER PRIMARY KEY, message_id TEXT NOT NULL UNIQUE,
    disposition TEXT NOT NULL CHECK(disposition IN ('unsupported','unresolved','sentinel_candidate')),
    reasons_json TEXT NOT NULL,
    star_state TEXT NOT NULL CHECK(star_state IN ('raw_zero','raw_one','null','unexpected','unavailable')),
    star_payload TEXT NOT NULL,
    UNIQUE(source_row_id,message_id));
CREATE TABLE reply_evidence (
    ordinal INTEGER PRIMARY KEY, reply_message_id TEXT REFERENCES source_message(message_id),
    outcome TEXT NOT NULL CHECK(outcome IN ('invalid_reference_shape','conflicting_quote_rows','missing_reply',
      'unresolved_chat_identity','outside_same_chat_scope','missing_target','ambiguous_target','self_reference',
      'field_mismatch','outside_observed_shape','consistent_observed_shape')),
    evidence_state TEXT NOT NULL CHECK(evidence_state IN ('structural_only','unresolved')),
    namespace TEXT CHECK(namespace IN ('lid','s.whatsapp.net','g.us','other')),
    references_payload TEXT NOT NULL, field_mismatches_json TEXT NOT NULL);
CREATE TABLE reply_candidate (
    quote_ordinal INTEGER NOT NULL REFERENCES reply_evidence(ordinal),
    position INTEGER NOT NULL CHECK(position IN (1,2)),
    source_row_id INTEGER NOT NULL, message_id TEXT NOT NULL,
    PRIMARY KEY(quote_ordinal,position),
    FOREIGN KEY(source_row_id,message_id) REFERENCES source_message(source_row_id,message_id));
"""
ORDER = {'metadata':'key', 'source_message':'source_row_id', 'reply_evidence':'ordinal',
         'reply_candidate':'quote_ordinal,position'}


def _limits(timeout_seconds, max_input_bytes, max_output_bytes):
    if (not isinstance(timeout_seconds,(int,float)) or isinstance(timeout_seconds,bool) or
            not math.isfinite(timeout_seconds) or timeout_seconds<=0 or
            type(max_input_bytes) is not int or max_input_bytes<=0 or
            type(max_output_bytes) is not int or not REPORT_LIMIT<max_output_bytes<=MAX_OUTPUT):
        raise MigrationError('Normalization limits must be positive, finite and within the output ceiling.')


def _inventory(root, names):
    """Only fixed engine-owned paths; signatures include directory replacement."""
    info = root.lstat()
    if root.is_symlink() or not root.is_dir() or info.st_uid!=os.getuid() or info.st_mode&0o077:
        raise MigrationError('Use an owned private normalization directory without links.')
    if {p.name for p in root.iterdir()}!=set(names):
        raise MigrationError('Normalization input/output is incomplete or contains unexpected files.')
    result = {}
    for name in sorted(names):
        if name==INPUT and set(names)==FILES:
            # Its ownership, entries and signature are checked by a separate
            # _inventory call; it is the only permitted child directory.
            continue
        with open_regular(root/name) as file:
            stat = os.fstat(file.fileno())
            if stat.st_uid!=os.getuid() or stat.st_mode&0o077 or stat.st_nlink!=1:
                raise MigrationError('Normalization files must be private owned regular files without hard links.')
            result[name] = signature(file)
    return (info.st_dev,info.st_ino,info.st_mtime_ns,info.st_ctime_ns),result


def _hashes(root, names):
    return {name:{'sha256':sha256_file(root/name),'bytes':(root/name).stat().st_size} for name in sorted(names)}


def _copy_input(original, target, limits):
    before = _inventory(original,INPUT_FILES)
    if (sum(s[2] for s in before[1].values())+REPORT_LIMIT>limits['max_output_bytes'] or
            before[1]['source.sqlite'][2]>limits['max_input_bytes'] or
            before[1]['migration-report.json'][2]>REPORT_LIMIT):
        raise MigrationError('Relationship input exceeds normalization limits.')
    target.mkdir(mode=0o700)
    remaining = limits['max_output_bytes']-REPORT_LIMIT
    for name in sorted(INPUT_FILES):
        _,size = copy_private(original/name,target/name,remaining)
        remaining -= size
    report = verify_relationships(target,**limits)
    if _inventory(original,INPUT_FILES)!=before:
        raise MigrationError('Relationship input changed while it was copied.')
    if _hashes(original,INPUT_FILES)!=_hashes(target,INPUT_FILES):
        raise MigrationError('Relationship input copy does not match the verified bundle.')
    return report,before


@contextmanager
def _read(path, deadline):
    # Called only on owned frozen scratch copies or this new run's verified input.
    db = sqlite3.connect(path.resolve().as_uri()+'?mode=ro&immutable=1',uri=True)
    try:
        db.execute('PRAGMA trusted_schema=OFF')
        db.execute('PRAGMA query_only=ON')
        db.setlimit(sqlite3.SQLITE_LIMIT_LENGTH,20*1024**2)
        db.setlimit(sqlite3.SQLITE_LIMIT_SQL_LENGTH,1024**2)
        db.set_progress_handler(lambda:int(time.monotonic()>deadline),1000)
        yield db
    finally:
        db.close()


def _rows(table, source, inspection, ledger, bindings, writer):
    if table=='metadata':
        metadata = dict(ledger.execute('SELECT key,value FROM metadata'))
        yield from sorted({'format':FORMAT,'schema_version':'1','writer_version':writer,
            'dataset_id':metadata['dataset_id'],'source_sha256':metadata['source_sha256'],
            'source_schema_fingerprint':metadata['source_schema_fingerprint'],
            'input_format':metadata['format'],'observer':metadata['observer'],
            'input_files_json':json.dumps(bindings,sort_keys=True,separators=(',',':')),
            'disposition_profile':'android-relational-candidate-v1',
            'semantics_verified':'false','candidate_targets_approved':'false'}.items())
    elif table=='source_message':
        missing = object()
        planned = disposition_rows(source,inspection)
        try:
            for state,plan in zip_longest(ledger.execute('SELECT * FROM message_state ORDER BY source_row_id'),planned,fillvalue=missing):
                if state is missing or plan is missing or state[0]!=plan[0] or plan[1]=='supported':
                    raise MigrationError('Source messages and conservative dispositions do not reconcile.')
                yield state[0],state[1],plan[1],json.dumps(plan[2],separators=(',',':')),state[2],state[3]
        finally:
            planned.close()
    else:
        upstream = 'quote_observation' if table=='reply_evidence' else 'quote_candidate'
        yield from ledger.execute(f'SELECT * FROM {upstream} ORDER BY {ORDER[table]}')


def _validate(source, inspection, ledger, normalized, bindings, writer):
    expected = sqlite3.connect(':memory:')
    try:
        expected.executescript(SCHEMA)
        digest = schema_digest(expected)
    finally:
        expected.close()
    with _read(normalized,source.deadline) as db:
        if (schema_digest(db)!=digest or db.execute('PRAGMA user_version').fetchone()[0]!=1 or
                db.execute('PRAGMA application_id').fetchone()[0]!=APPLICATION_ID):
            raise MigrationError('Unsupported normalized source relationship schema.')
        if db.execute('PRAGMA integrity_check').fetchmany(2)!=[('ok',)] or db.execute('PRAGMA foreign_key_check').fetchone():
            raise MigrationError('Normalized source integrity or references failed.')
        counts = {}
        missing = object()
        for table,order in ORDER.items():
            count = 0
            wanted = _rows(table,source,inspection,ledger,bindings,writer)
            try:
                for actual,row in zip_longest(db.execute(f'SELECT * FROM {table} ORDER BY {order}'),wanted,fillvalue=missing):
                    if time.monotonic()>source.deadline:
                        raise MigrationError('Source normalization exceeded its SQL time limit.')
                    if actual!=row:
                        raise MigrationError('Normalized records do not match the verified source evidence.')
                    count += 1
            finally:
                wanted.close()
            counts[table] = count
        return {'messages':counts['source_message'],'quote_observations':counts['reply_evidence'],
            'candidate_references':counts['reply_candidate'],
            'dispositions':{k:dict(db.execute('SELECT disposition,COUNT(*) FROM source_message GROUP BY disposition')).get(k,0)
                            for k in ('supported','unsupported','unresolved','sentinel_candidate')},
            'message_states':dict(db.execute('SELECT star_state,COUNT(*) FROM source_message GROUP BY star_state')),
            'reply_evidence_states':dict(db.execute('SELECT evidence_state,COUNT(*) FROM reply_evidence GROUP BY evidence_state'))}


def _report(stats, files, writer):
    return {'tool':'wamigrate','version':writer,'report_schema':1,'stage':'normalized_source_relationships',
        'format':FORMAT,'schema_version':1,'files':files,**stats,'integrity_check':'ok',
        'relationship_input_independently_verified':True,'source_snapshot_preserved':True,
        'source_relationship_adapter_complete':True,'semantic_normalization_complete':False,
        'candidate_targets_approved':False,'self_identity_verified':False,'normalization_rules_changed':False,
        'chat_content_included':False,'row_identities_included':False,'bundle_contains_sensitive_plaintext':True,
        'source_modified':False,'phone_data_modified':False,'ready_for_conversion':False,'ready_for_restore':False}


def create_normalized_relationships(path:Path, work:Path, *, timeout_seconds=60,
                                    max_input_bytes=4*1024**3,max_output_bytes=8*1024**3):
    _limits(timeout_seconds,max_input_bytes,max_output_bytes)
    if work.resolve().is_relative_to(path.resolve()):
        raise MigrationError('Normalization output must be outside the supplied relationship bundle.')
    limits = dict(timeout_seconds=timeout_seconds,max_input_bytes=max_input_bytes,max_output_bytes=max_output_bytes)
    bundle = new_run(work,'normalized-relationships')
    try:
        part = bundle/'.normalized.part'
        def build(source,inspection):
            with _read(frozen/INPUT/'relationships.sqlite',source.deadline) as ledger:
                with part.open('xb') as file:
                    os.fchmod(file.fileno(),0o600)
                db = sqlite3.connect(part)
                try:
                    db.execute('PRAGMA foreign_keys=ON')
                    db.execute('PRAGMA temp_store=MEMORY')
                    db.set_progress_handler(lambda:int(time.monotonic()>source.deadline),1000)
                    pages = (max_output_bytes-input_size-REPORT_LIMIT)//db.execute('PRAGMA page_size').fetchone()[0]
                    if pages<1:
                        raise MigrationError('Insufficient normalized output quota.')
                    db.execute(f'PRAGMA max_page_count={pages}')
                    db.executescript(SCHEMA)
                    db.execute('PRAGMA user_version=1')
                    db.execute(f'PRAGMA application_id={APPLICATION_ID}')
                    for table in ORDER:
                        rows = _rows(table,source,inspection,ledger,bindings,__version__)
                        columns = {'metadata':2,'source_message':6,'reply_evidence':7,'reply_candidate':4}[table]
                        try:
                            db.executemany(f'INSERT INTO {table} VALUES ({",".join("?" for _ in range(columns))})',rows)
                        finally:
                            rows.close()
                    db.commit()
                finally:
                    db.close()
                part.chmod(0o400)
                return _validate(source,inspection,ledger,part,bindings,__version__)
        # Never run SQL against supplied paths or newly materialized files on a
        # tracked Documents volume. Verify/consume an owned scratch snapshot;
        # retain its exact input bytes in this fresh run before conversion.
        with tempfile.TemporaryDirectory(prefix='wamigrate-normalized-create-') as directory:
            frozen = Path(directory)
            _,before = _copy_input(path,frozen/INPUT,limits)
            bindings = _hashes(frozen/INPUT,INPUT_FILES)
            input_size = sum(f['bytes'] for f in bindings.values())
            (bundle/INPUT).mkdir(mode=0o700)
            for name in sorted(INPUT_FILES):
                copy_private(frozen/INPUT/name,bundle/INPUT/name,max_output_bytes)
            inspected = inspect_database(frozen/INPUT/'source.sqlite',timeout_seconds=timeout_seconds,
                                         max_input_bytes=max_input_bytes,_analyze=build)
        if (inspected['input_sha256']!=bindings['source.sqlite']['sha256'] or
                _hashes(bundle/INPUT,INPUT_FILES)!=bindings or _inventory(path,INPUT_FILES)!=before or
                _hashes(path,INPUT_FILES)!=bindings):
            raise MigrationError('Normalization input changed during creation.')
        publish_without_overwrite(part,bundle/'normalized.sqlite')
        files = {INPUT:bindings,**_hashes(bundle,{'normalized.sqlite'})}
        if input_size+files['normalized.sqlite']['bytes']+REPORT_LIMIT>max_output_bytes:
            raise MigrationError('Normalized source output quota exceeded.')
        report = _report(inspected['analysis'],files,__version__)
        temporary = bundle/'.report.part.json'
        write_report(temporary,report)
        publish_without_overwrite(temporary,bundle/'migration-report.json')
        return bundle,report
    except BaseException as error:
        try:
            with (bundle/'failure.private.json').open('x') as file:
                os.fchmod(file.fileno(),0o600)
                json.dump({'stage':'normalized_source_relationships','complete':False,'partial_files_retained':True},file)
        except OSError:
            pass
        if isinstance(error,(MigrationError,KeyboardInterrupt)):
            raise
        raise MigrationError('Source normalization failed; private partial run retained.') from None


def verify_normalized_relationships(bundle:Path, *, timeout_seconds=60,
                                    max_input_bytes=4*1024**3,max_output_bytes=8*1024**3):
    _limits(timeout_seconds,max_input_bytes,max_output_bytes)
    limits = dict(timeout_seconds=timeout_seconds,max_input_bytes=max_input_bytes,max_output_bytes=max_output_bytes)
    try:
        outer = _inventory(bundle,FILES)
        inner = _inventory(bundle/INPUT,INPUT_FILES)
        if sum(s[2] for s in outer[1].values())+sum(s[2] for s in inner[1].values())>max_output_bytes:
            raise MigrationError('Normalized source verification output limit exceeded.')
        with open_regular(bundle/'migration-report.json') as file:
            data = file.read(REPORT_LIMIT+1)
        if len(data)>REPORT_LIMIT:
            raise MigrationError('Normalized source report exceeds its size limit.')
        manifest = json.loads(data)
        writer = manifest.get('version')
        if not isinstance(writer,str) or len(writer)>32 or not re.fullmatch(r'[0-9]+\.[0-9]+\.[0-9]+',writer):
            raise MigrationError('Unsupported normalized source writer version.')
        with tempfile.TemporaryDirectory(prefix='wamigrate-normalized-verify-') as directory:
            scratch = Path(directory)
            _copy_input(bundle/INPUT,scratch/INPUT,limits)
            bindings = _hashes(scratch/INPUT,INPUT_FILES)
            digest,size = copy_private(bundle/'normalized.sqlite',scratch/'normalized.sqlite',max_output_bytes)
            files = {INPUT:bindings,'normalized.sqlite':{'sha256':digest,'bytes':size}}
            if manifest.get('files')!=files:
                raise MigrationError('Normalized source files no longer match their saved hashes.')
            def replay(source,inspection):
                with _read(scratch/INPUT/'relationships.sqlite',source.deadline) as ledger:
                    return _validate(source,inspection,ledger,scratch/'normalized.sqlite',bindings,writer)
            inspected = inspect_database(scratch/INPUT/'source.sqlite',timeout_seconds=timeout_seconds,
                                         max_input_bytes=max_input_bytes,_analyze=replay)
        expected = _report(inspected['analysis'],files,writer)
        if (inspected['input_sha256']!=bindings['source.sqlite']['sha256'] or manifest!=expected or
                _inventory(bundle,FILES)!=outer or _inventory(bundle/INPUT,INPUT_FILES)!=inner or
                {INPUT:_hashes(bundle/INPUT,INPUT_FILES),**_hashes(bundle,{'normalized.sqlite'})}!=files):
            raise MigrationError('Normalized source verification or change guard failed.')
        return expected
    except (OSError,ValueError,TypeError,AttributeError,sqlite3.Error):
        raise MigrationError('Source normalization verification failed; no raw contents were logged.') from None
