"""Generated structural fixtures only; no real WhatsApp records or identities."""
import hashlib
import json
import sqlite3
from pathlib import Path

import pytest

from wamigrate.cli import main
from wamigrate.database.inspect import Inspector, inspect_database
from wamigrate.local import MigrationError

SECRET = "SYNTHETIC_PRIVATE_VALUE_MUST_NOT_ESCAPE"


@pytest.fixture
def database(tmp_path):
    path = tmp_path / "source.sqlite"
    with sqlite3.connect(path) as db:
        db.executescript('''
            CREATE TABLE jid (_id INTEGER PRIMARY KEY, user TEXT, server TEXT, raw_string TEXT, device INTEGER);
            CREATE TABLE chat (_id INTEGER PRIMARY KEY, jid_row_id INTEGER, archived INTEGER, group_type INTEGER,
                               last_message_row_id INTEGER, display_message_row_id INTEGER);
            CREATE TABLE message (_id INTEGER PRIMARY KEY, chat_row_id INTEGER, sender_jid_row_id INTEGER,
                from_me INTEGER, key_id TEXT, timestamp INTEGER, message_type INTEGER, starred INTEGER, text_data TEXT);
            CREATE TABLE jid_map (lid_row_id INTEGER, jid_row_id INTEGER);
            CREATE TABLE group_participant_user (_id INTEGER PRIMARY KEY, group_jid_row_id INTEGER, user_jid_row_id INTEGER, rank INTEGER, pending INTEGER);
            CREATE TABLE group_past_participant_user (_id INTEGER PRIMARY KEY, group_jid_row_id INTEGER, user_jid_row_id INTEGER);
            CREATE TABLE message_media (message_row_id INTEGER, chat_row_id INTEGER, file_path TEXT, media_caption TEXT);
            CREATE INDEX message_chat_index ON message(chat_row_id);
            CREATE VIEW do_not_execute AS SELECT unknown_function(text_data) FROM message;
            INSERT INTO jid VALUES (1,'synthetic-lid','lid',NULL,0), (2,'synthetic-phone','s.whatsapp.net',NULL,0),
                (3,'synthetic-group','g.us',NULL,0), (4,'unmapped','lid',NULL,1);
            INSERT INTO chat VALUES (1,1,0,0,1,1), (2,3,0,1,3,3), (3,4,1,0,0,0), (4,999,0,0,0,0);
            INSERT INTO jid_map VALUES (1,2);
            INSERT INTO group_participant_user VALUES (1,3,1,1,0), (2,3,4,0,0);
            INSERT INTO group_past_participant_user VALUES (1,3,2);
        ''')
        db.executemany("INSERT INTO message VALUES (?,?,?,?,?,?,?,?,?)", [
            (1,1,None,1,"synthetic-key-1",1700000000000,0,1,SECRET),
            (2,1,0,0,"synthetic-key-2",1700000000001,1,0,SECRET),
            (3,2,1,0,"synthetic-key-3",1700000000002,0,0,SECRET),
            (4,999,999,0,"synthetic-key-4",None,SECRET,None,SECRET)])
        db.execute("INSERT INTO message_media VALUES (2,1,?,?)", (SECRET, SECRET))
        db.execute("INSERT INTO jid VALUES (5,?,?,?,0)", (SECRET, SECRET, SECRET))
        db.execute('CREATE TABLE private_defaults (value TEXT DEFAULT "' + SECRET + '")')
        db.execute('CREATE TRIGGER private_trigger AFTER INSERT ON private_defaults BEGIN SELECT "' + SECRET + '"; END')
    return path


def relation(report, source, column):
    return next(r for r in report["relations"] if r["source"] == source and r["column"] == column)


def test_native_shape_counts_and_no_source_changes(database):
    before = database.read_bytes(), database.stat().st_mtime_ns
    report = inspect_database(database)
    assert report["messages"]["rows"] == 4
    assert report["messages"]["chats_with_messages"] == 2
    assert report["messages"]["chats_without_messages"] == 2
    assert report["groups"]["group_chat_rows"] == report["groups"]["group_message_rows"] == 1
    assert report["groups"]["participant_rows"] == 2
    assert report["input_sha256"] == hashlib.sha256(before[0]).hexdigest()
    assert before == (database.read_bytes(), database.stat().st_mtime_ns)
    assert report["ready_for_restore"] is report["ready_for_normalization"] is False
    assert not any(Path(str(database)+s).exists() for s in ("-wal", "-shm", "-journal"))


def test_no_bodies_keys_paths_default_trigger_literals_or_unknown_domains(database):
    report = inspect_database(database)
    encoded = json.dumps(report)
    for value in (SECRET, "synthetic-key-1", "synthetic-lid", "synthetic-phone", "synthetic-group"):
        assert value not in encoded
    assert report["identities"]["jid_namespaces"]["other"] == 1
    assert report["messages"]["type_codes"]["invalid_rows"] == 1
    assert report["messages"]["type_codes"]["meanings_verified"] is False


def test_protected_columns_are_never_selected(database):
    with sqlite3.connect(database.resolve().as_uri()+"?mode=ro&immutable=1", uri=True) as db:
        # Identity components may be grouped inside SQLite for aggregate counts;
        # bodies, raw JIDs and attachment contents/paths are never read at all.
        protected = {("message", "text_data"), ("jid", "raw_string"),
                     ("message_media", "file_path"), ("message_media", "media_caption")}
        def authorize(action, table, column, *_):
            if action == sqlite3.SQLITE_READ and (table, column) in protected:
                return sqlite3.SQLITE_DENY
            return sqlite3.SQLITE_OK
        db.set_authorizer(authorize)
        assert Inspector(db).run()["messages"]["rows"] == 4


def test_relationship_coverage_does_not_silently_drop_orphans_or_sentinels(database):
    report = inspect_database(database)
    chats = relation(report, "message", "chat_row_id")
    assert chats["source_rows"] == 4 and chats["matched_source_rows"] == 3
    assert chats["unmatched_nonnull_rows"] == 1 and chats["join_extra_rows"] == 0
    sender = relation(report, "message", "sender_jid_row_id")
    assert sender["null_rows"] == sender["zero_rows"] == 1
    assert sender["unmatched_nonnull_rows"] == 2


def test_mapping_direction_conflicts_and_unresolved_lids(database):
    with sqlite3.connect(database) as db:
        db.executescript("INSERT INTO jid_map VALUES (1,5),(4,2),(4,2),(2,1);")
    identities = inspect_database(database)["identities"]
    assert identities["lids_with_multiple_targets"] == 1
    assert identities["targets_with_multiple_lids"] == 1
    assert identities["duplicate_mapping_pair_groups"] == 1
    assert identities["expected_namespace_pair_rows"] == 3
    assert identities["other_or_unresolved_pair_rows"] == 2
    assert identities["lids_without_phone_namespace_target"] == 0


def test_unmapped_lids_remain_explicit(database):
    identities = inspect_database(database)["identities"]
    assert identities["lids_without_phone_namespace_target"] == 1
    assert identities["lid_chats_without_phone_namespace_target"] == 1
    assert identities["nonzero_device_rows"] == 1


def test_duplicate_targets_detect_join_multiplication(tmp_path):
    path = tmp_path / "duplicates.sqlite"
    with sqlite3.connect(path) as db:
        db.executescript('''
            CREATE TABLE jid (_id INTEGER, server TEXT);
            CREATE TABLE chat (_id INTEGER, jid_row_id INTEGER);
            CREATE TABLE message (_id INTEGER, chat_row_id INTEGER);
            INSERT INTO jid VALUES (1,'lid');
            INSERT INTO chat VALUES (1,1),(1,1);
            INSERT INTO message VALUES (1,1);
        ''')
    report = inspect_database(path)
    assert relation(report, "message", "chat_row_id")["join_extra_rows"] == 1
    assert any("multiply" in w for w in report["warnings"])


def test_missing_features_are_unavailable_not_zero(tmp_path):
    path = tmp_path / "unknown.sqlite"
    with sqlite3.connect(path) as db:
        db.execute("CREATE TABLE unfamiliar (value TEXT)")
    report = inspect_database(path)
    assert report["core_profile_present"] is False
    assert report["messages"]["rows"] is None
    assert report["groups"]["participant_rows"] is None
    assert "message:message_type" in report["unavailable_features"]


def test_fingerprint_stable_across_rows_changes_with_schema(database):
    before = inspect_database(database)["schema"]["fingerprint_sha256"]
    with sqlite3.connect(database) as db:
        db.execute("DELETE FROM message")
    assert inspect_database(database)["schema"]["fingerprint_sha256"] == before
    with sqlite3.connect(database) as db:
        db.execute("ALTER TABLE message ADD COLUMN future_property INTEGER")
    assert inspect_database(database)["schema"]["fingerprint_sha256"] != before


def test_numeric_histogram_is_bounded_and_accounts_for_all_rows(database):
    with sqlite3.connect(database) as db:
        db.executemany("INSERT INTO message (_id,message_type) VALUES (?,?)", [(i+10, i) for i in range(130)])
    histogram = inspect_database(database)["messages"]["type_codes"]
    assert len(histogram["codes"]) == 100
    assert histogram["omitted_integer_rows"] == 30
    assert sum(r["rows"] for r in histogram["codes"]) + histogram["omitted_integer_rows"] + histogram["null_rows"] + histogram["invalid_rows"] == 134


@pytest.mark.parametrize("suffix", ["-wal", "-shm", "-journal"])
def test_rejects_even_empty_sidecars(database, suffix):
    Path(str(database)+suffix).touch()
    with pytest.raises(MigrationError, match="standalone"):
        inspect_database(database)


def test_symlink_non_sqlite_and_size_limit(database, tmp_path):
    link = tmp_path / "link.sqlite"
    link.symlink_to(database)
    with pytest.raises(OSError):
        inspect_database(link)
    with pytest.raises(MigrationError, match="size limit"):
        inspect_database(database, max_input_bytes=100)
    path = tmp_path / "junk"
    path.write_bytes(b"x"*1000)
    with pytest.raises(MigrationError, match="not SQLite"):
        inspect_database(path)


def test_changed_source_discards_report_and_temp_snapshot(database, monkeypatch, tmp_path):
    original = Inspector.run
    import wamigrate.database.inspect as module
    original_temporary = module.tempfile.TemporaryDirectory
    monkeypatch.setattr(module.tempfile, "TemporaryDirectory", lambda **kw: original_temporary(dir=tmp_path, **kw))
    def mutate(self):
        report = original(self)
        with database.open("ab") as output:
            output.write(b"changed")
        return report
    monkeypatch.setattr(Inspector, "run", mutate)
    with pytest.raises(MigrationError, match="changed"):
        inspect_database(database)
    assert not list(tmp_path.glob("wamigrate-inspect-*"))


def test_foreign_key_violations_are_reported_without_row_values(database):
    with sqlite3.connect(database) as db:
        db.executescript("CREATE TABLE broken (ref INTEGER REFERENCES jid(_id)); INSERT INTO broken VALUES (999);")
    report = inspect_database(database)
    assert report["foreign_key_violations"] == 1
    assert report["ready_for_normalization"] is False


def test_quoted_metadata_and_virtual_tables(database):
    with sqlite3.connect(database) as db:
        db.execute('CREATE TABLE "odd""table" ("odd""column" INTEGER)')
        db.execute("CREATE VIRTUAL TABLE synthetic_search USING fts5(body)")
        db.execute("INSERT INTO synthetic_search VALUES (?)", (SECRET,))
    report = inspect_database(database)
    assert any(t["name"] == 'odd"table' for t in report["schema"]["tables"])
    assert report["schema"]["excluded_table_counts"]["virtual"] == 1
    assert not any(t["name"].startswith("synthetic_search") for t in report["schema"]["tables"])
    assert SECRET not in json.dumps(report)


def test_timeout_and_catalog_limit_leave_no_success(database, monkeypatch):
    with pytest.raises(MigrationError, match="limits"):
        inspect_database(database, timeout_seconds=1e-20)
    import wamigrate.database.inspect as module
    monkeypatch.setattr(module, "MAX_OBJECTS", 1)
    with pytest.raises(MigrationError, match="object limit"):
        inspect_database(database)


def test_low_disk_stops_before_snapshot(database, monkeypatch):
    import wamigrate.database.inspect as module
    from collections import namedtuple
    monkeypatch.setattr(module.shutil, "disk_usage", lambda p: namedtuple("Space", "free")(1))
    with pytest.raises(MigrationError, match="space"):
        inspect_database(database)


def test_metadata_size_and_column_limits(database, monkeypatch):
    import wamigrate.database.inspect as module
    monkeypatch.setattr(module, "MAX_SCHEMA_BYTES", 20)
    with pytest.raises(MigrationError, match="metadata size"):
        inspect_database(database)
    monkeypatch.setattr(module, "MAX_SCHEMA_BYTES", 8 * 1024 ** 2)
    monkeypatch.setattr(module, "MAX_COLUMNS", 1)
    with pytest.raises(MigrationError, match="column limit"):
        inspect_database(database)


def test_companion_cross_counts_use_exists_not_multiplying_messages(database):
    with sqlite3.connect(database) as db:
        db.execute("INSERT INTO message_media VALUES (2,1,?,?)", (SECRET, SECRET))
        db.execute("INSERT INTO message_media VALUES (999,1,?,?)", (SECRET, SECRET))
    report = inspect_database(database)
    companion = next(r for r in report["message_companions"] if r["table"] == "message_media")
    assert companion["rows"] == 3
    assert companion["message_link"]["matched_source_rows"] == 2
    assert companion["message_link"]["unmatched_nonnull_rows"] == 1
    assert companion["linked_message_type_codes"]["codes"] == [{"code": 1, "rows": 1}]


def test_device_variants_are_counted_without_identity_collapse(database):
    with sqlite3.connect(database) as db:
        db.execute("INSERT INTO jid VALUES (6,'synthetic-lid','lid',NULL,2)")
        db.execute("UPDATE message SET sender_jid_row_id=4 WHERE _id=3")
    identities = inspect_database(database)["identities"]
    assert identities["namespace_user_groups_with_multiple_device_values"] == 1
    assert identities["messages_with_unmapped_lid_sender"] == 1
    assert identities["jid_rows"] == 6


def test_cli_private_report_and_no_phone_calls(database, tmp_path, capsys, monkeypatch):
    import subprocess
    monkeypatch.setattr(subprocess, "run", lambda *a, **k: pytest.fail("inspect must not contact a phone"))
    work = tmp_path / "work"
    assert main(["inspect", str(database), "--work-dir", str(work), "--json"]) == 0
    result = json.loads(capsys.readouterr().out)
    report_path = Path(result["report_path"])
    assert report_path.stat().st_mode & 0o777 == 0o600
    assert report_path.parent.stat().st_mode & 0o777 == 0o700
    assert result["report"] == json.loads(report_path.read_text())
    assert SECRET not in report_path.read_text()


def test_cli_failure_no_report_or_raw_error(database, tmp_path, capsys, monkeypatch):
    import wamigrate.cli as cli
    def fail(*args):
        raise OSError(SECRET)
    monkeypatch.setattr(cli, "write_report", fail)
    work = tmp_path / "work"
    assert main(["inspect", str(database), "--work-dir", str(work)]) == 2
    assert SECRET not in capsys.readouterr().err
    assert not list(work.iterdir())
