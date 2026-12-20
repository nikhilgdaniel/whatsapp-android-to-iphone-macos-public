"""Explicit LID/phone pair observations. Private values never enter reports or logs."""
from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import dataclass, field
import hashlib
from pathlib import Path
import re

from ..local import MigrationError, open_regular, signature
from .inspect import inspect_database, quote, sidecars

MAX_PAIR_ROWS = 100_000
MAX_REFERENCE_ROWS = 1_000_000
LID_SHAPE = re.compile(r'[0-9]{1,64}@lid', re.ASCII)
PHONE_FIELD_SHAPE = re.compile(r'[0-9]{1,20}', re.ASCII)
PHONE_JID_SHAPE = re.compile(r'[0-9]{1,20}@s\.whatsapp\.net', re.ASCII)


@dataclass(repr=False)
class LidEvidence:
    database: Path
    source_signature: tuple
    report: dict
    lids: set = field(default_factory=set)
    pairs: dict = field(default_factory=dict)
    reverse: dict = field(default_factory=dict)

    def verify_unchanged(self):
        with open_regular(self.database) as source:
            if signature(source) != self.source_signature or sidecars(self.database):
                raise MigrationError('The identity reference changed during combined inspection.')
            digest, count = hashlib.sha256(), 0
            while block := source.read(1024**2):
                count += len(block)
                if count > self.source_signature[2]:
                    raise MigrationError('The identity reference changed during combined inspection.')
                digest.update(block)
            if (signature(source) != self.source_signature or sidecars(self.database)
                    or count != self.source_signature[2] or digest.hexdigest() != self.report['input_sha256']):
                raise MigrationError('The identity reference changed during combined inspection.')

    def coverage(self, inspector, table, column):
        if not inspector.has(table, column):
            return {'state': 'column_unavailable'}
        if self.report['state'] != 'candidate_pairs_observed':
            return {'state': 'identity_shape_unavailable'}
        if inspector.rows[table] > MAX_REFERENCE_ROWS:
            raise MigrationError('Reference identity coverage exceeds its row limit.')
        counts = Counter()
        for (value,) in inspector.db.execute(f'SELECT {quote(column)} FROM {quote(table)}'):
            if isinstance(value, str) and LID_SHAPE.fullmatch(value):
                if value not in self.lids:
                    counts['lid_not_found'] += 1
                elif not self.pairs.get(value):
                    counts['lid_known_without_phone'] += 1
                elif len(self.pairs[value]) == 1 and len(self.reverse[next(iter(self.pairs[value]))]) == 1:
                    counts['lid_single_pair_candidate'] += 1
                else:
                    counts['lid_conflicting_pair_candidates'] += 1
            elif isinstance(value, str) and PHONE_JID_SHAPE.fullmatch(value):
                matches = self.reverse.get(value, set())
                if not matches:
                    counts['phone_not_found'] += 1
                elif len(matches) == 1 and len(self.pairs[next(iter(matches))]) == 1:
                    counts['phone_single_pair_candidate'] += 1
                else:
                    counts['phone_conflicting_pair_candidates'] += 1
            else:
                counts['other_or_missing'] += 1
        return {'state': 'literal_field_shape_comparison', 'rows': inspector.rows[table],
                'by_candidate_state': dict(sorted(counts.items())), 'identity_equivalence_verified': False}


def read_lid_reference(path: Path, *, timeout_seconds=60, max_input_bytes=1024**3):
    with open_regular(path) as source:
        before = signature(source)
    evidence = LidEvidence(path, before, {})

    def analyze(db, report):
        required = {'Z_PK', 'Z_ENT', 'ZIDENTIFIER', 'ZPHONENUMBER'}
        candidates = [t for t in report['schema']['tables'] if required <= {c['name'] for c in t['columns'] if not c['hidden']}]
        if len(candidates) != 1:
            return {'state': 'shape_unavailable' if not candidates else 'ambiguous_shape_not_selected',
                    'candidate_tables': len(candidates)}
        table = candidates[0]
        if table['rows'] > MAX_PAIR_ROWS:
            raise MigrationError('Identity pair research exceeds its row limit.')
        pairs, reverse, counts = defaultdict(set), defaultdict(set), Counter()
        for identifier, phone in db.execute(f'SELECT ZIDENTIFIER,ZPHONENUMBER FROM {quote(table["name"])}'):
            counts['rows'] += 1
            if not isinstance(identifier, str) or not LID_SHAPE.fullmatch(identifier):
                counts['unrecognized_lid_shape_rows'] += 1
                continue
            evidence.lids.add(identifier)
            if phone is None:
                counts['phone_null_rows'] += 1
                continue
            if not isinstance(phone, str) or not PHONE_FIELD_SHAPE.fullmatch(phone):
                counts['unrecognized_phone_shape_rows'] += 1
                continue
            # Field-specific candidate representation; no arbitrary JID domain stripping or numeric coercion.
            candidate = phone + '@s.whatsapp.net'
            counts['pair_rows'] += 1
            pairs[identifier].add(candidate)
            reverse[candidate].add(identifier)
        evidence.pairs, evidence.reverse = dict(pairs), dict(reverse)
        unique = sum(map(len, pairs.values()))
        return {'state': 'candidate_pairs_observed', 'candidate_tables': 1,
                'field_shape_profile': 'identifier_numeric_lid_jid_phone_decimal_text_v1',
                **{key: counts[key] for key in ('rows', 'pair_rows', 'phone_null_rows',
                    'unrecognized_lid_shape_rows', 'unrecognized_phone_shape_rows')},
                'distinct_pair_candidates': unique, 'duplicate_pair_rows': counts['pair_rows'] - unique,
                'lid_candidates_with_multiple_phones': sum(len(v) > 1 for v in pairs.values()),
                'phone_candidates_with_multiple_lids': sum(len(v) > 1 for v in reverse.values()),
                'one_to_one_pair_candidates': sum(len(v) == 1 and len(reverse[next(iter(v))]) == 1 for v in pairs.values())}

    result = inspect_database(path, timeout_seconds=timeout_seconds, max_input_bytes=max_input_bytes, _analyze=analyze)
    evidence.report = {'input_sha256': result['input_sha256'], 'input_bytes': result['input_bytes'],
                       'schema_fingerprint_sha256': result['schema']['fingerprint_sha256'],
                       'integrity_check': result['integrity_check'], **result['analysis'],
                       'same_capture_verified': False, 'active_account_verified': False,
                       'identity_equivalence_verified': False, 'ready_for_conversion': False}
    evidence.verify_unchanged()
    return evidence
