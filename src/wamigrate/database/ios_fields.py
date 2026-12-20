"""Fixed-field aggregate observations; presence is never a required-attribute rule."""
from datetime import datetime, timezone

from ..local import MigrationError
from .inspect import affinity, quote
from .ios_matrix import context_expressions

MAX_FIELD_CELLS = 1024
STORAGE_TYPES = ('null', 'integer', 'real', 'text', 'blob')
MESSAGE_FIELDS = ('Z_OPT', 'ZMESSAGETYPE', 'ZISFROMME', 'ZCHATSESSION', 'ZGROUPMEMBER',
                  'ZMEDIAITEM', 'ZPARENTMESSAGE', 'ZMESSAGEDATE', 'ZSENTDATE', 'ZSORT',
                  'ZSTANZAID', 'ZSTARRED', 'ZFLAGS', 'ZFROMJID', 'ZTOJID')
SESSION_FIELDS = ('Z_OPT', 'ZLASTMESSAGE', 'ZLASTMESSAGEDATE', 'ZGROUPINFO',
                  'ZARCHIVED', 'ZUNREADCOUNT', 'ZMESSAGECOUNTER')
TIMESTAMP_FIELDS = (('ZWAMESSAGE', 'ZMESSAGEDATE'), ('ZWAMESSAGE', 'ZSENTDATE'),
                    ('ZWACHATSESSION', 'ZLASTMESSAGEDATE'))


def finite_numeric(value):
    # Range comparison avoids abs(INT64_MIN) overflow and excludes +/- infinity.
    return f"(typeof({value}) IN ('integer','real') AND {value} BETWEEN -1.7976931348623157e308 AND 1.7976931348623157e308)"


def _storage_expressions(value):
    return [f"COALESCE(SUM(typeof({value})='{kind}'),0)" for kind in STORAGE_TYPES] + [
        f"COALESCE(SUM(typeof({value})='text' AND length({value})=0),0)",
        f"COALESCE(SUM(typeof({value})='blob' AND length({value})=0),0)"]


def _storage(values, total):
    result = dict(zip(STORAGE_TYPES, values[:5]))
    if sum(result.values()) != total:
        raise MigrationError('Field storage classes do not reconcile; no report was published.')
    return {'storage_classes': result, 'empty_text_rows': values[5], 'empty_blob_rows': values[6]}


def _constraints(inspector, table, fields):
    columns = {row[1]: row for row in inspector.db.execute(
        'SELECT cid,name,type,[notnull],pk,hidden FROM pragma_table_xinfo(?)', (table,))}
    # Defaults, expressions, arbitrary type names and column names never cross this boundary.
    return {field: {'affinity': affinity(columns[field][2]), 'declared_not_null': bool(columns[field][3]),
                    'declared_primary_key': bool(columns[field][4])} for field in fields}


def field_patterns(inspector):
    result = {'state': 'fixed_field_observations', 'required_attribute_rules_verified': False,
              'message_text_read': False, 'message_fields': {}, 'session_fields': {}}
    fields = [f for f in MESSAGE_FIELDS if inspector.has('ZWAMESSAGE', f)]
    result['message_fields'] = _constraints(inspector, 'ZWAMESSAGE', fields)
    result['unavailable_message_fields'] = [f for f in MESSAGE_FIELDS if f not in fields]
    expressions = context_expressions(inspector)
    if expressions is None:
        result['message_cells'] = {'state': 'context_unavailable'}
    else:
        labels = ('context', 'type_code', 'direction_code', 'member_state')
        context = ','.join(f'{expressions[name]} AS {name}' for name in labels)
        # Only fixed allowlisted fields are referenced; ZTEXT is deliberately excluded.
        aggregates = [expression for field in fields for expression in _storage_expressions('m.' + quote(field))]
        selection = ','.join([context, 'COUNT(*)', *aggregates])
        rows = inspector.db.execute(f'SELECT {selection} FROM ZWAMESSAGE m '
                                   'GROUP BY 1,2,3,4 ORDER BY 1,2,3,4 LIMIT ?',
                                   (MAX_FIELD_CELLS + 1,)).fetchall()
        if len(rows) > MAX_FIELD_CELLS:
            raise MigrationError('Field context observations exceed their cell limit; no report was published.')
        cells = [{**dict(zip(labels, row[:4])), 'rows': row[4],
                  'fields': {field: _storage(row[5 + i * 7:12 + i * 7], row[4])
                             for i, field in enumerate(fields)}} for row in rows]
        if sum(cell['rows'] for cell in cells) != inspector.rows['ZWAMESSAGE']:
            raise MigrationError('Field context rows do not reconcile; no report was published.')
        result['message_cells'] = {'state': 'joint_field_observations', 'cells': cells,
                                   'cell_count': len(cells), 'all_rows_accounted': True}
    session_fields = [f for f in SESSION_FIELDS if inspector.has('ZWACHATSESSION', f)]
    constraints = _constraints(inspector, 'ZWACHATSESSION', session_fields)
    total = inspector.rows.get('ZWACHATSESSION', 0)
    for field in session_fields:
        values = inspector.db.execute('SELECT ' + ','.join(_storage_expressions(quote(field))) +
                                      ' FROM ZWACHATSESSION').fetchone()
        result['session_fields'][field] = {**constraints[field], **_storage(values, total)}
    result['unavailable_session_fields'] = [f for f in SESSION_FIELDS if f not in session_fields]
    return result


def timestamp_patterns(inspector):
    # Deliberately broad, versioned hypotheses, not inferred epochs/units or raw dates.
    lower = int(datetime(2009, 1, 1, tzinfo=timezone.utc).timestamp())
    upper = int(datetime(2100, 1, 1, tzinfo=timezone.utc).timestamp())
    hypotheses = {'unix_seconds': (lower, upper), 'unix_milliseconds': (lower * 1000, upper * 1000),
                  'reference_2001_seconds': (lower - 978307200, upper - 978307200)}
    fields = {}
    for table, field in TIMESTAMP_FIELDS:
        if not inspector.has(table, field):
            fields[table + '.' + field] = {'state': 'unavailable'}
            continue
        value = quote(field); finite = finite_numeric(value)
        expressions = _storage_expressions(value)
        predicates = [finite, f'{finite} AND {value}=0', f'{finite} AND {value}<0',
                      f'{finite} AND {value}>0', f'{finite} AND {value}!=round({value},0)',
                      f"typeof({value}) IN ('integer','real') AND NOT {finite}"]
        ranges = [f'{finite} AND {value}>={low} AND {value}<{high}' for low, high in hypotheses.values()]
        expressions += [f'COALESCE(SUM({predicate}),0)' for predicate in predicates + ranges]
        row = inspector.db.execute('SELECT ' + ','.join(expressions) + f' FROM {quote(table)}').fetchone()
        fields[table + '.' + field] = {'state': 'numeric_hypotheses_only',
            **_storage(row[:7], inspector.rows[table]),
            **dict(zip(('finite_numeric_rows', 'zero_rows', 'negative_rows', 'positive_rows',
                        'fractional_rows', 'nonfinite_numeric_rows'), row[7:13])),
            'candidate_window_rows': dict(zip(hypotheses, row[13:])),
            'epoch_and_unit_verified': False}
    pairs = {'state': 'unavailable'}
    if inspector.has('ZWAMESSAGE', 'ZMESSAGEDATE', 'ZSENTDATE'):
        comparable = f"{finite_numeric('ZMESSAGEDATE')} AND {finite_numeric('ZSENTDATE')}"
        row = inspector.db.execute('SELECT ' + ','.join(
            f'COALESCE(SUM(({comparable}) AND ZSENTDATE {op} ZMESSAGEDATE),0)' for op in ('=', '<', '>')) +
            ' FROM ZWAMESSAGE').fetchone()
        pairs = dict(zip(('sent_equals_message', 'sent_below_message', 'sent_above_message'), row))
        pairs.update(state='literal_numeric_comparison', noncomparable_rows=inspector.rows['ZWAMESSAGE'] - sum(row),
                     semantic_meaning_verified=False)
    return {'profile_version': 1, 'candidate_calendar_window': '2009-01-01 inclusive to 2100-01-01 exclusive UTC',
            'candidate_windows_may_overlap': True, 'fields': fields, 'message_sent_pair': pairs,
            'raw_dates_or_ranges_included': False, 'epoch_and_unit_verified': False}
