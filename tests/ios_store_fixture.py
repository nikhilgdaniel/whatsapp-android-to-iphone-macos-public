"""Generated iOS ChatStorage store with the observed WhatsApp 26.40 message/session layout. No real data."""
from __future__ import annotations

import base64
from pathlib import Path
import sqlite3

from wamigrate.conversion.text_v0 import MESSAGE_COLUMNS, SESSION_COLUMNS

OWN_METADATA = base64.b64encode(b"\x1a\x03\x32\x01\x41\x20\x00").decode()   # {3: {6: b"A"}, 4: 0}
LATE = 800_000_000.0   # Cocoa seconds; later than the Android fixture timestamps


def build(path: Path, sessions: dict[int, str], *, messages_per_session: int = 2, extra_sql: tuple = (),
          own_metadata: str | None = OWN_METADATA) -> Path:
    db = sqlite3.connect(path)
    try:
        db.execute("PRAGMA journal_mode=WAL")
        db.execute(f"CREATE TABLE ZWAMESSAGE ({', '.join(c + (' INTEGER PRIMARY KEY' if c == 'Z_PK' else '') for c in MESSAGE_COLUMNS)})")
        db.execute(f"CREATE TABLE ZWACHATSESSION ({', '.join(c + (' INTEGER PRIMARY KEY' if c == 'Z_PK' else '') for c in SESSION_COLUMNS)})")
        db.executescript("""
            CREATE TABLE Z_PRIMARYKEY (Z_ENT INTEGER PRIMARY KEY, Z_NAME VARCHAR, Z_SUPER INTEGER, Z_MAX INTEGER);
            CREATE TABLE Z_METADATA (Z_VERSION INTEGER PRIMARY KEY, Z_UUID VARCHAR(255), Z_PLIST BLOB);
            CREATE TABLE ZWAMEDIAITEM (Z_PK INTEGER PRIMARY KEY, Z_ENT INTEGER, Z_OPT INTEGER, ZMESSAGE INTEGER, ZMEDIALOCALPATH VARCHAR);
            CREATE INDEX Z_WAMessage_bySortIndex ON ZWAMESSAGE (ZSORT);
            CREATE INDEX Z_WAMessage_byStanzaIDIndex ON ZWAMESSAGE (ZSTANZAID);
            INSERT INTO Z_METADATA VALUES (1, 'SYNTHETIC-UUID', x'00');
            INSERT INTO ZWAMEDIAITEM VALUES (1, 8, 1, NULL, 'Media/synthetic.jpg');
        """)
        pk = 0
        for session, jid in sessions.items():
            for n in range(messages_per_session):
                pk += 1
                row = dict.fromkeys(MESSAGE_COLUMNS)
                outgoing = n % 2 == 1
                row.update({"Z_PK": pk, "Z_ENT": 9, "Z_OPT": 2, "ZDOCID": pk, "ZFLAGS": 16777216, "ZGROUPEVENTTYPE": 2,
                            "ZISFROMME": int(outgoing), "ZMESSAGESTATUS": 8, "ZMESSAGETYPE": 0, "ZSORT": n + 1,
                            "ZCHATSESSION": session, "ZMESSAGEDATE": LATE + pk, "ZSTANZAID": f"NATIVE{pk}",
                            "ZTEXT": f"native {pk}", "ZFROMJID": None if outgoing else jid, "ZTOJID": jid if outgoing else None,
                            "ZPUSHNAME": (own_metadata or "IAA=") if outgoing else "IAA=", "ZSPOTLIGHTSTATUS": -32768,
                            "ZDATAITEMVERSION": 3})
                db.execute(f"INSERT INTO ZWAMESSAGE VALUES ({','.join('?' * len(MESSAGE_COLUMNS))})", tuple(row[c] for c in MESSAGE_COLUMNS))
            srow = dict.fromkeys(SESSION_COLUMNS)
            srow.update({"Z_PK": session, "Z_ENT": 4, "Z_OPT": 3, "ZSESSIONTYPE": 0, "ZCONTACTJID": jid, "ZMESSAGECOUNTER": messages_per_session + 1,
                         "ZLASTMESSAGE": pk if messages_per_session else None, "ZLASTMESSAGEDATE": LATE + pk,
                         "ZLASTMESSAGETEXT": "GAA=", "ZUNREADCOUNT": 0, "ZARCHIVED": 0, "ZHIDDEN": 0, "ZREMOVED": 0})
            db.execute(f"INSERT INTO ZWACHATSESSION VALUES ({','.join('?' * len(SESSION_COLUMNS))})", tuple(srow[c] for c in SESSION_COLUMNS))
        db.executemany("INSERT INTO Z_PRIMARYKEY VALUES (?,?,?,?)",
                       [(4, "WAChatSession", 0, max(sessions) if sessions else 0), (8, "WAMediaItem", 0, 1), (9, "WAMessage", 0, pk + 5)])
        for statement in extra_sql:
            db.execute(statement)
        db.commit()
        db.execute("PRAGMA wal_checkpoint(TRUNCATE)")
    finally:
        db.close()
    return path
