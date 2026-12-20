"""Read-only Core Data observations from a local reference store. No conversion profile."""
from __future__ import annotations

from pathlib import Path
import os
import plistlib

from ..local import MigrationError
from .inspect import Inspector, inspect_database, quote
from .ios_context import group_context
from .ios_coredata import coredata_inventory
from .ios_fields import field_patterns, timestamp_patterns
from .ios_ordering import ordering_patterns
from .ios_profile import structural_profile
from .ios_topology import relationship_topology
from .ios_matrix import message_context_matrix
from .ios_identities import read_lid_reference

# Fixed research questions, applied only when these ordinary tables/columns exist.
# They are not a schema generator, relationship contract or verified message-type map.
TABLES = ('ZWAMESSAGE', 'ZWACHATSESSION', 'ZWAGROUPINFO', 'ZWAGROUPMEMBER',
          'ZWAMEDIAITEM', 'ZWAPROFILEPUSHNAME')
LINKS = (
    ('ZWAMESSAGE', 'ZCHATSESSION', 'ZWACHATSESSION'),
    ('ZWAMESSAGE', 'ZGROUPMEMBER', 'ZWAGROUPMEMBER'),
    ('ZWAMESSAGE', 'ZMEDIAITEM', 'ZWAMEDIAITEM'),
    ('ZWACHATSESSION', 'ZLASTMESSAGE', 'ZWAMESSAGE'),
    ('ZWACHATSESSION', 'ZGROUPINFO', 'ZWAGROUPINFO'),
    ('ZWAGROUPMEMBER', 'ZCHATSESSION', 'ZWACHATSESSION'),
    ('ZWAMEDIAITEM', 'ZMESSAGE', 'ZWAMESSAGE'),
)
NAMESPACES = ('lid', 's.whatsapp.net', 'g.us', 'broadcast', 'newsletter', 'hosted', 'hosted.lid')
ROLES = ('companion', 'primary', 'unknown')


def _model_metadata(db, available):
    if 'Z_PLIST' not in available.get('Z_METADATA', set()):
        return {'state': 'unavailable'}
    rows = db.execute('SELECT Z_PLIST FROM Z_METADATA LIMIT 2').fetchall()
    if len(rows) != 1 or not isinstance(rows[0][0], bytes):
        return {'state': 'unsupported_row_shape'}
    if len(rows[0][0]) > 1024**2:
        return {'state': 'metadata_exceeds_research_limit'}
    try:
        model = plistlib.loads(rows[0][0])
    except Exception:
        return {'state': 'unreadable_plist'}
    if not isinstance(model, dict):
        return {'state': 'unsupported_plist_shape'}
    hashes = model.get('NSStoreModelVersionHashes')
    if not isinstance(hashes, dict) or len(hashes) > 4096:
        return {'state': 'model_hashes_unavailable'}
    return {'state': 'hash_dictionary_observed', 'entity_hash_entries': len(hashes),
            'nonbyte_hash_entries': sum(not isinstance(value, bytes) for value in hashes.values()),
            'matching_momd_verified': False}


def _namespace_counts(inspector, table, column):
    if not inspector.has(table, column):
        return None
    value = quote(column)
    # CASE results are fixed labels; no number, raw JID, name or message body is returned.
    domain = f'substr({value},instr({value},\'@\')+1)'
    cases = ' '.join(f'WHEN {domain}=? THEN ?' for _ in NAMESPACES)
    return dict(inspector.db.execute(
        f"SELECT CASE WHEN {value} IS NULL THEN 'null' "
        f"WHEN typeof({value})!='text' THEN 'nontext' "
        f"WHEN instr({value},'@')<=1 THEN 'unclassified' "
        f"{cases} ELSE 'unclassified' END, COUNT(*) FROM {quote(table)} GROUP BY 1",
        tuple(item for name in NAMESPACES for item in (name, name))))


def _bounded_codes(inspector, table, column):
    if not inspector.has(table, column):
        return None
    value = quote(column)
    valid = f"typeof({value})='integer' AND {value} BETWEEN 0 AND 255"
    rows = inspector.db.execute(f'SELECT {value},COUNT(*) FROM {quote(table)} WHERE {valid} GROUP BY {value} ORDER BY {value}').fetchall()
    nulls = inspector.scalar(f'SELECT COUNT(*) FROM {quote(table)} WHERE {value} IS NULL')
    return {'codes': [{'code': code, 'rows': count} for code, count in rows], 'null_rows': nulls,
            'outside_observed_numeric_range_or_noninteger': inspector.rows[table] - nulls - sum(n for _, n in rows),
            'meanings_verified': False}


def _pointer_scope(inspector, owner, pointer, target, reverse):
    if not inspector.has(owner, 'Z_PK', pointer) or not inspector.has(target, 'Z_PK', reverse):
        return None
    o, p, t, r = map(quote, (owner, pointer, target, reverse))
    positive = f"typeof(o.{p})='integer' AND o.{p}>0"
    found = f'EXISTS(SELECT 1 FROM {t} t WHERE t.Z_PK=o.{p})'
    same = f'EXISTS(SELECT 1 FROM {t} t WHERE t.Z_PK=o.{p} AND t.{r}=o.Z_PK)'
    return {'owner': owner, 'pointer': pointer, 'target': target, 'candidate_reverse': reverse,
            'positive_resolved_rows': inspector.scalar(f'SELECT COUNT(*) FROM {o} o WHERE {positive} AND {found}'),
            'positive_resolved_rows_without_matching_reverse': inspector.scalar(
                f'SELECT COUNT(*) FROM {o} o WHERE {positive} AND {found} AND NOT {same}'),
            'semantics_verified': False}


def inspect_ios_store(path: Path, *, device_role: str, lid_database: Path | None = None, timeout_seconds=60, max_input_bytes=1024**3):
    if device_role not in ROLES:
        raise MigrationError('Declare the reference device role as companion, primary or unknown.')

    if lid_database is not None and os.path.samefile(path, lid_database):
        raise MigrationError('Use distinct ChatStorage and LID reference files.')
    identity = read_lid_reference(lid_database, timeout_seconds=timeout_seconds, max_input_bytes=max_input_bytes) if lid_database is not None else None

    def analyze(db, report):
        inspector = Inspector(db)
        inspector.tables = {t['name']: {c['name'] for c in t['columns'] if c['hidden'] == 0}
                            for t in report['schema']['tables']}
        inspector.rows = {t['name']: t['rows'] for t in report['schema']['tables']}
        if not all(inspector.has(t, c) for t, c in (
                ('Z_PRIMARYKEY', 'Z_ENT'), ('Z_METADATA', 'Z_PLIST'),
                ('ZWAMESSAGE', 'Z_PK'), ('ZWACHATSESSION', 'Z_PK'))):
            raise MigrationError('The ordinary-table Core Data reference shape is unavailable; no iOS report was published.')
        tables = {}
        for table in TABLES:
            if table not in inspector.tables:
                tables[table] = {'present': False}
                continue
            row = {'present': True, 'rows': inspector.rows[table]}
            if inspector.has(table, 'Z_PK'):
                row['nonpositive_or_noninteger_primary_keys'] = inspector.scalar(
                    f"SELECT COUNT(*) FROM {quote(table)} WHERE Z_PK IS NULL OR typeof(Z_PK)!='integer' OR Z_PK<=0")
                row['duplicate_primary_key_groups'] = inspector.scalar(
                    f'SELECT COUNT(*) FROM (SELECT Z_PK FROM {quote(table)} GROUP BY Z_PK HAVING COUNT(*)>1)')
            if inspector.has(table, 'Z_ENT'):
                row['nonpositive_or_noninteger_entity_ids'] = inspector.scalar(
                    f"SELECT COUNT(*) FROM {quote(table)} WHERE Z_ENT IS NULL OR typeof(Z_ENT)!='integer' OR Z_ENT<=0")
                row['unregistered_entity_rows'] = inspector.scalar(
                    f'SELECT COUNT(*) FROM {quote(table)} t WHERE NOT EXISTS '
                    '(SELECT 1 FROM Z_PRIMARYKEY p WHERE p.Z_ENT=t.Z_ENT)')
            tables[table] = row
        links = [inspector.relation(s, c, t, 'Z_PK') for s, c, t in LINKS]
        # A finding is a diagnostic, not a guessed rule that NULL/zero or a reverse is illegal.
        scope = [_pointer_scope(inspector, *args) for args in (
            ('ZWACHATSESSION', 'ZLASTMESSAGE', 'ZWAMESSAGE', 'ZCHATSESSION'),
            ('ZWAMESSAGE', 'ZMEDIAITEM', 'ZWAMEDIAITEM', 'ZMESSAGE'))]
        namespaces = {table + '.' + column: _namespace_counts(inspector, table, column)
                      for table, column in (('ZWACHATSESSION', 'ZCONTACTJID'), ('ZWAMESSAGE', 'ZFROMJID'),
                                            ('ZWAMESSAGE', 'ZTOJID'), ('ZWAGROUPMEMBER', 'ZMEMBERJID'))}
        return {'relationship_topology': relationship_topology(inspector),
                'field_patterns': field_patterns(inspector),
                'timestamp_patterns': timestamp_patterns(inspector),
                'ordering_patterns': ordering_patterns(inspector),
                'coredata_allocation_research': coredata_inventory(inspector),
                'message_context_matrix': message_context_matrix(inspector),
                'group_context': group_context(inspector),
                'lid_reference': identity.report if identity else {'state': 'not_supplied'},
                'identity_reference_coverage': {table + '.' + column: identity.coverage(inspector, table, column)
                    for table, column in (('ZWACHATSESSION', 'ZCONTACTJID'), ('ZWAGROUPMEMBER', 'ZMEMBERJID'))} if identity else None,
                'known_tables': tables, 'primary_key_metadata_rows': inspector.rows['Z_PRIMARYKEY'],
                'metadata': _model_metadata(db, inspector.tables),
                'candidate_relationships': [link for link in links if link is not None],
                'candidate_pointer_scope_checks': [check for check in scope if check is not None],
                'namespace_shapes': namespaces,
                'message_type_codes': _bounded_codes(inspector, 'ZWAMESSAGE', 'ZMESSAGETYPE'),
                'direction_codes': _bounded_codes(inspector, 'ZWAMESSAGE', 'ZISFROMME'),
                'unknown_ordinary_tables': sum(t not in (*TABLES, 'Z_METADATA', 'Z_PRIMARYKEY', 'Z_MODELCACHE')
                                               for t in inspector.tables),
                'allocation_and_inheritance_rules_verified': False,
                'relationship_meanings_verified': False}

    inspection = inspect_database(path, timeout_seconds=timeout_seconds, max_input_bytes=max_input_bytes, _analyze=analyze)
    if identity is not None:
        identity.verify_unchanged()
    # Strip arbitrary schema names and Android-specific fields at this boundary.
    result = {'tool': 'wamigrate', 'version': inspection['version'], 'report_schema': 5,
            'stage': 'ios_store_research', 'status': 'reference_only',
            'device_role': device_role, 'device_role_evidence': 'caller_declared_not_inferred',
            'input_sha256': inspection['input_sha256'], 'input_bytes': inspection['input_bytes'],
            'schema_fingerprint_sha256': inspection['schema']['fingerprint_sha256'],
            'ordinary_tables': inspection['schema']['ordinary_table_count'],
            'excluded_table_counts': inspection['schema']['excluded_table_counts'],
            'integrity_check': inspection['integrity_check'], 'foreign_key_violations': inspection['foreign_key_violations'],
            **inspection['analysis'], 'chat_content_included': False, 'row_identities_included': False,
            'arbitrary_schema_identifiers_included': False,
            'source_modified': False, 'phone_data_modified': False, 'active_account_verified': False,
            'same_account_as_android_verified': False, 'primary_mode_baseline_verified': False,
            'ready_for_conversion': False, 'ready_for_restore': False}

    result['structural_evidence_profile'] = structural_profile(result)
    return result
