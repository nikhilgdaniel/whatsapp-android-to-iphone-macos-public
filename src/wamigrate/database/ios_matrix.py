"""Joint type/direction/member context counts. No semantic labels or sender inference."""
from ..local import MigrationError

MAX_MATRIX_CELLS = 1024


def _code(column):
    return f"CASE WHEN {column} IS NULL THEN 'null' WHEN typeof({column})!='integer' THEN 'noninteger' WHEN {column} BETWEEN 0 AND 255 THEN {column} ELSE 'outside_range' END"


def context_expressions(inspector):
    required = (('ZWAMESSAGE', ('ZCHATSESSION', 'ZGROUPMEMBER', 'ZMESSAGETYPE', 'ZISFROMME', 'ZFROMJID')),
                ('ZWACHATSESSION', ('Z_PK', 'ZCONTACTJID')), ('ZWAGROUPMEMBER', ('Z_PK', 'ZCHATSESSION', 'ZMEMBERJID')))
    if not all(inspector.has(t, *cols) for t, cols in required):
        return None
    sessions = '(SELECT COUNT(*) FROM ZWACHATSESSION c WHERE c.Z_PK=m.ZCHATSESSION)'
    namespace = "substr(c.ZCONTACTJID,instr(c.ZCONTACTJID,'@')+1)"
    def scoped(condition):
        return f"EXISTS(SELECT 1 FROM ZWACHATSESSION c WHERE c.Z_PK=m.ZCHATSESSION AND typeof(c.ZCONTACTJID)='text' AND instr(c.ZCONTACTJID,'@')>1 AND {condition})"
    group_scope = scoped(namespace + "='g.us'")
    peer_scope = scoped(namespace + " IN ('lid','s.whatsapp.net')")
    context = f"CASE WHEN {sessions}=0 THEN 'missing_session' WHEN {sessions}>1 THEN 'ambiguous_session' WHEN {group_scope} THEN 'group_namespace' WHEN {peer_scope} THEN 'peer_namespace' ELSE 'other_session' END"
    members = '(SELECT COUNT(*) FROM ZWAGROUPMEMBER g WHERE g.Z_PK=m.ZGROUPMEMBER)'
    same = 'EXISTS(SELECT 1 FROM ZWAGROUPMEMBER g WHERE g.Z_PK=m.ZGROUPMEMBER AND g.ZCHATSESSION=m.ZCHATSESSION)'
    link = f"CASE WHEN m.ZGROUPMEMBER IS NULL THEN 'null' WHEN typeof(m.ZGROUPMEMBER)!='integer' THEN 'noninteger' WHEN m.ZGROUPMEMBER=0 THEN 'zero' WHEN m.ZGROUPMEMBER<0 THEN 'negative' WHEN {members}=0 THEN 'unresolved' WHEN {members}>1 THEN 'multiple_targets' WHEN {same} THEN 'same_session_candidate' ELSE 'different_session_candidate' END"
    from_session = "EXISTS(SELECT 1 FROM ZWACHATSESSION c WHERE c.Z_PK=m.ZCHATSESSION AND typeof(c.ZCONTACTJID)='text' AND typeof(m.ZFROMJID)='text' AND c.ZCONTACTJID=m.ZFROMJID)"
    from_member = "EXISTS(SELECT 1 FROM ZWAGROUPMEMBER g WHERE g.Z_PK=m.ZGROUPMEMBER AND typeof(g.ZMEMBERJID)='text' AND typeof(m.ZFROMJID)='text' AND g.ZMEMBERJID=m.ZFROMJID)"
    return {'context': context, 'type_code': _code('m.ZMESSAGETYPE'),
            'direction_code': _code('m.ZISFROMME'), 'member_state': link,
            'from_session': from_session, 'from_member': from_member}


def message_context_matrix(inspector):
    expressions = context_expressions(inspector)
    if expressions is None:
        return {'state': 'shape_unavailable', 'type_and_sender_meanings_verified': False}
    selection = ','.join(f'{expression} AS {name}' for name, expression in expressions.items())
    rows = inspector.db.execute(f"""WITH observations AS (
        SELECT {selection}
        FROM ZWAMESSAGE m)
        SELECT context,type_code,direction_code,member_state,COUNT(*),SUM(from_session),SUM(from_member)
        FROM observations GROUP BY 1,2,3,4 ORDER BY 1,2,3,4 LIMIT ?""", (MAX_MATRIX_CELLS + 1,)).fetchall()
    if len(rows) > MAX_MATRIX_CELLS:
        raise MigrationError('Message context matrix exceeds its cell limit; no report was published.')
    cells = [{'context': c, 'type_code': t, 'direction_code': d, 'member_state': s, 'rows': n,
              'from_equals_session_rows': fs, 'from_equals_member_rows': fm} for c, t, d, s, n, fs, fm in rows]
    total = sum(row['rows'] for row in cells)
    if total != inspector.rows['ZWAMESSAGE']:
        raise MigrationError('Message context matrix rows do not reconcile; no report was published.')
    return {'state': 'joint_observations', 'message_rows': total, 'cell_count': len(cells), 'cells': cells,
            'all_rows_accounted': True, 'type_and_sender_meanings_verified': False}
