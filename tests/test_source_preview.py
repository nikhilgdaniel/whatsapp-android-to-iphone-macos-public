"""Combined read-only preview of archive v1 and the relationship adapter on synthetic sources."""
import json
import os
from pathlib import Path

import pytest

from test_quote_star import source, edit, BODY, KEY, IDENTITY  # noqa: F401
from test_normalized_relationships import tamper
from wamigrate.cli import main
from wamigrate.database import source_preview as module
from wamigrate.database.archive import create_archive
from wamigrate.database.normalized_relationships import create_normalized_relationships
from wamigrate.database.relationships import create_relationships
from wamigrate.database.source_preview import create_source_preview
from wamigrate.local import MigrationError, sha256_file

FLAGS = ('semantic_normalization_complete', 'self_identity_verified', 'candidate_targets_approved',
         'normalization_rules_changed', 'attachment_availability_verified', 'group_semantics_verified',
         'chat_content_included', 'row_identities_included', 'source_modified', 'phone_data_modified',
         'ready_for_conversion', 'ready_for_restore')


def inputs(source, tmp_path, tag='a'):
    archive, _ = create_archive(source, tmp_path / f'archives-{tag}')
    ledger, _ = create_relationships(source, tmp_path / f'ledgers-{tag}')
    adapter, _ = create_normalized_relationships(ledger, tmp_path / f'adapters-{tag}')
    return archive, adapter


def state(*roots):
    return {str(p): (sha256_file(p), p.stat().st_mtime_ns, p.stat().st_mode)
            for root in roots for p in sorted(root.rglob('*')) if p.is_file()}


def runs(work):
    return sorted(work.glob('source-preview-*')) if work.exists() else []


def private_free(report):
    text = json.dumps(report)
    return all(value not in text for value in (BODY, KEY, IDENTITY))


def test_joins_verified_inputs_into_fixed_aggregates(source, tmp_path):
    archive, adapter = inputs(source, tmp_path)
    before = state(archive, adapter)
    run, report = create_source_preview(archive, adapter, tmp_path / 'work')
    assert report['counts'] == {'message': 2, 'chat': 2, 'identity': 2, 'alias': 0, 'media': 0, 'membership': 0}
    assert report['message_contexts'] == [
        {'disposition': 'unresolved', 'star_state': 'raw_one', 'chat_shape': 'non_group_shape', 'reply_state': 'none', 'messages': 1},
        {'disposition': 'unresolved', 'star_state': 'raw_zero', 'chat_shape': 'non_group_shape', 'reply_state': 'structural_only', 'messages': 1}]
    assert report['quote_observations'] == report['candidate_references'] == 1
    assert report['quotes_by_candidate_witness_count'] == {'0': 0, '1': 1, '2': 0}
    assert report['candidate_contexts'] == {'same_chat': 1}
    assert report['dispositions'] == {'supported': 0, 'unsupported': 0, 'unresolved': 2, 'sentinel_candidate': 0}
    assert report['link_counts']['distinct_messages_with_quote_evidence'] == 1
    assert report['inputs_independently_verified'] is report['message_join_one_to_one'] is True
    assert all(report[flag] is False for flag in FLAGS)
    assert private_free(report)
    # Inputs are read, never changed; the run holds only the report.
    assert state(archive, adapter) == before
    assert {p.name for p in run.iterdir()} == {'migration-report.json'}
    assert run.stat().st_mode & 0o777 == 0o700 and (run / 'migration-report.json').stat().st_mode & 0o777 == 0o600
    assert json.loads((run / 'migration-report.json').read_text()) == report


def test_unresolved_quote_and_group_shape_are_partitioned_not_promoted(source, tmp_path):
    edit(source, 'DELETE FROM message WHERE _id=1')
    edit(source, "UPDATE jid SET server='g.us' WHERE _id=1")
    archive, adapter = inputs(source, tmp_path)
    _, report = create_source_preview(archive, adapter, tmp_path / 'work')
    assert report['quotes_by_candidate_witness_count'] == {'0': 1, '1': 0, '2': 0}
    assert report['candidate_references'] == 0 and report['candidate_contexts'] == {}
    (cell,) = report['message_contexts']
    assert cell['chat_shape'] == 'group_shape' and cell['reply_state'] == 'unresolved'
    assert report['link_counts']['group_shaped_chats'] == 1
    assert report['dispositions']['supported'] == 0 and report['group_semantics_verified'] is False


def test_inputs_from_different_sources_are_refused(source, tmp_path):
    archive, _ = inputs(source, tmp_path, 'a')
    edit(source, "UPDATE message SET status=1 WHERE _id=2")
    _, adapter = inputs(source, tmp_path, 'b')
    with pytest.raises(MigrationError, match='same exact source'):
        create_source_preview(archive, adapter, tmp_path / 'work')
    (run,) = runs(tmp_path / 'work')
    assert not (run / 'migration-report.json').exists() and (run / 'failure.private.json').exists()


def test_refreshed_checksum_tampering_fails_independent_verification(source, tmp_path):
    archive, adapter = inputs(source, tmp_path)
    tamper(adapter, "UPDATE source_message SET disposition='unsupported' WHERE source_row_id=1")
    with pytest.raises(MigrationError):
        create_source_preview(archive, adapter, tmp_path / 'work')
    assert all(not (r / 'migration-report.json').exists() for r in runs(tmp_path / 'work'))


def test_tampered_archive_fails_before_composition(source, tmp_path, monkeypatch):
    archive, adapter = inputs(source, tmp_path)
    path = archive / 'archive.sqlite'
    path.chmod(0o600)
    edit(path, "UPDATE message SET disposition='supported' WHERE source_row_id=1")
    path.chmod(0o400)
    called = []
    monkeypatch.setattr(module, '_preview', lambda *a: called.append(1))
    with pytest.raises(MigrationError):
        create_source_preview(archive, adapter, tmp_path / 'work')
    assert called == []


@pytest.mark.parametrize('case', ['extra_file', 'missing_file', 'symlink', 'permissions'])
def test_unsafe_or_incomplete_inputs_rejected(source, tmp_path, case):
    archive, adapter = inputs(source, tmp_path)
    if case == 'extra_file':
        (archive / 'notes.txt').write_text('x')
        os.chmod(archive / 'notes.txt', 0o600)
    elif case == 'missing_file':
        (adapter / 'relationship-input' / 'relationships.sqlite').unlink()
    elif case == 'symlink':
        report = archive / 'migration-report.json'
        moved = tmp_path / 'moved.json'
        report.rename(moved)
        report.symlink_to(moved)
    else:
        os.chmod(adapter, 0o755)
    with pytest.raises(MigrationError):
        create_source_preview(archive, adapter, tmp_path / 'work')


def test_input_change_during_composition_prevents_completion(source, tmp_path, monkeypatch):
    archive, adapter = inputs(source, tmp_path)
    original = module._preview

    def touched(*args):
        result = original(*args)
        os.utime(archive / 'source.sqlite', ns=(1, 1))
        return result
    monkeypatch.setattr(module, '_preview', touched)
    with pytest.raises(MigrationError, match='changed'):
        create_source_preview(archive, adapter, tmp_path / 'work')
    (run,) = runs(tmp_path / 'work')
    assert not (run / 'migration-report.json').exists()


@pytest.mark.parametrize('limits', [{'timeout_seconds': 0}, {'timeout_seconds': float('nan')},
                                    {'max_input_bytes': 0}, {'max_bundles_bytes': 1},
                                    {'max_bundles_bytes': module.MAX_BUNDLES + 1}])
def test_bad_limits_and_nested_output_allocate_no_run(source, tmp_path, limits):
    archive, adapter = inputs(source, tmp_path)
    with pytest.raises(MigrationError):
        create_source_preview(archive, adapter, tmp_path / 'work', **limits)
    with pytest.raises(MigrationError, match='outside'):
        create_source_preview(archive, adapter, archive / 'nested')
    assert runs(tmp_path / 'work') == [] and not (archive / 'nested').exists()


def test_size_limit_refuses_large_inputs(source, tmp_path):
    archive, adapter = inputs(source, tmp_path)
    with pytest.raises(MigrationError, match='size limit'):
        create_source_preview(archive, adapter, tmp_path / 'work', max_input_bytes=100)


def test_unexpected_failure_is_sanitized(source, tmp_path, monkeypatch):
    archive, adapter = inputs(source, tmp_path)

    def broken(*args):
        raise RuntimeError(BODY)
    monkeypatch.setattr(module, '_preview', broken)
    with pytest.raises(MigrationError) as error:
        create_source_preview(archive, adapter, tmp_path / 'work')
    assert BODY not in str(error.value)


def test_cli_prints_counts_only(source, tmp_path, capsys):
    archive, adapter = inputs(source, tmp_path)
    work = tmp_path / 'work'
    assert main(['source-preview', str(archive), str(adapter), '--work-dir', str(work)]) == 0
    out = capsys.readouterr().out
    assert 'Messages: 2; chats: 2; quote observations: 1.' in out and private_free(out)
    assert main(['source-preview', str(archive), str(adapter), '--work-dir', str(work), '--json']) == 0
    data = json.loads(capsys.readouterr().out)
    assert Path(data['preview']).parent == work and len(runs(work)) == 2
    edit(source, "UPDATE message SET status=1 WHERE _id=2")
    _, other = inputs(source, tmp_path, 'b')
    assert main(['source-preview', str(archive), str(other), '--work-dir', str(work)]) == 1
    assert private_free(capsys.readouterr().err)


def test_join_check_catches_disposition_drift_even_if_verification_is_bypassed(source, tmp_path, monkeypatch):
    # Defence in depth: a writer-version drift between two individually valid inputs must still fail.
    archive, adapter = inputs(source, tmp_path)
    tamper(adapter, "UPDATE source_message SET reasons_json='[]' WHERE source_row_id=1")

    def unchecked(bundle, **kwargs):
        report = json.loads((bundle / 'migration-report.json').read_text())
        report['files']['relationship-input'] = {name: {'sha256': sha256_file(bundle / 'relationship-input' / name),
                                                        'bytes': (bundle / 'relationship-input' / name).stat().st_size}
                                                 for name in ('migration-report.json', 'relationships.sqlite', 'source.sqlite')}
        return report
    monkeypatch.setattr(module, 'verify_normalized_relationships', unchecked)
    with pytest.raises(MigrationError, match='one-to-one'):
        create_source_preview(archive, adapter, tmp_path / 'work')
