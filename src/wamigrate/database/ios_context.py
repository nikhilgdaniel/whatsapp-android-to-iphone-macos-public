"""Candidate group context diagnostics; no sender, membership or flag meanings promoted."""
from ..local import MigrationError
from .inspect import quote


def group_context(inspector):
    required = (('ZWAMESSAGE', ('Z_PK', 'ZCHATSESSION', 'ZGROUPMEMBER')),
                ('ZWACHATSESSION', ('Z_PK', 'ZCONTACTJID')),
                ('ZWAGROUPMEMBER', ('Z_PK', 'ZCHATSESSION', 'ZMEMBERJID')))
    if not all(inspector.has(table, *columns) for table, columns in required):
        return {'state': 'shape_unavailable'}
    db = inspector.db
    # EXISTS counts each message once even if malformed targets have duplicate keys.
    group = "EXISTS(SELECT 1 FROM ZWACHATSESSION c WHERE c.Z_PK=m.ZCHATSESSION AND typeof(c.ZCONTACTJID)='text' AND instr(c.ZCONTACTJID,'@')>1 AND substr(c.ZCONTACTJID,instr(c.ZCONTACTJID,'@')+1)='g.us')"
    member = 'EXISTS(SELECT 1 FROM ZWAGROUPMEMBER g WHERE g.Z_PK=m.ZGROUPMEMBER)'
    same = 'EXISTS(SELECT 1 FROM ZWAGROUPMEMBER g WHERE g.Z_PK=m.ZGROUPMEMBER AND g.ZCHATSESSION=m.ZCHATSESSION)'
    positive = "typeof(m.ZGROUPMEMBER)='integer' AND m.ZGROUPMEMBER>0"
    conditions = {
        'null': 'm.ZGROUPMEMBER IS NULL',
        'zero_integer': "typeof(m.ZGROUPMEMBER)='integer' AND m.ZGROUPMEMBER=0",
        'negative_integer': "typeof(m.ZGROUPMEMBER)='integer' AND m.ZGROUPMEMBER<0",
        'noninteger_nonnull': "m.ZGROUPMEMBER IS NOT NULL AND typeof(m.ZGROUPMEMBER)!='integer'",
        'positive_unresolved': f'{positive} AND NOT {member}',
        'positive_resolved_same_session_candidate': f'{positive} AND {same}',
        'positive_resolved_without_same_session_candidate': f'{positive} AND {member} AND NOT {same}',
    }
    groups = inspector.scalar(f'SELECT COUNT(*) FROM ZWAMESSAGE m WHERE {group}')
    partition = {name: inspector.scalar(f'SELECT COUNT(*) FROM ZWAMESSAGE m WHERE ({group}) AND ({condition})')
                 for name, condition in conditions.items()}
    if sum(partition.values()) != groups:
        raise MigrationError('Group context rows do not reconcile; no report was published.')
    jid_comparisons = {}
    for column in ('ZFROMJID', 'ZTOJID'):
        if not inspector.has('ZWAMESSAGE', column):
            continue
        value = 'm.' + quote(column)
        for label, match in (
            ('equals_session_contact', f'EXISTS(SELECT 1 FROM ZWACHATSESSION c WHERE c.Z_PK=m.ZCHATSESSION AND c.ZCONTACTJID={value})'),
            ('equals_linked_member', f'EXISTS(SELECT 1 FROM ZWAGROUPMEMBER g WHERE g.Z_PK=m.ZGROUPMEMBER AND g.ZMEMBERJID={value})')):
            jid_comparisons[column + '.' + label] = inspector.scalar(
                f'SELECT COUNT(*) FROM ZWAMESSAGE m WHERE ({group}) AND {match}')
    # Codes are preserved only inside a small numeric research range, with no meaning labels.
    codes = []
    direction_available = inspector.has('ZWAMESSAGE', 'ZISFROMME')
    if direction_available:
        for code, count in db.execute(f"SELECT m.ZISFROMME,COUNT(*) FROM ZWAMESSAGE m WHERE ({group}) AND typeof(m.ZISFROMME)='integer' AND m.ZISFROMME BETWEEN 0 AND 255 GROUP BY m.ZISFROMME ORDER BY m.ZISFROMME"):
            codes.append({'code': code, 'rows': count, 'null_member_rows': inspector.scalar(
                f'SELECT COUNT(*) FROM ZWAMESSAGE m WHERE ({group}) AND m.ZISFROMME=? AND m.ZGROUPMEMBER IS NULL', (code,))})
    type_context = {'state': 'column_unavailable'}
    if inspector.has('ZWAMESSAGE', 'ZMESSAGETYPE'):
        rows = db.execute(f"SELECT CASE WHEN typeof(m.ZMESSAGETYPE)='integer' AND m.ZMESSAGETYPE BETWEEN 0 AND 255 THEN m.ZMESSAGETYPE ELSE NULL END, COUNT(*) FROM ZWAMESSAGE m WHERE ({group}) AND m.ZGROUPMEMBER IS NULL GROUP BY 1").fetchall()
        type_context = {'state': 'bounded_numeric_observations',
                        'codes': [{'code': code, 'rows': n} for code, n in rows if code is not None],
                        'null_or_unclassified_rows': sum(n for code, n in rows if code is None),
                        'meanings_verified': False}
    return {'state': 'candidate_context_observed', 'group_namespace_message_rows': groups,
            'member_link_partition': partition,
            'other_context_positive_resolved_member_rows': inspector.scalar(
                f'SELECT COUNT(*) FROM ZWAMESSAGE m WHERE NOT ({group}) AND {positive} AND {member}'),
            'positive_member_links_with_multiple_target_rows': inspector.scalar(
                f'SELECT COUNT(*) FROM ZWAMESSAGE m WHERE ({group}) AND {positive} AND (SELECT COUNT(*) FROM ZWAGROUPMEMBER g WHERE g.Z_PK=m.ZGROUPMEMBER)>1'),
            'jid_literal_comparisons': jid_comparisons, 'direction_context_available': direction_available,
            'direction_code_context': codes, 'null_member_type_context': type_context,
            'direction_null_or_outside_reported_range_rows': groups - sum(r['rows'] for r in codes) if direction_available else None,
            'sender_identity_verified': False, 'current_membership_verified': False,
            'group_namespace_semantics_verified': False}
