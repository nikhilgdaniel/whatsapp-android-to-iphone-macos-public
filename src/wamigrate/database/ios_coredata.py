"""Bounded Core Data metadata observations. Never allocates or writes object IDs."""
from collections import Counter, defaultdict

from ..local import MigrationError
from .inspect import quote

MAX_ENTITIES = 4096
MAX_ENTITY_TABLES = 256


def coredata_inventory(inspector):
    if not inspector.has('Z_PRIMARYKEY', 'Z_ENT', 'Z_NAME', 'Z_SUPER', 'Z_MAX'):
        return {'state': 'metadata_shape_unavailable', 'allocation_rules_verified': False}
    if inspector.rows['Z_PRIMARYKEY'] > MAX_ENTITIES:
        raise MigrationError('Core Data metadata exceeds its entity limit.')
    records, counts = defaultdict(list), Counter()
    names = Counter()
    for ent, name, parent, maximum in inspector.db.execute('SELECT Z_ENT,Z_NAME,Z_SUPER,Z_MAX FROM Z_PRIMARYKEY'):
        valid_id = type(ent) is int and 0 < ent <= 2147483647
        valid_name = isinstance(name, str) and 0 < len(name) <= 256
        valid_parent = parent is None or type(parent) is int and 0 <= parent <= 2147483647
        valid_counter = type(maximum) is int and maximum >= 0
        for key, good in (('invalid_entity_id_rows', valid_id), ('invalid_name_rows', valid_name),
                          ('invalid_parent_rows', valid_parent), ('invalid_counter_rows', valid_counter)):
            counts[key] += not good
        if valid_name:
            names[name] += 1
        if valid_id:
            records[ent].append((name if valid_name else None, parent, maximum, valid_parent, valid_counter))
    unique = {ent: rows[0] for ent, rows in records.items() if len(rows) == 1}
    roots, unresolved, cycles, depths = {}, set(), set(), {}
    for start in unique:
        path, positions, current = [], {}, start
        while True:
            if current in roots:
                root, depth = roots[current], depths[current]
                break
            if current in unresolved or current not in unique:
                root, depth = None, 0
                break
            if current in positions:
                cycles.update(path[positions[current]:])
                root, depth = None, 0
                break
            positions[current] = len(path)
            path.append(current)
            _, parent, _, valid_parent, _ = unique[current]
            if not valid_parent:
                root, depth = None, 0
                break
            if parent in (None, 0):
                root, depth = current, -1
                break
            current = parent
        for ent in reversed(path):
            if root is None:
                unresolved.add(ent)
            else:
                depth += 1
                roots[ent], depths[ent] = root, depth
    tables = [t for t, columns in inspector.tables.items() if {'Z_PK', 'Z_ENT'} <= columns]
    if len(tables) > MAX_ENTITY_TABLES:
        raise MigrationError('Core Data inventory exceeds its table limit.')
    observed_max, root_max = {}, {}
    entity_tables = defaultdict(set)
    for table in tables:
        ident = quote(table)
        counts['invalid_record_key_or_entity_rows'] += inspector.scalar(
            f"SELECT COUNT(*) FROM {ident} WHERE Z_PK IS NULL OR typeof(Z_PK)!='integer' OR Z_PK<=0 OR Z_ENT IS NULL OR typeof(Z_ENT)!='integer' OR Z_ENT<=0")
        rows = inspector.db.execute(f"SELECT Z_ENT,COUNT(*),MAX(Z_PK) FROM {ident} WHERE typeof(Z_PK)='integer' AND Z_PK>0 AND typeof(Z_ENT)='integer' AND Z_ENT>0 GROUP BY Z_ENT LIMIT ?", (MAX_ENTITIES + 1,)).fetchall()
        if len(rows) > MAX_ENTITIES:
            raise MigrationError('Core Data observations exceed their entity limit.')
        for ent, n, maximum in rows:
            entity_tables[ent].add(table)
            observed_max[ent] = max(observed_max.get(ent, 0), maximum)
            if ent not in unique:
                counts['rows_with_unknown_or_ambiguous_entity'] += n
            elif ent not in roots:
                counts['rows_without_resolved_root'] += n
            else:
                root = roots[ent]
                root_max[root] = max(root_max.get(root, 0), maximum)
    root_ids = {ent for ent, data in unique.items() if data[3] and data[1] in (None, 0)}
    comparable = {root for root in root_max if unique[root][4]}
    # Compare the candidate root counter with all observed descendant keys. Child
    # Z_MAX values are not independently treated as allocation limits.
    return {'state': 'candidate_metadata_observed', 'metadata_rows': inspector.rows['Z_PRIMARYKEY'],
            **dict(sorted(counts.items())),
            'duplicate_entity_id_groups': sum(len(v) > 1 for v in records.values()),
            'duplicate_entity_name_groups': sum(n > 1 for n in names.values()),
            'unique_valid_entity_ids': len(unique), 'root_entities': len(root_ids),
            'nonroot_entities': sum(v[3] and v[1] not in (None, 0) for v in unique.values()),
            'cycle_entities': len(cycles), 'entities_without_resolved_root': len(unresolved),
            'maximum_observed_hierarchy_depth': max(depths.values(), default=None),
            'ordinary_entity_tables': len(tables), 'entity_ids_observed_in_rows': len(observed_max),
            'entities_observed_in_multiple_tables': sum(len(v) > 1 for v in entity_tables.values()),
            'name_derived_table_candidates': sum(
                len(v) == 1 and ent in unique and unique[ent][0] is not None
                and 'Z' + unique[ent][0].upper() == next(iter(v)) for ent, v in entity_tables.items()),
            'roots_with_observed_keys': len(root_max), 'root_counters_compared': len(comparable),
            'root_counters_below_observed_keys': sum(unique[root][2] < root_max[root] for root in comparable),
            'observed_roots_with_invalid_counter': sum(not unique[root][4] for root in root_max),
            'counter_comparison_scope': 'candidate_superentity_root',
            'entity_ids_names_and_key_values_included': False,
            'allocation_rules_verified': False, 'safe_next_key_available': False}
