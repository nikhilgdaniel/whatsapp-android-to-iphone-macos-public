"""Private source-bound relationship evidence; never a target or migration schema."""
from __future__ import annotations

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
from .archive import Projection, copy_private, payload, schema_digest, REPORT_LIMIT
from .inspect import inspect_database
from .quote_star import OBSERVER, MAX_MESSAGES, MAX_QUOTES, STAR_CASE, observe_quote_star

FORMAT = "wamigrate-source-relationships-v1"
APPLICATION_ID = 0x57414D52
MAX_OUTPUT = 16 * 1024**3
STAR_STATES = ("raw_zero", "raw_one", "null", "unexpected", "unavailable")
SCHEMA = """
CREATE TABLE metadata (key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE message_state (
    source_row_id INTEGER PRIMARY KEY, message_id TEXT NOT NULL UNIQUE,
    star_state TEXT NOT NULL CHECK(star_state IN ('raw_zero','raw_one','null','unexpected','unavailable')),
    star_payload TEXT NOT NULL, UNIQUE(source_row_id,message_id));
CREATE TABLE quote_observation (
    ordinal INTEGER PRIMARY KEY, reply_message_id TEXT REFERENCES message_state(message_id),
    outcome TEXT NOT NULL CHECK(outcome IN ('invalid_reference_shape','conflicting_quote_rows','missing_reply',
      'unresolved_chat_identity','outside_same_chat_scope','missing_target','ambiguous_target','self_reference',
      'field_mismatch','outside_observed_shape','consistent_observed_shape')),
    evidence_state TEXT NOT NULL CHECK(evidence_state IN ('structural_only','unresolved')),
    namespace TEXT CHECK(namespace IN ('lid','s.whatsapp.net','g.us','other')),
    references_payload TEXT NOT NULL, field_mismatches_json TEXT NOT NULL);
CREATE TABLE quote_candidate (
    quote_ordinal INTEGER NOT NULL REFERENCES quote_observation(ordinal),
    position INTEGER NOT NULL CHECK(position IN (1,2)),
    source_row_id INTEGER NOT NULL, message_id TEXT NOT NULL,
    PRIMARY KEY(quote_ordinal,position),
    FOREIGN KEY(source_row_id,message_id) REFERENCES message_state(source_row_id,message_id));
"""
FILES = {"source.sqlite", "relationships.sqlite", "migration-report.json"}


def _limits(timeout_seconds, max_input_bytes, max_output_bytes):
    if (not isinstance(timeout_seconds, (int, float)) or isinstance(timeout_seconds, bool) or
            not math.isfinite(timeout_seconds) or timeout_seconds <= 0 or
            type(max_input_bytes) is not int or max_input_bytes <= 0 or
            type(max_output_bytes) is not int or not REPORT_LIMIT < max_output_bytes <= MAX_OUTPUT):
        raise MigrationError("Relationship limits must be finite, positive and within the output ceiling.")


def _metadata(projection, source_hash, writer):
    return {"format": FORMAT, "schema_version": "1", "observer": OBSERVER,
            "source_sha256": source_hash, "source_schema_fingerprint": projection.metadata['source_schema_fingerprint'],
            "dataset_id": str(projection.dataset), "writer_version": writer,
            "ordinal_contract": "ordered_required_reference_projection; identical ties interchangeable",
            "semantics_verified": "false"}


def _star_rows(source, projection):
    available = any(c['name']=='starred' and c['hidden']==0
                    for c in projection.tables['message']['columns'])
    sql = f"SELECT _id,starred,{STAR_CASE} FROM message ORDER BY _id" if available else (
        "SELECT _id,NULL,'unavailable_rows' FROM message ORDER BY _id")
    previous = source.text_factory
    source.text_factory = lambda value: value.decode('utf-8', 'surrogateescape')
    try:
        for ident, raw, state in source.execute(sql):
            if time.monotonic() > source.deadline:
                raise MigrationError("Relationship projection exceeded its SQL time limit.")
            yield ident, projection.identifier('message', ident), state.removesuffix('_rows'), payload({'starred': raw} if available else {})
    finally:
        source.text_factory = previous


def _event_rows(event, projection):
    refs = event['references']
    row = (event['ordinal'], projection.reference('message', refs['message_row_id']), event['outcome'],
           'structural_only' if event['outcome']=='consistent_observed_shape' else 'unresolved',
           event['namespace'], payload(refs), json.dumps(event['field_mismatches'], separators=(',', ':')))
    candidates = [(event['ordinal'], pos, ident, projection.identifier('message', ident))
                  for pos, ident in enumerate(event['candidate_ids'], 1)]
    return row, candidates


def _observe(source, inspection, record):
    result = observe_quote_star(source, inspection, _record=record)
    quote_object = any(t['name'].casefold()=='message_quoted' for t in inspection['schema']['objects'])
    if quote_object and not result['quotes']['available']:
        raise MigrationError("The quote layout is unavailable; no relationship ledger was completed.")
    return result


def _row_limits(inspection):
    for table in inspection['schema']['tables']:
        cap = MAX_MESSAGES if table['name']=='message' else MAX_QUOTES if table['name'].casefold()=='message_quoted' else None
        if cap is not None and table['rows']>cap:
            raise MigrationError('Relationship row limit exceeded before projection.')


def _compare(actual, expected):
    missing = object()
    count = 0
    try:
        for stored, wanted in zip_longest(actual, expected, fillvalue=missing):
            if stored != wanted:
                raise MigrationError("Relationship records do not match the preserved source.")
            count += 1
    finally:
        close = getattr(expected, 'close', None)
        if close:
            close()
    return count


def _validate(source, inspection, ledger, source_hash, writer):
    _row_limits(inspection)
    projection = Projection(source, inspection, source_hash, writer)
    expected_metadata = _metadata(projection, source_hash, writer)
    db = sqlite3.connect(ledger.resolve().as_uri()+'?mode=ro&immutable=1', uri=True)
    try:
        db.execute('PRAGMA trusted_schema=OFF')
        db.execute('PRAGMA query_only=ON')
        db.setlimit(sqlite3.SQLITE_LIMIT_LENGTH, 20*1024**2)
        db.setlimit(sqlite3.SQLITE_LIMIT_SQL_LENGTH, 1024**2)
        db.set_progress_handler(lambda: int(time.monotonic()>source.deadline), 1000)
        expected = sqlite3.connect(':memory:')
        try:
            expected.executescript(SCHEMA)
            digest = schema_digest(expected)
        finally:
            expected.close()
        if (schema_digest(db)!=digest or db.execute('PRAGMA user_version').fetchone()[0]!=1 or
                db.execute('PRAGMA application_id').fetchone()[0]!=APPLICATION_ID):
            raise MigrationError("Unsupported relationship ledger schema.")
        if db.execute('PRAGMA integrity_check').fetchmany(2)!=[('ok',)] or db.execute('PRAGMA foreign_key_check').fetchone():
            raise MigrationError("Relationship ledger integrity or references failed.")
        _compare(db.execute('SELECT * FROM metadata ORDER BY key'), sorted(expected_metadata.items()))
        messages = _compare(db.execute('SELECT * FROM message_state ORDER BY source_row_id'), _star_rows(source, projection))
        quote_cursor = db.execute('SELECT * FROM quote_observation ORDER BY ordinal')
        candidate_cursor = db.execute('SELECT * FROM quote_candidate ORDER BY quote_ordinal,position')
        quote_count = candidate_count = 0
        def record(event):
            nonlocal quote_count, candidate_count
            row, candidates = _event_rows(event, projection)
            if quote_cursor.fetchone()!=row:
                raise MigrationError("Relationship quote records do not match the preserved source.")
            quote_count += 1
            for candidate in candidates:
                if candidate_cursor.fetchone()!=candidate:
                    raise MigrationError("Relationship candidate records do not match the preserved source.")
                candidate_count += 1
        observed = _observe(source, inspection, record)
        if quote_cursor.fetchone() is not None or candidate_cursor.fetchone() is not None:
            raise MigrationError("Unexpected extra relationship records.")
        return {"messages": messages, "quote_observations": quote_count, "candidate_references": candidate_count,
                "message_states": {s:n for s,n in db.execute('SELECT star_state,COUNT(*) FROM message_state GROUP BY star_state')},
                "observer_result": observed}
    finally:
        db.close()


def _files(bundle):
    return {n:{'sha256':sha256_file(bundle/n), 'bytes':(bundle/n).stat().st_size}
            for n in ('source.sqlite','relationships.sqlite')}


def _report(stats, files, schema_hash, writer):
    return {'tool':'wamigrate','version':writer,'report_schema':1,'stage':'source_relationships',
            'format':FORMAT,'ledger_schema_version':1,'schema_fingerprint_sha256':schema_hash,
            'files':files,**stats,'integrity_check':'ok','source_snapshot_preserved':True,
            'chat_content_included':False,'row_identities_included':False,'bundle_contains_sensitive_plaintext':True,
            'semantic_normalization_complete':False,'self_identity_verified':False,'normalization_rules_changed':False,
            'source_modified':False,'phone_data_modified':False,'ready_for_conversion':False,'ready_for_restore':False}


def create_relationships(path: Path, work: Path, *, timeout_seconds=60, max_input_bytes=4*1024**3,
                         max_output_bytes=8*1024**3):
    _limits(timeout_seconds, max_input_bytes, max_output_bytes)
    bundle = new_run(work, 'relationships')
    try:
        def build(source, inspection):
            _row_limits(inspection)
            snapshot = Path(source.execute('PRAGMA database_list').fetchone()[2])
            source_hash, source_bytes = copy_private(snapshot, bundle/'source.sqlite', min(max_input_bytes, max_output_bytes-REPORT_LIMIT))
            projection = Projection(source, inspection, source_hash, __version__)
            part = bundle/'.relationships.part'
            with part.open('xb') as file:
                os.fchmod(file.fileno(), 0o600)
            db = sqlite3.connect(part)
            try:
                db.execute('PRAGMA foreign_keys=ON')
                db.execute('PRAGMA temp_store=MEMORY')
                db.set_progress_handler(lambda:int(time.monotonic()>source.deadline),1000)
                pages = (max_output_bytes-source_bytes-REPORT_LIMIT)//db.execute('PRAGMA page_size').fetchone()[0]
                if pages<1:
                    raise MigrationError('Insufficient relationship output quota.')
                db.execute(f'PRAGMA max_page_count={pages}')
                db.executescript(SCHEMA)
                db.execute('PRAGMA user_version=1')
                db.execute(f'PRAGMA application_id={APPLICATION_ID}')
                db.executemany('INSERT INTO metadata VALUES (?,?)',sorted(_metadata(projection,source_hash,__version__).items()))
                stars = _star_rows(source,projection)
                try:
                    db.executemany('INSERT INTO message_state VALUES (?,?,?,?)', stars)
                finally:
                    stars.close()
                def record(event):
                    row,candidates = _event_rows(event,projection)
                    db.execute('INSERT INTO quote_observation VALUES (?,?,?,?,?,?,?)',row)
                    db.executemany('INSERT INTO quote_candidate VALUES (?,?,?,?)',candidates)
                _observe(source,inspection,record)
                db.commit()
            finally:
                db.close()
            part.chmod(0o400)
            stats = _validate(source,inspection,part,source_hash,__version__)
            publish_without_overwrite(part,bundle/'relationships.sqlite')
            return stats
        inspected = inspect_database(path,timeout_seconds=timeout_seconds,max_input_bytes=max_input_bytes,_analyze=build)
        files = _files(bundle)
        if files['source.sqlite']['sha256']!=inspected['input_sha256'] or sum(f['bytes'] for f in files.values())+REPORT_LIMIT>max_output_bytes:
            raise MigrationError('Relationship source binding or output quota failed.')
        report = _report(inspected['analysis'],files,inspected['schema']['fingerprint_sha256'],__version__)
        temporary = bundle/'.report.part.json'
        write_report(temporary,report)
        publish_without_overwrite(temporary,bundle/'migration-report.json')
        return bundle,report
    except BaseException as error:
        # Retain every new partial and source copy; never remove an existing run.
        try:
            marker = bundle/'failure.private.json'
            with marker.open('x') as file:
                os.fchmod(file.fileno(),0o600)
                json.dump({'stage':'source_relationships','complete':False,'partial_files_retained':True},file)
        except OSError:
            pass
        if isinstance(error,(MigrationError,KeyboardInterrupt)):
            raise
        raise MigrationError('Relationship creation failed; private partial run retained.') from None


def verify_relationships(bundle: Path, *, timeout_seconds=60, max_input_bytes=4*1024**3,
                         max_output_bytes=8*1024**3):
    _limits(timeout_seconds,max_input_bytes,max_output_bytes)
    try:
        if bundle.is_symlink() or bundle.stat().st_uid!=os.getuid() or bundle.stat().st_mode&0o077:
            raise MigrationError('Use an owned private relationship directory.')
        if {p.name for p in bundle.iterdir()}!=FILES:
            raise MigrationError('Relationship directory is incomplete or contains unexpected files.')
        signatures={}
        for name in FILES:
            with open_regular(bundle/name) as file:
                info=os.fstat(file.fileno())
                if info.st_uid!=os.getuid() or info.st_mode&0o077 or info.st_nlink!=1:
                    raise MigrationError('Relationship files must be private owned regular files without hard links.')
                signatures[name]=signature(file)
        if sum(s[2] for s in signatures.values())>max_output_bytes:
            raise MigrationError('Relationship verification output limit exceeded.')
        with open_regular(bundle/'migration-report.json') as file:
            data=file.read(REPORT_LIMIT+1)
        if len(data)>REPORT_LIMIT:
            raise MigrationError('Relationship report exceeds its size limit.')
        manifest=json.loads(data)
        writer=manifest.get('version')
        if not isinstance(writer,str) or len(writer)>32 or not re.fullmatch(r'[0-9]+\.[0-9]+\.[0-9]+',writer):
            raise MigrationError('Unsupported relationship report version.')
        files=_files(bundle)
        if files!=manifest.get('files'):
            raise MigrationError('Relationship files no longer match the saved hashes.')
        with tempfile.TemporaryDirectory(prefix='wamigrate-relationships-verify-') as directory:
            ledger=Path(directory)/'ledger.sqlite'
            digest,_=copy_private(bundle/'relationships.sqlite',ledger,max_output_bytes)
            if digest!=files['relationships.sqlite']['sha256']:
                raise MigrationError('Relationship ledger changed during verification.')
            inspected=inspect_database(bundle/'source.sqlite',timeout_seconds=timeout_seconds,max_input_bytes=max_input_bytes,
                _analyze=lambda source,inspection:_validate(source,inspection,ledger,files['source.sqlite']['sha256'],writer))
        if inspected['input_sha256']!=files['source.sqlite']['sha256']:
            raise MigrationError('Relationship verification source hash is inconsistent.')
        expected=_report(inspected['analysis'],files,inspected['schema']['fingerprint_sha256'],writer)
        if manifest!=expected:
            raise MigrationError('Relationship report does not match independently replayed records.')
        for name,before in signatures.items():
            with open_regular(bundle/name) as file:
                if signature(file)!=before:
                    raise MigrationError('Relationship directory changed during verification.')
        if _files(bundle)!=files:
            raise MigrationError('Relationship files changed during verification.')
        return expected
    except (OSError,ValueError,TypeError,AttributeError,sqlite3.Error):
        raise MigrationError('Relationship verification failed; no raw contents were logged.') from None
