"""Bounded, typed parent/media topology. No reply, attachment or sender meanings."""
from collections import Counter

from ..local import MigrationError
from .ios_matrix import context_expressions

MAX_TOPOLOGY_ROWS = 250_000
MAX_TOPOLOGY_CELLS = 1024
LABELS = ('context', 'type_code', 'direction_code', 'member_state')


def _positive(column):
    return f"CASE WHEN typeof({column})='integer' AND {column}>0 THEN {column} ELSE NULL END"


def _reference(column):
    return (f"CASE WHEN {column} IS NULL THEN 'null' WHEN typeof({column})!='integer' THEN 'noninteger' "
            f"WHEN {column}=0 THEN 'zero' WHEN {column}<0 THEN 'negative' ELSE 'positive' END")


def _cycles(nodes, edges):
    # Functional graph, iterative and O(nodes + edges). IDs stay in memory only.
    resolved, members = {}, set()
    components = self_cycles = 0
    for start in nodes:
        if start in resolved:
            continue
        path, positions, current = [], {}, start
        while current not in resolved and current not in positions:
            positions[current] = len(path)
            path.append(current)
            if current not in edges:
                reaches_cycle = False
                break
            current = edges[current]
        else:
            if current in positions:
                cycle = path[positions[current]:]
                members.update(cycle)
                components += 1
                self_cycles += len(cycle) == 1
                reaches_cycle = True
            else:
                reaches_cycle = resolved[current]
        for node in path:
            resolved[node] = reaches_cycle
    return {'state': 'unique_positive_keys_and_unambiguous_targets_only',
            'unique_nodes': len(nodes), 'resolvable_edges': len(edges),
            'cycle_components': components, 'cycle_member_nodes': len(members),
            'self_cycle_components': self_cycles,
            'nodes_leading_to_cycles': sum(resolved.values()) - len(members)}, members


def _source_state(row, degree):
    if row['key'] is None:
        return 'invalid_source_key'
    if degree[row['key']] != 1:
        return 'ambiguous_source_key'
    return None


def _link_state(kind, key, degree):
    if kind != 'positive':
        return kind
    if degree[key] == 0:
        return 'unresolved_target'
    if degree[key] > 1:
        return 'multiple_targets'
    return None


def _counter(counter):
    return dict(sorted(counter.items()))


def relationship_topology(inspector):
    result = {'state': 'core_shape_unavailable', 'parent': {'state': 'shape_unavailable'},
              'media': {'state': 'shape_unavailable'}, 'context_cells': [],
              'reply_and_attachment_meanings_verified': False, 'row_identities_included': False}
    if not inspector.has('ZWAMESSAGE', 'Z_PK', 'ZCHATSESSION'):
        return result
    total = inspector.rows['ZWAMESSAGE'] + inspector.rows.get('ZWAMEDIAITEM', 0)
    if total > MAX_TOPOLOGY_ROWS:
        raise MigrationError('Relationship topology exceeds its row limit; no report was published.')
    expressions = context_expressions(inspector)
    context = ','.join(expressions[name] for name in LABELS) if expressions else "'context_unavailable','unavailable','unavailable','unavailable'"
    parent_available = inspector.has('ZWAMESSAGE', 'ZPARENTMESSAGE')
    media_available = (inspector.has('ZWAMESSAGE', 'ZMEDIAITEM') and
                       inspector.has('ZWAMEDIAITEM', 'Z_PK', 'ZMESSAGE'))
    def reference_fields(column, available):
        return (_reference(column) + ',' + _positive(column)) if available else "'unavailable',NULL"
    query = (f"SELECT {_positive('m.Z_PK')},{_positive('m.ZCHATSESSION')},"
             f"{reference_fields('m.ZPARENTMESSAGE', parent_available)},"
             f"{reference_fields('m.ZMEDIAITEM', media_available)},{context} FROM ZWAMESSAGE m")
    messages = [{'key': key, 'session': session, 'parent_kind': pk, 'parent': parent,
                 'media_kind': mk, 'media': media, 'context': tuple(labels)}
                for key, session, pk, parent, mk, media, *labels in inspector.db.execute(query)]
    if len(messages) != inspector.rows['ZWAMESSAGE']:
        raise MigrationError('Relationship source row count changed; no report was published.')
    message_degree = Counter(row['key'] for row in messages if row['key'] is not None)
    unique_messages = {row['key']: row for row in messages if row['key'] is not None and message_degree[row['key']] == 1}
    media = []
    if media_available:
        media = [{'key': key, 'message_kind': kind, 'message': message} for key, kind, message in
                 inspector.db.execute(f"SELECT {_positive('Z_PK')},{_reference('ZMESSAGE')},{_positive('ZMESSAGE')} FROM ZWAMEDIAITEM")]
    if media_available and len(media) != inspector.rows['ZWAMEDIAITEM']:
        raise MigrationError('Relationship media row count changed; no report was published.')
    media_degree = Counter(row['key'] for row in media if row['key'] is not None)
    unique_media = {row['key']: row for row in media if row['key'] is not None and media_degree[row['key']] == 1}
    cells, parent_counts, media_counts = {}, Counter(), Counter()
    edges, media_references = {}, Counter()
    for row in messages:
        labels = row['context']
        if labels not in cells:
            if len(cells) >= MAX_TOPOLOGY_CELLS:
                raise MigrationError('Relationship topology exceeds its cell limit; no report was published.')
            cells[labels] = {'rows': 0, 'parent_states': Counter(), 'media_states': Counter()}
        cell = cells[labels]; cell['rows'] += 1
        source_state = _source_state(row, message_degree)
        if parent_available:
            state = source_state or _link_state(row['parent_kind'], row['parent'], message_degree)
            if state is None:
                target = unique_messages[row['parent']]
                edges[row['key']] = target['key']
                if row['key'] == target['key']:
                    state = 'self_reference'
                elif row['session'] is None or target['session'] is None:
                    state = 'invalid_session_reference'
                else:
                    state = 'same_session_candidate' if row['session'] == target['session'] else 'different_session_candidate'
        else:
            state = 'unavailable'
        cell['parent_states'][state] += 1; parent_counts[state] += 1
        if media_available:
            state = source_state or _link_state(row['media_kind'], row['media'], media_degree)
            if state is None:
                target = unique_media[row['media']]
                media_references[target['key']] += 1
                reverse = _link_state(target['message_kind'], target['message'], message_degree)
                if reverse is not None:
                    state = 'reverse_' + reverse
                elif target['message'] == row['key']:
                    state = 'reciprocal_candidate'
                else:
                    other = unique_messages[target['message']]
                    if row['session'] is None or other['session'] is None:
                        state = 'reverse_other_message_invalid_session'
                    else:
                        state = ('reverse_other_message_same_session_candidate' if row['session'] == other['session']
                                 else 'reverse_other_message_different_session_candidate')
        else:
            state = 'unavailable'
        cell['media_states'][state] += 1; media_counts[state] += 1
    if sum(parent_counts.values()) != len(messages) or sum(media_counts.values()) != len(messages):
        raise MigrationError('Relationship topology rows do not reconcile; no report was published.')
    if parent_available:
        graph, _ = _cycles(unique_messages, edges)
        result['parent'] = {'state': 'candidate_parent_topology', 'source_message_rows': len(messages),
                            'states': _counter(parent_counts), 'graph': graph,
                            'session_comparison_scope': 'typed_positive_references_not_session_ownership_proof',
                            'reply_meaning_verified': False}
    if media_available:
        reverse_counts = Counter()
        reverse_references = Counter()
        for row in media:
            state = _source_state(row, media_degree) or _link_state(row['message_kind'], row['message'], message_degree)
            if state is None:
                target = unique_messages[row['message']]
                reverse_references[target['key']] += 1
                forward = _link_state(target['media_kind'], target['media'], media_degree)
                state = ('forward_' + forward if forward is not None else
                         'reciprocal_candidate' if target['media'] == row['key'] else 'forward_other_media_candidate')
            reverse_counts[state] += 1
        if sum(reverse_counts.values()) != len(media):
            raise MigrationError('Reverse media topology rows do not reconcile; no report was published.')
        result['media'] = {'state': 'candidate_bipartite_topology', 'source_message_rows': len(messages),
            'source_media_rows': len(media), 'message_to_media_states': _counter(media_counts),
            'media_to_message_states': _counter(reverse_counts),
            'media_targets_shared_by_unique_messages': sum(n > 1 for n in media_references.values()),
            'message_edges_to_shared_media_targets': sum(n for n in media_references.values() if n > 1),
            'message_targets_shared_by_unique_media': sum(n > 1 for n in reverse_references.values()),
            'media_edges_to_shared_message_targets': sum(n for n in reverse_references.values() if n > 1),
            'different_table_keys_are_distinct_nodes': True,
            'attachment_files_or_media_meanings_verified': False}
    result.update(state='typed_relationship_observations', message_rows=len(messages),
                  context_available=expressions is not None, all_message_rows_accounted=True,
                  context_cells=[{**dict(zip(LABELS, labels)), 'rows': value['rows'],
                                  'parent_states': _counter(value['parent_states']),
                                  'media_states': _counter(value['media_states'])}
                                 for labels, value in sorted(cells.items(), key=lambda item: tuple(str(v) for v in item[0]))])
    return result
