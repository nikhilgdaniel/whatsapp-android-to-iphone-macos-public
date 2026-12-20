# Native iOS structural evidence profile v1

Implemented in 0.0.15 inside `ios-inspect` report schema 4 as `structural_evidence_profile`. Profile ID: `ios-native-structure-v1`, profile version 1. This is an observation receipt, not a schema adapter or selectable conversion profile. No separate profile-loading/promotion or writer command is implemented.

## Binding and authority

The receipt binds the exact input SHA-256, schema fingerprint SHA-256 and caller-declared reference role. Changed bytes produce a changed source binding; a schema change also changes the schema fingerprint. A matching fingerprint does not prove identical semantics. An unchanged hash cannot establish account ownership or current device/app state. Tool version remains in the enclosing report; the actual captured build and provenance are recorded privately and summarized in research documents, not guessed from the database.

The profile summarizes whether fixed-field/context/order observations were available and how many allowlisted timestamp fields existed. An available section can contain inconsistent or ambiguous findings; availability is not a passing invariant or readiness gate. The enclosing report retains full aggregate findings and all existing source/role/safety limitations.

## Explicitly unverified rules

- Required attributes and defaults.
- Timestamp epoch/unit, message-type and sender meanings.
- Sort key, tie order, gap handling and last-message selection.
- Identity equivalence, verified primary/active account and same Android account.
- Core Data key allocation.

`compatible_writer_profile`, `role_verified`, `exact_installed_build_verified`, `eligible_for_conversion`, `eligible_for_restore` and `automatic_promotion_supported` are always false. A caller choosing `--device-role primary` changes only the declaration and bound label. It cannot change any of those flags. Generated fixtures cannot promote them either.

The receipt never accepts arbitrary observations as semantic evidence. Future verified semantic rules need a new explicit profile/contract, exact-build native/UI evidence, incompatibility handling and their own tests. Do not modify this receipt to turn a historical reference into a primary baseline or reuse it after source mutation.

## Current limits and next contract work

[IOS_FIELD_ORDERING](IOS_FIELD_ORDERING.md) records companion-only timestamp/null/order observations. [CONVERSION_CONTRACT v1](CONVERSION_CONTRACT.md) still has open CC02–CC12 requirements; CC01 applies only to the disposable Android archive. The companion-mode reference phone and unrelated test Android are not a bound migration pair. Full safety/recovery, actual conversion, primary baseline, same-account checks and disposable-device acceptance are unresolved.

Parent/media topology is now independently observed in the enclosing report schema 5; the v1 receipt itself is unchanged. See [IOS_TOPOLOGY](IOS_TOPOLOGY.md). Native semantic acceptance still needs the [controlled hardware/corpus sequence](CONTROLLED_DEVICE_PLAN.md); those cases are prepared, not executed. Keep original sources and all failed attempts; use the new local reference noted in the private inventory after the preserved sidecar incident.
