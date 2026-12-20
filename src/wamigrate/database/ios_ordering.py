"""Literal numeric order/pointer diagnostics; never prescribes app ordering rules."""
from ..local import MigrationError
from .ios_fields import finite_numeric

MAX_ORDER_ROWS = 1_000_000


def ordering_patterns(inspector):
    if not (inspector.has('ZWAMESSAGE', 'Z_PK', 'ZCHATSESSION') and
            inspector.has('ZWACHATSESSION', 'Z_PK', 'ZLASTMESSAGE')):
        return {'state': 'shape_unavailable', 'ordering_rules_verified': False}
    if max(inspector.rows['ZWAMESSAGE'], inspector.rows['ZWACHATSESSION']) > MAX_ORDER_ROWS:
        raise MigrationError('Ordering observations exceed their row limit; no report was published.')
    db = inspector.db
    owner = "typeof(c.Z_PK)='integer' AND c.Z_PK>0"
    unique_owner = '(SELECT COUNT(*) FROM ZWACHATSESSION x WHERE x.Z_PK=c.Z_PK)=1'
    matches = '(SELECT COUNT(*) FROM ZWAMESSAGE m WHERE m.Z_PK=c.ZLASTMESSAGE)'
    valid_target = "EXISTS(SELECT 1 FROM ZWAMESSAGE m WHERE m.Z_PK=c.ZLASTMESSAGE AND typeof(m.Z_PK)='integer' AND m.Z_PK>0)"
    valid_target_session = "EXISTS(SELECT 1 FROM ZWAMESSAGE m WHERE m.Z_PK=c.ZLASTMESSAGE AND typeof(m.ZCHATSESSION)='integer' AND m.ZCHATSESSION>0)"
    same = 'EXISTS(SELECT 1 FROM ZWAMESSAGE m WHERE m.Z_PK=c.ZLASTMESSAGE AND m.ZCHATSESSION=c.Z_PK)'
    state = f"""CASE WHEN NOT ({owner}) THEN 'invalid_session_key'
        WHEN NOT ({unique_owner}) THEN 'ambiguous_session_key'
        WHEN c.ZLASTMESSAGE IS NULL THEN 'null'
        WHEN typeof(c.ZLASTMESSAGE)!='integer' THEN 'noninteger'
        WHEN c.ZLASTMESSAGE=0 THEN 'zero' WHEN c.ZLASTMESSAGE<0 THEN 'negative'
        WHEN {matches}=0 THEN 'unresolved' WHEN {matches}>1 THEN 'multiple_targets'
        WHEN NOT {valid_target} THEN 'invalid_target_key'
        WHEN NOT {valid_target_session} THEN 'invalid_target_session_reference'
        WHEN {same} THEN 'same_session_candidate' ELSE 'different_session_candidate' END"""
    partition = dict(db.execute(f'SELECT {state},COUNT(*) FROM ZWACHATSESSION c GROUP BY 1'))
    if sum(partition.values()) != inspector.rows['ZWACHATSESSION']:
        raise MigrationError('Ordering pointer states do not reconcile; no report was published.')
    eligible = f"({owner}) AND ({unique_owner}) AND typeof(c.ZLASTMESSAGE)='integer' AND c.ZLASTMESSAGE>0 AND {matches}=1 AND {valid_target} AND {valid_target_session} AND {same}"
    result = {'state': 'literal_ordering_observations', 'session_rows': inspector.rows['ZWACHATSESSION'],
              'last_pointer_partition': partition, 'pointer_numeric_date_checks': {'state': 'unavailable'},
              'timestamp_ties': {'state': 'unavailable'}, 'sort_date_adjacency': {'state': 'unavailable'},
              'ordering_rules_verified': False, 'last_pointer_meaning_verified': False}
    unique_session = "typeof(m.ZCHATSESSION)='integer' AND m.ZCHATSESSION>0 AND (SELECT COUNT(*) FROM ZWACHATSESSION c WHERE c.Z_PK=m.ZCHATSESSION)=1 AND EXISTS(SELECT 1 FROM ZWACHATSESSION c WHERE c.Z_PK=m.ZCHATSESSION AND typeof(c.Z_PK)='integer' AND c.Z_PK>0)"
    if not inspector.has('ZWAMESSAGE', 'ZMESSAGEDATE'):
        return result
    date = finite_numeric('m.ZMESSAGEDATE')
    # eligible binds exactly one message target, avoiding arbitrary duplicate selection.
    pointer_date = '(SELECT m.ZMESSAGEDATE FROM ZWAMESSAGE m WHERE m.Z_PK=c.ZLASTMESSAGE)'
    last_date_checks = {}
    for label, predicate in (
        ('at_session_numeric_max', f'{finite_numeric(pointer_date)} AND NOT EXISTS(SELECT 1 FROM ZWAMESSAGE m WHERE m.ZCHATSESSION=c.Z_PK AND {date} AND m.ZMESSAGEDATE>{pointer_date})'),
        ('below_session_numeric_max', f'{finite_numeric(pointer_date)} AND EXISTS(SELECT 1 FROM ZWAMESSAGE m WHERE m.ZCHATSESSION=c.Z_PK AND {date} AND m.ZMESSAGEDATE>{pointer_date})'),
        ('noncomparable', f'NOT {finite_numeric(pointer_date)}'),
        ('at_tied_numeric_max', f'{finite_numeric(pointer_date)} AND NOT EXISTS(SELECT 1 FROM ZWAMESSAGE m WHERE m.ZCHATSESSION=c.Z_PK AND {date} AND m.ZMESSAGEDATE>{pointer_date}) AND (SELECT COUNT(*) FROM ZWAMESSAGE m WHERE m.ZCHATSESSION=c.Z_PK AND {date} AND m.ZMESSAGEDATE={pointer_date})>1')):
        last_date_checks[label] = inspector.scalar(f'SELECT COUNT(*) FROM ZWACHATSESSION c WHERE {eligible} AND ({predicate})')
    expected = partition.get('same_session_candidate', 0)
    if sum(last_date_checks[k] for k in ('at_session_numeric_max', 'below_session_numeric_max', 'noncomparable')) != expected:
        raise MigrationError('Pointer date observations do not reconcile; no report was published.')
    result['pointer_numeric_date_checks'] = {'state': 'same_session_unique_target_only', 'eligible_sessions': expected,
                                            **last_date_checks, 'all_message_categories_included': True}
    if inspector.has('ZWACHATSESSION', 'ZLASTMESSAGEDATE'):
        comparable = f"{finite_numeric('c.ZLASTMESSAGEDATE')} AND {finite_numeric(pointer_date)}"
        counts = {label: inspector.scalar(f'SELECT COUNT(*) FROM ZWACHATSESSION c WHERE {eligible} AND {comparable} AND c.ZLASTMESSAGEDATE {op} {pointer_date}')
                  for label, op in (('equal', '='), ('below', '<'), ('above', '>'))}
        result['session_date_vs_pointer_date'] = {**counts, 'noncomparable': expected - sum(counts.values()),
                                                 'meaning_verified': False}
    tie_sql = f"SELECT m.ZCHATSESSION,m.ZMESSAGEDATE,COUNT(*) n FROM ZWAMESSAGE m WHERE {unique_session} AND {date} GROUP BY 1,2 HAVING COUNT(*)>1"
    tie_groups, tie_rows, tie_sessions = db.execute(
        f'SELECT COUNT(*),COALESCE(SUM(n),0),COUNT(DISTINCT ZCHATSESSION) FROM ({tie_sql})').fetchone()
    considered = inspector.scalar(f'SELECT COUNT(*) FROM ZWAMESSAGE m WHERE {unique_session} AND {date}')
    result['timestamp_ties'] = {'state': 'finite_numeric_dates_in_unique_positive_sessions',
        'considered_message_rows': considered, 'excluded_message_rows': inspector.rows['ZWAMESSAGE'] - considered,
        'tied_groups': tie_groups, 'rows_in_ties': tie_rows, 'sessions_with_ties': tie_sessions,
        'tie_break_rule_verified': False}
    if inspector.has('ZWAMESSAGE', 'ZSORT'):
        sort = finite_numeric('m.ZSORT')
        # Ignore an entire session when numeric sort keys collide; LAG tie order
        # would otherwise create a false deterministic ordering observation.
        sql = f"""WITH eligible AS (
            SELECT m.ZCHATSESSION,m.ZSORT,m.ZMESSAGEDATE FROM ZWAMESSAGE m
            WHERE {unique_session} AND {sort}),
          ambiguous AS (SELECT ZCHATSESSION FROM eligible GROUP BY ZCHATSESSION,ZSORT HAVING COUNT(*)>1),
          comparable AS (SELECT * FROM eligible WHERE ZCHATSESSION NOT IN (SELECT ZCHATSESSION FROM ambiguous)
                        AND {finite_numeric('ZMESSAGEDATE')}),
          adjacent AS (SELECT ZMESSAGEDATE,LAG(ZMESSAGEDATE) OVER (PARTITION BY ZCHATSESSION ORDER BY ZSORT) previous FROM comparable)
          SELECT (SELECT COUNT(*) FROM eligible),
                 (SELECT COUNT(*) FROM eligible WHERE ZCHATSESSION IN (SELECT ZCHATSESSION FROM ambiguous)),
                 (SELECT COUNT(*) FROM comparable),
                 COALESCE(SUM(previous IS NOT NULL AND ZMESSAGEDATE>previous),0),
                 COALESCE(SUM(previous IS NOT NULL AND ZMESSAGEDATE=previous),0),
                 COALESCE(SUM(previous IS NOT NULL AND ZMESSAGEDATE<previous),0),
                 COALESCE(SUM(previous IS NULL),0) FROM adjacent"""
        considered, ambiguous, comparable, above, equal, below, starts = db.execute(sql).fetchone()
        if above + equal + below + starts != comparable:
            raise MigrationError('Sort adjacency observations do not reconcile; no report was published.')
        result['sort_date_adjacency'] = {'state': 'numeric_sort_candidate_only',
            'numeric_sort_rows_in_unique_sessions': considered,
            'excluded_invalid_sort_or_session_rows': inspector.rows['ZWAMESSAGE'] - considered,
            'excluded_rows_in_sessions_with_sort_ties': ambiguous,
            'excluded_noncomparable_date_rows': considered - ambiguous - comparable,
            'comparable_rows': comparable, 'sequence_starts': starts,
            'adjacent_date_increases': above, 'adjacent_date_equals': equal, 'adjacent_date_decreases': below,
            'sort_key_and_gap_semantics_verified': False}
    return result
