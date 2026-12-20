"""Versioned source-bound structural evidence; never a selectable writer profile."""


def structural_profile(report):
    return {
        'profile_id': 'ios-native-structure-v1', 'profile_version': 1,
        'scope': 'single_local_reference_observations', 'compatible_writer_profile': False,
        'binding': {key: report[key] for key in ('input_sha256', 'schema_fingerprint_sha256', 'device_role')},
        'binding_authority': 'reference_hashes_only_not_device_or_account_proof',
        'role_verified': False, 'exact_installed_build_verified': False,
        'observations': {
            'fields': report['field_patterns']['state'],
            'message_field_context': report['field_patterns']['message_cells']['state'],
            'timestamp_fields_observed': sum(value['state'] != 'unavailable' for value in report['timestamp_patterns']['fields'].values()),
            'ordering': report['ordering_patterns']['state']},
        'unverified_rules': ['required_attributes', 'timestamp_epoch_and_unit', 'message_type_and_sender',
                             'sort_and_tie_order', 'last_message_selection', 'identity_equivalence',
                             'primary_active_account', 'coredata_allocation', 'same_android_account'],
        'eligible_for_conversion': False, 'eligible_for_restore': False,
        'automatic_promotion_supported': False}
