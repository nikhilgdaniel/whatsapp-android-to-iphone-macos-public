"""Read-only exact-source composition of independently verified source formats."""
from __future__ import annotations

import json
import math
import os
from pathlib import Path
import sqlite3
import stat
import tempfile
import time

from .. import __version__
from ..doctor import write_report
from ..local import MigrationError, new_run, open_regular, publish_without_overwrite, signature, sha256_file
from .archive import REPORT_LIMIT, copy_private, verify_archive
from .normalized_relationships import verify_normalized_relationships

ARCHIVE_FILES = ('archive.sqlite','migration-report.json','source.sqlite')
ADAPTER_FILES = ('migration-report.json','normalized.sqlite',
    'relationship-input/migration-report.json','relationship-input/relationships.sqlite',
    'relationship-input/source.sqlite')
MAX_BUNDLES = 16*1024**3
PROFILE = 'exact-source-structural-preview-v1'


def _inventory(root, files):
    directories = {'':{Path(name).parts[0] for name in files}}
    for name in files:
        parent = str(Path(name).parent)
        if parent!='.':
            directories.setdefault(parent,set()).add(Path(name).name)
    stamps = {}
    for name,children in directories.items():
        path = root/name
        info = path.lstat()
        if not stat.S_ISDIR(info.st_mode) or info.st_uid!=os.getuid() or info.st_mode&0o077:
            raise MigrationError('Preview inputs must be private owned directories without links.')
        if {p.name for p in path.iterdir()}!=children:
            raise MigrationError('Preview input is incomplete or contains unexpected files.')
        stamps['directory:'+name] = (info.st_dev,info.st_ino,info.st_mode,info.st_mtime_ns,info.st_ctime_ns)
    sizes = {}
    for name in files:
        with open_regular(root/name) as file:
            info = os.fstat(file.fileno())
            if info.st_uid!=os.getuid() or info.st_mode&0o077 or info.st_nlink!=1:
                raise MigrationError('Preview inputs must be private owned regular files without links.')
            stamps[name] = signature(file)
            sizes[name] = info.st_size
            if name.endswith('migration-report.json') and info.st_size>REPORT_LIMIT:
                raise MigrationError('Preview input report exceeds its size limit.')
    return stamps,sizes


def _hashes(root, files):
    return {name:{'sha256':sha256_file(root/name),'bytes':(root/name).stat().st_size} for name in files}


def _freeze(original, target, files, remaining, max_input_bytes):
    target.mkdir(mode=0o700)
    for name in files:
        (target/name).parent.mkdir(mode=0o700,parents=True,exist_ok=True)
        cap = min(remaining,REPORT_LIMIT if name.endswith('migration-report.json') else
                  max_input_bytes if name.endswith('source.sqlite') else remaining)
        _,size = copy_private(original/name,target/name,cap)
        remaining -= size
    return _hashes(target,files),remaining


def _preview(archive, adapter, archive_report, adapter_report, timeout_seconds):
    """Only engine-owned SQL and fixed aggregates; never fetch private payloads."""
    db = sqlite3.connect(':memory:',uri=True)
    deadline = time.monotonic()+timeout_seconds
    try:
        db.execute('PRAGMA trusted_schema=OFF')
        db.setlimit(sqlite3.SQLITE_LIMIT_LENGTH,20*1024**2)
        db.setlimit(sqlite3.SQLITE_LIMIT_SQL_LENGTH,1024**2)
        db.set_progress_handler(lambda:int(time.monotonic()>deadline),1000)
        db.execute('ATTACH DATABASE ? AS a',(archive.resolve().as_uri()+'?mode=ro&immutable=1',))
        db.execute('ATTACH DATABASE ? AS n',(adapter.resolve().as_uri()+'?mode=ro&immutable=1',))
        db.execute('PRAGMA query_only=ON')
        a = dict(db.execute('SELECT key,value FROM a.metadata'))
        n = dict(db.execute('SELECT key,value FROM n.metadata'))
        keys = ('source_sha256','source_schema_fingerprint','dataset_id')
        if any(a[key]!=n[key] for key in keys):
            raise MigrationError('Preview requires the same exact source, schema and dataset in both inputs.')
        if a['source_sha256']!=archive_report['files']['source.sqlite']['sha256'] or (
                n['source_sha256']!=adapter_report['files']['relationship-input']['source.sqlite']['sha256']):
            raise MigrationError('Preview source provenance does not match independently verified inputs.')

        def count(sql):
            if time.monotonic()>deadline:
                raise MigrationError('Source preview exceeded its SQL deadline.')
            return db.execute(sql).fetchone()[0]

        totals = {table:count(f'SELECT COUNT(*) FROM a.{table}')
                  for table in ('message','chat','identity','alias','media','membership')}
        # The archive report also accounts for metadata/source_table rows.
        if any(archive_report['counts'].get(k)!=v for k,v in totals.items()):
            raise MigrationError('Preview archive counts do not reconcile.')
        messages = count('SELECT COUNT(*) FROM n.source_message')
        unmatched = count('''SELECT COUNT(*) FROM a.message m LEFT JOIN n.source_message s
            ON s.message_id=m.id AND s.source_row_id=m.source_row_id
            WHERE s.message_id IS NULL OR s.disposition IS NOT m.disposition OR s.reasons_json IS NOT m.reasons_json''')
        if messages!=totals['message'] or messages!=adapter_report['messages'] or unmatched:
            raise MigrationError('Preview messages, identities or dispositions do not join one-to-one.')

        cells = [dict(zip(('disposition','star_state','chat_shape','reply_state','messages'),row)) for row in db.execute('''
            SELECT s.disposition,s.star_state,
              CASE WHEN c.id IS NULL THEN 'unresolved_chat' WHEN c.group_candidate=1 THEN 'group_shape' ELSE 'non_group_shape' END,
              CASE WHEN q.cnt IS NULL THEN 'none' WHEN q.lo!=q.hi THEN 'mixed' ELSE q.lo END,
              COUNT(*)
            FROM n.source_message s JOIN a.message m ON m.id=s.message_id AND m.source_row_id=s.source_row_id
            LEFT JOIN a.chat c ON c.id=m.chat_id
            LEFT JOIN (SELECT reply_message_id,COUNT(*) cnt,MIN(evidence_state) lo,MAX(evidence_state) hi
                       FROM n.reply_evidence GROUP BY reply_message_id) q ON q.reply_message_id=m.id
            GROUP BY 1,2,3,4 ORDER BY 1,2,3,4''')]
        quote_count = count('SELECT COUNT(*) FROM n.reply_evidence')
        candidate_count = count('SELECT COUNT(*) FROM n.reply_candidate')
        cardinalities = {str(row[0]):row[1] for row in db.execute('''SELECT COALESCE(c.cnt,0),COUNT(*)
            FROM n.reply_evidence q LEFT JOIN (SELECT quote_ordinal,COUNT(*) cnt FROM n.reply_candidate GROUP BY quote_ordinal) c
            ON c.quote_ordinal=q.ordinal GROUP BY 1 ORDER BY 1''')}
        candidate_context = dict(db.execute('''SELECT CASE
              WHEN r.id IS NULL THEN 'missing_child'
              WHEN r.id=t.id THEN 'self_reference'
              WHEN r.chat_id IS NULL OR t.chat_id IS NULL THEN 'unresolved_chat'
              WHEN r.chat_id=t.chat_id THEN 'same_chat' ELSE 'different_chat' END,COUNT(*)
            FROM n.reply_candidate c JOIN n.reply_evidence q ON q.ordinal=c.quote_ordinal
            JOIN a.message t ON t.id=c.message_id AND t.source_row_id=c.source_row_id
            LEFT JOIN a.message r ON r.id=q.reply_message_id GROUP BY 1'''))
        link_counts = {
            'messages_with_chat_reference':count('SELECT COUNT(*) FROM a.message WHERE chat_id IS NOT NULL'),
            'messages_without_chat_reference':count('SELECT COUNT(*) FROM a.message WHERE chat_id IS NULL'),
            'messages_with_sender_identity_reference':count('SELECT COUNT(*) FROM a.message WHERE sender_identity_id IS NOT NULL'),
            'messages_without_sender_identity_reference':count('SELECT COUNT(*) FROM a.message WHERE sender_identity_id IS NULL'),
            'chats_without_identity_reference':count('SELECT COUNT(*) FROM a.chat WHERE identity_id IS NULL'),
            'group_shaped_chats':count('SELECT COUNT(*) FROM a.chat WHERE group_candidate=1'),
            'aliases_with_both_references':count('SELECT COUNT(*) FROM a.alias WHERE lid_identity_id IS NOT NULL AND phone_identity_id IS NOT NULL'),
            'aliases_with_missing_reference':count('SELECT COUNT(*) FROM a.alias WHERE lid_identity_id IS NULL OR phone_identity_id IS NULL'),
            'media_rows_with_message_reference':count('SELECT COUNT(*) FROM a.media WHERE message_id IS NOT NULL'),
            'media_rows_without_message_reference':count('SELECT COUNT(*) FROM a.media WHERE message_id IS NULL'),
            'media_rows_without_chat_reference':count('SELECT COUNT(*) FROM a.media WHERE chat_id IS NULL'),
            'distinct_messages_with_media_metadata':count('SELECT COUNT(DISTINCT message_id) FROM a.media'),
            'membership_rows_with_missing_reference':count('SELECT COUNT(*) FROM a.membership WHERE group_identity_id IS NULL OR user_identity_id IS NULL'),
            'quotes_without_child_reference':count('SELECT COUNT(*) FROM n.reply_evidence WHERE reply_message_id IS NULL'),
            'distinct_messages_with_quote_evidence':count('SELECT COUNT(DISTINCT reply_message_id) FROM n.reply_evidence'),
        }
        if (sum(c['messages'] for c in cells)!=messages or quote_count!=adapter_report['quote_observations'] or
                candidate_count!=adapter_report['candidate_references'] or sum(cardinalities.values())!=quote_count or
                sum(candidate_context.values())!=candidate_count or
                any(k not in ('0','1','2') for k in cardinalities)):
            raise MigrationError('Preview relationship partitions failed reconciliation.')
        return {'source_binding':{key:a[key] for key in keys},'counts':totals,
            'message_contexts':cells,'link_counts':link_counts,
            'quote_observations':quote_count,'candidate_references':candidate_count,
            'quotes_by_candidate_witness_count':{k:cardinalities.get(k,0) for k in ('0','1','2')},
            'candidate_contexts':candidate_context,
            'dispositions':adapter_report['dispositions'],
            'message_states':adapter_report['message_states'],
            'reply_evidence_states':adapter_report['reply_evidence_states']}
    finally:
        db.close()


def create_source_preview(archive:Path, adapter:Path, work:Path, *, timeout_seconds=60,
                          max_input_bytes=4*1024**3,max_bundles_bytes=8*1024**3):
    if (not isinstance(timeout_seconds,(float,int)) or isinstance(timeout_seconds,bool) or
            not math.isfinite(timeout_seconds) or timeout_seconds<=0 or
            type(max_input_bytes) is not int or max_input_bytes<=0 or
            type(max_bundles_bytes) is not int or not REPORT_LIMIT<max_bundles_bytes<=MAX_BUNDLES):
        raise MigrationError('Preview limits must be finite, positive and within the combined-input ceiling.')
    if any(work.resolve().is_relative_to(p.resolve()) for p in (archive,adapter)):
        raise MigrationError('Preview output must be outside both supplied bundles.')
    run = new_run(work,'source-preview')
    try:
        original = ((archive,ARCHIVE_FILES),(adapter,ADAPTER_FILES))
        before = [_inventory(root,files) for root,files in original]
        if sum(sum(sizes.values()) for _,sizes in before)>max_bundles_bytes:
            raise MigrationError('Combined preview inputs exceed the size limit.')
        if before[0][1]['source.sqlite']>max_input_bytes or before[1][1]['relationship-input/source.sqlite']>max_input_bytes:
            raise MigrationError('Preview source exceeds its size limit.')
        with tempfile.TemporaryDirectory(prefix='wamigrate-source-preview-') as directory:
            scratch = Path(directory)
            a_bindings,remaining = _freeze(archive,scratch/'archive',ARCHIVE_FILES,max_bundles_bytes,max_input_bytes)
            n_bindings,_ = _freeze(adapter,scratch/'adapter',ADAPTER_FILES,remaining,max_input_bytes)
            ar = verify_archive(scratch/'archive',timeout_seconds=timeout_seconds,
                                max_input_bytes=max_input_bytes,max_archive_bytes=max_bundles_bytes)
            nr = verify_normalized_relationships(scratch/'adapter',timeout_seconds=timeout_seconds,
                                max_input_bytes=max_input_bytes,max_output_bytes=max_bundles_bytes)
            result = _preview(scratch/'archive/archive.sqlite',scratch/'adapter/normalized.sqlite',ar,nr,timeout_seconds)
        for (root,files),stamp,bindings in zip(original,before,(a_bindings,n_bindings)):
            if _inventory(root,files)!=stamp or _hashes(root,files)!=bindings:
                raise MigrationError('Preview inputs changed during verification or composition.')
        report = {'tool':'wamigrate','version':__version__,'report_schema':1,'stage':'source_preview',
            'preview_profile':PROFILE,'input_bindings':{'archive':a_bindings,'adapter':n_bindings},
            **result,'inputs_independently_verified':True,'exact_source_dataset_match':True,
            'message_join_one_to_one':True,'counts_reconciled':True,
            'semantic_normalization_complete':False,'self_identity_verified':False,
            'candidate_targets_approved':False,'normalization_rules_changed':False,
            'attachment_availability_verified':False,'group_semantics_verified':False,
            'chat_content_included':False,'row_identities_included':False,'private_source_bindings_included':True,
            'source_modified':False,'phone_data_modified':False,'ready_for_conversion':False,'ready_for_restore':False}
        if len(json.dumps(report).encode())>REPORT_LIMIT:
            raise MigrationError('Source preview report exceeds its size limit.')
        temporary = run/'.report.part.json'
        write_report(temporary,report)
        publish_without_overwrite(temporary,run/'migration-report.json')
        return run,report
    except BaseException as error:
        try:
            with (run/'failure.private.json').open('x') as file:
                os.fchmod(file.fileno(),0o600)
                json.dump({'stage':'source_preview','complete':False,'partial_files_retained':True},file)
        except OSError:
            pass
        if isinstance(error,(MigrationError,KeyboardInterrupt)):
            raise
        raise MigrationError('Source preview failed; private run retained without publishing completion.') from None
