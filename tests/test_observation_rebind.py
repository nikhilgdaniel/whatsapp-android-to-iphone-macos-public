"""Re-binding human observations to a later snapshot only when the observed rows are provably unchanged."""
import json
import os
import shutil
import sqlite3

import pytest

from test_interpretation import MATCHING, PRIVATE, ledger, observe, profile_for, source  # noqa: F401
from wamigrate.cli import main
from wamigrate.database.archive import create_archive
from wamigrate.database.interpretation import interpret_archive
from wamigrate.database.observation_rebind import rebind_observations
from wamigrate.database.semantics import _load_evidence, audit_semantics
from wamigrate.local import MigrationError, sha256_file


def later(source, tmp_path, *sql):
    """A later snapshot: same schema, one new message, plus optional edits."""
    target = tmp_path / "later.sqlite"
    shutil.copyfile(source, target)
    with sqlite3.connect(target) as db:
        db.execute("INSERT INTO message VALUES (100,1,0,1,?,1700009000000,0,?)", (PRIVATE + "k100", PRIVATE + "_NEW"))
        for statement in sql:
            db.execute(statement)
    return target


def runs(work):
    return sorted(work.glob("observation-rebind-*")) if work.exists() else []


def test_unchanged_rows_rebind_and_interpretation_runs_on_later_snapshot(source, tmp_path):
    evidence = observe(source, tmp_path, MATCHING)
    target = later(source, tmp_path)
    before = sha256_file(source), sha256_file(target), sha256_file(evidence)
    run, report = rebind_observations(source, evidence, target, tmp_path / "work")
    assert report["rows_rechecked"] == report["rows_unchanged"] == 2
    assert report["status_on_prior"] == report["status_on_target"] == "corroborated_on_this_snapshot"
    assert report["companion_tables_with_rows"] == ["message_details", "receipt_user"]
    assert report["human_review_repeated"] is False and report["new_rows_reviewed"] == 0
    assert (sha256_file(source), sha256_file(target), sha256_file(evidence)) == before
    rebound = _load_evidence(run / "observations.json")
    assert rebound["evidence_schema"] == 2 and rebound["input_sha256"] == sha256_file(target)
    assert rebound["derived_from"]["input_sha256"] == sha256_file(source)
    assert rebound["derived_from"]["observations_sha256"] == before[2]
    assert (run / "observations.json").stat().st_mode & 0o777 == 0o600 and run.stat().st_mode & 0o777 == 0o700
    assert PRIVATE not in json.dumps(report) and PRIVATE not in (run / "observations.json").read_text()
    # The original file is still rejected on the later snapshot; only the rebound one applies there.
    with pytest.raises(MigrationError, match="different source"):
        audit_semantics(target, evidence)
    bundle, _ = create_archive(target, tmp_path / "archives")
    out, interpreted = interpret_archive(bundle, tmp_path / "work", profile_for(target), run / "observations.json")
    assert interpreted["human_observations"] == "corroborated_on_this_snapshot"
    assert interpreted["human_observation_derivation"] == "rebound_unchanged_rows"
    assert interpreted["outcomes"]["interpreted"] == 5  # 4 original shape rows plus the new outgoing text
    assert ledger(out)[100]["evidence_basis"] == "corroborated_shape_rule"
    assert ledger(out)[1]["evidence_basis"] == ledger(out)[2]["evidence_basis"] == "human_observed_sample"


def test_direct_observations_report_direct_derivation(source, tmp_path):
    bundle, _ = create_archive(source, tmp_path / "archives")
    _, report = interpret_archive(bundle, tmp_path / "work", profile_for(source), observe(source, tmp_path, MATCHING))
    assert report["human_observation_derivation"] == "direct"


@pytest.mark.parametrize("edit", [
    "UPDATE message SET text_data=text_data||'x' WHERE _id=1",
    "UPDATE message SET timestamp=timestamp+1 WHERE _id=2",
    "UPDATE message_details SET author_device_jid=2 WHERE message_row_id=2",
    "INSERT INTO receipt_user VALUES (2, 9)",
    "DELETE FROM receipt_user WHERE message_row_id=2",
    "UPDATE chat SET jid_row_id=jid_row_id WHERE _id=1",
    "UPDATE jid SET user='changed' WHERE _id=1",
])
def test_any_change_to_an_observed_row_or_its_context_refuses(source, tmp_path, edit):
    evidence = observe(source, tmp_path, MATCHING)
    target = later(source, tmp_path, edit)
    if edit.startswith("UPDATE chat SET jid_row_id=jid_row_id"):
        # A no-op update leaves the row identical, so it must still rebind.
        rebind_observations(source, evidence, target, tmp_path / "work")
        return
    with pytest.raises(MigrationError, match="changed"):
        rebind_observations(source, evidence, target, tmp_path / "work")
    assert runs(tmp_path / "work") == []


def test_unrelated_changes_elsewhere_do_not_block(source, tmp_path):
    evidence = observe(source, tmp_path, MATCHING)
    target = later(source, tmp_path, "UPDATE message SET text_data='other' WHERE _id=9",
                   "INSERT INTO message_details VALUES (9, 1)", "UPDATE jid SET user='x' WHERE _id=7")
    _, report = rebind_observations(source, evidence, target, tmp_path / "work")
    assert report["status_on_target"] == "corroborated_on_this_snapshot"


def test_schema_change_same_snapshot_and_deleted_row_refuse(source, tmp_path):
    evidence = observe(source, tmp_path, MATCHING)
    with pytest.raises(MigrationError, match="different schemas"):
        rebind_observations(source, evidence, later(source, tmp_path, "CREATE TABLE extra (x)"), tmp_path / "work")
    with pytest.raises(MigrationError, match="same snapshot"):
        rebind_observations(source, evidence, source, tmp_path / "work")
    (tmp_path / "later.sqlite").unlink()
    with pytest.raises(MigrationError, match="missing"):
        rebind_observations(source, evidence, later(source, tmp_path, "DELETE FROM message WHERE _id=1"), tmp_path / "work")
    assert runs(tmp_path / "work") == []


def test_prior_must_be_the_observed_snapshot(source, tmp_path):
    evidence = observe(source, tmp_path, MATCHING)
    other = later(source, tmp_path)
    with pytest.raises(MigrationError, match="different source"):
        rebind_observations(other, evidence, other, tmp_path / "work")


def test_rebound_file_cannot_be_rebound_again_or_have_provenance_edited(source, tmp_path):
    evidence = observe(source, tmp_path, MATCHING)
    target = later(source, tmp_path)
    run, _ = rebind_observations(source, evidence, target, tmp_path / "work")
    with pytest.raises(MigrationError, match="original human observation"):
        rebind_observations(target, run / "observations.json", source, tmp_path / "work")
    path = run / "observations.json"
    # Wrong row count, an invented method, or an "origin" that is the target itself are all rejected.
    for change in ({"rows_rechecked": 5}, {"method": "invented"},
                   {"input_sha256": json.loads(path.read_text())["input_sha256"]}):
        data = json.loads(path.read_text())
        data["derived_from"].update(change)
        tampered = tmp_path / "tampered.json"
        tampered.unlink(missing_ok=True)
        fd = os.open(tampered, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        with os.fdopen(fd, "w") as file:
            json.dump(data, file)
        with pytest.raises(MigrationError):
            audit_semantics(target, tampered)


def test_target_eligibility_still_applies_after_rebinding(source, tmp_path):
    # A new message with the same text in the same minute makes the sample ambiguous on the target.
    evidence = observe(source, tmp_path, MATCHING)
    target = later(source, tmp_path,
                   f"INSERT INTO message VALUES (101,1,0,0,'{PRIVATE}k101',1700000060000,0,'{PRIVATE}_1')")
    with pytest.raises(MigrationError):
        rebind_observations(source, evidence, target, tmp_path / "work")
    assert runs(tmp_path / "work") == []


def test_cli_prints_counts_only(source, tmp_path, capsys):
    evidence = observe(source, tmp_path, MATCHING)
    target = later(source, tmp_path)
    work = tmp_path / "work"
    assert main(["rebind-observations", str(source), str(evidence), str(target), "--work-dir", str(work)]) == 0
    out = capsys.readouterr().out
    assert "Rebound 2 observation(s)" in out and PRIVATE not in out
    assert main(["rebind-observations", str(source), str(evidence), str(source), "--work-dir", str(work)]) == 1
    assert PRIVATE not in capsys.readouterr().err
    assert len(runs(work)) == 1
