# Companion LID and group-context observations (0.0.13)

This extends [the reference-only observer](IOS_RESEARCH.md). It is research on the existing companion capture, not a primary-device identity resolver, sender map or migration candidate. The real Android history remains unextracted; the 121-row Android test snapshot is not a proven same-account pair with this iPhone.

```sh
wamigrate ios-inspect work/CHAT-REFERENCE/ChatStorage.reference.sqlite \
  --lid-database work/LID-REFERENCE/LID.reference.sqlite --device-role companion
```

The optional LID input is a separate local reference; the command does not extract it, contact a phone or select an active account. Our native preparation discovered the root sibling through the saved regular-domain manifest, checked the manifest against the historical catalog, refused nonempty sidecar entries and matched payload/copy hashes to that catalog. The old catalog/binding and all backups remain unchanged. Both input provenance bindings remain private.

Report schema **2** adds `group_context`, `lid_reference` and `identity_reference_coverage`. Both stores use the shared frozen read-only inspector. The LID source is checked again after ChatStorage analysis; changes reject the combined report. Identical/hardlinked inputs are rejected. Inputs being readable or having matching values do not prove they came from the same capture/account; `same_capture_verified`, identity meaning, primary baseline and readiness flags remain false. The local preparation's provenance is a separate piece of evidence, not inferred by the command.

## Explicit field observations, not name matching

The LID reader requires exactly one ordinary table containing the observed fields `Z_PK`, `Z_ENT`, `ZIDENTIFIER`, `ZPHONENUMBER`. Its arbitrary table name never reaches the report. A view cannot substitute; missing or multiple matching shapes remain unavailable/ambiguous, even if one table is larger or empty. This field profile was independently observed on the local 26.40.77 companion store; a similar field name is not proof of semantics on another build.

The bounded profile recognizes a decimal-text identifier ending in `@lid` and a separate decimal-text phone field. It preserves leading zeros and namespaces; it does not coerce integers, remove a plus sign, normalize Unicode digits, strip arbitrary JID domains, or guess from contact/push names. A phone JID representation is a candidate constructed only from that explicit field shape. NULL and unfamiliar fields remain separate observations. At most 100,000 pair-table rows and 1,000,000 reference rows per coverage field are inspected; each frozen database has its own time/input-size limits.

Candidate topology counts repeated pairs, a LID with multiple phones and a phone with multiple LIDs. A candidate qualifies for the strict one-to-one bucket only when both degrees are one. This is bookkeeping, **not verified identity equivalence**. Multiple LIDs for a phone could reflect historical or other legitimate state; their meaning has not been established. No row is removed from an input and no automatic merge is performed.

## Native LID observations

LID reference integrity passed; its 8 ordinary tables are retained in the private schema report. The selected pair shape contains:

| Observation | Rows / candidates |
| --- | --- |
| Total identifier/phone rows | 11,378 |
| Phone NULL / explicit pair rows | 6,814 / 4,564 |
| Distinct pair candidates / repeated pair rows | 4,564 / 0 |
| LIDs with several phones | 0 |
| Phones with several LIDs | 42 |
| Strict one-to-one pair candidates | 4,471 |
| Unrecognized LID / non-NULL phone field shapes | 0 / 0 |

Literal coverage in ChatStorage, without resolving identities:

| Reference field | Candidate observations |
| --- | --- |
| Session contact JID, 782 rows | 274 LID single-pair; 5 LID conflicting; 212 phone single-pair; 4 phone conflicting; 1 phone not found; 286 other/missing |
| Member JID, 11,923 rows | 4,997 LID single-pair; 35 LID conflicting; 6,657 known LIDs without phones; 234 phone single-pair |

These numbers are not migrated users, verified numbers, current members, or a complete address book. In particular, thousands of group-member references cannot be assigned a phone number from this observed table.

## Group context and sender ambiguity

Group-context selection here means a message's session contact identifier has a `g.us` namespace. Namespace/relationship semantics and message-type/direction code meanings are unverified. EXISTS-based checks count each message once, report duplicate member targets and separate NULL/zero/negative/noninteger/unresolved/wrong-session references.

| Native observation | Rows |
| --- | --- |
| Messages in candidate group-namespace sessions | 6,280 |
| Positive member link resolving within the same session | 5,165 |
| NULL member link | 1,115 |
| Zero/negative/noninteger/unresolved/wrong-session member links | 0 each |
| Positive member links with duplicate targets / resolved links in other contexts | 0 / 0 |
| From JID equals session contact / linked member | 5,361 / 138 |
| To JID equals session contact / linked member | 780 / 0 |
| Raw direction code 0 / 1 | 5,500 / 780 |
| NULL-member rows within raw code 0 / 1 | 335 / 780 |

A sender cannot be obtained universally from the From JID: in this snapshot it sometimes matches the group contact and sometimes the linked member. The group member link remains a candidate sender relationship until UI/controlled examples corroborate it. NULL must not be replaced with zero or a guessed participant. Do not infer self from message frequency. The 1,115 NULL-member rows span several raw message-type codes; the report preserves their aggregate histogram without assigning meanings. Marginal type/direction counts cannot establish their joint semantics.

No current/removed/admin member-state meaning, historical sender UI, primary-role invariants or Android group conversion has been validated. There are no controlled Android group rows in the test source. These companion observations must not promote any group feature to supported.

## Validation and next evidence

Eighteen new generated cases cover pair ambiguity, duplicates, leading zeros, malformed fields, missing/view/multiple shapes, coverage partitions, source changes between frozen reads, input aliases, bounds, group sentinels/cross-session/duplicate targets, mixed From-JID patterns and unavailable fields. Full suite: **338 passed**; installed 0.0.13 ran on both unchanged hash-bound references. These test fixtures are never production iOS schemas.

Next safe research: Core Data entity/hierarchy/allocation diagnostics and type/direction/context bookkeeping. Before assigning sender or member-state meanings, obtain controlled examples and human evidence through a private review procedure. Primary-mode and device recovery tests still require a separate test iPhone. No restore, registration, account promotion, production Android extraction or new backup is authorized by this document.
