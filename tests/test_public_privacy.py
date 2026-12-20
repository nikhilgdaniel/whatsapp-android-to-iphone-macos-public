"""Generated privacy examples only; no private identities or credentials."""
import contextlib
import importlib.util
import io
import json
from pathlib import Path
import subprocess
import tempfile
import unittest

SCRIPT = Path(__file__).resolve().parents[1]/'scripts/check_public_privacy.py'
SPEC = importlib.util.spec_from_file_location('public_privacy',SCRIPT)
privacy = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(privacy)


class PrivacyChecks(unittest.TestCase):
    def test_reserved_device_identifiers_are_explicitly_synthetic(self):
        self.assertEqual(privacy.inspect_text('00000000-0000000000000001'),[])

    def test_device_shaped_identifier_is_flagged_without_value(self):
        ident='00008150-'+'A1B2C3D4E5F60123'
        result=privacy.inspect_text(ident)
        self.assertEqual(result,[{'rule':'device_identifier','line':1}])
        self.assertNotIn(ident,json.dumps(result))

    def test_personal_path_is_flagged_but_documentation_placeholder_is_not(self):
        path='/Users/'+'PRIVATE_PERSON'+'/Documents/example'
        self.assertEqual(privacy.inspect_text(path)[0]['rule'],'personal_home_path')
        self.assertEqual(privacy.inspect_text('/Users/USER/project'),[])

    def test_email_values_do_not_escape_findings(self):
        address='owner'+'@'+'mailbox'+'.com'
        result=privacy.inspect_text(address)
        self.assertEqual(result[0]['rule'],'email_address')
        self.assertNotIn(address,json.dumps(result))

    def test_reserved_emails_and_namespaces_are_allowed(self):
        for value in ('test@example.com','person@example.invalid','peer@s.whatsapp.net',
                      'person@users.noreply.github.com','git@github.com'):
            self.assertEqual(privacy.inspect_text(value),[])

    def test_escaped_source_decorators_are_not_emails(self):
        self.assertEqual(privacy.inspect_text(r'\n@pytest.mark.parametrize'),[])
        self.assertEqual(privacy.inspect_text(r'\n+@pytest.mark.parametrize'),[])

    def test_addresses_inside_escaped_source_are_still_detected(self):
        address='owner'+'@'+'mailbox'+'.com'
        self.assertEqual(privacy.inspect_text(r'\n'+address)[0]['rule'],'email_address')

    def test_numeric_jids_are_not_confused_with_timestamps(self):
        ident='1202'+'5550101'+'@s.whatsapp.net'
        self.assertEqual(privacy.inspect_text(ident)[0]['rule'],'phone_identity')
        self.assertEqual(privacy.inspect_text('1700000000000'),[])

    def test_private_artifact_paths_are_rejected(self):
        for name in ('work/report.json','backups/source','capture.sqlite','source.crypt15',
                     '.env.production','observations.json','migration-report.json','secret.key'):
            self.assertEqual(privacy.inspect_path(name),['private_artifact_path'])

    def test_schema_fingerprints_are_not_treated_as_secret_keys(self):
        self.assertEqual(privacy.inspect_text('schema_sha256 = "'+'a'*64+'"'),[])

    def test_unknown_non_git_directory_returns_sanitized_failure(self):
        with tempfile.TemporaryDirectory() as directory,contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(privacy.main(['--repo',directory]),2)
            self.assertNotIn(directory,output.getvalue())

    def make_repo(self,root):
        self.run_git(root,'init','-q')
        self.run_git(root,'config','user.name','Synthetic Maintainer')
        self.run_git(root,'config','user.email','10000000+synthetic@users.noreply.github.com')

    def run_git(self,root,*args):
        return subprocess.check_output(['git','-c','core.hooksPath=/dev/null',
                                        '-c','commit.gpgsign=false',*args],cwd=root,stderr=subprocess.DEVNULL)

    def commit(self,root):
        self.run_git(root,'add','.')
        self.run_git(root,'commit','-qm','Generated fixture')

    def test_untracked_files_are_out_of_scope_until_staged(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);self.make_repo(root)
            (root/'example.txt').write_text('owner'+'@'+'mailbox'+'.com')
            self.assertEqual(privacy.scan_current(root),[])
            self.run_git(root,'add','example.txt')
            self.assertEqual(privacy.scan_current(root)[0]['rule'],'email_address')

    def test_clean_export_history_has_no_findings(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);self.make_repo(root)
            (root/'README.md').write_text('Generated source only')
            self.commit(root)
            self.assertEqual(privacy.scan_current(root),[])
            self.assertEqual(privacy.scan_history(root),[])

    def test_old_content_and_commit_emails_survive_a_cleanup_commit(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);self.make_repo(root)
            address='owner'+'@'+'mailbox'+'.com'
            self.run_git(root,'config','user.email',address)
            (root/'README.md').write_text(address)
            self.commit(root)
            self.run_git(root,'config','user.email','10000000+synthetic@users.noreply.github.com')
            (root/'README.md').write_text('Sanitized current snapshot')
            self.commit(root)
            self.assertEqual(privacy.scan_current(root),[])
            findings=privacy.scan_history(root)
            self.assertEqual({r['rule'] for r in findings},{'email_address','non_noreply_commit_email'})
            self.assertNotIn(address,json.dumps(findings))

    def test_guidance_does_not_turn_reported_success_into_an_authentication_waiver(self):
        root=SCRIPT.parents[1]
        guidance=json.loads((root/'docs/MIGRATION_GUIDANCE.json').read_text())
        self.assertEqual(guidance['schema_version'],1)
        self.assertIn('Two-step verification',guidance['pre_transfer_step_2']['menu'])
        self.assertFalse(guidance['pre_transfer_step_2']['collect_or_store_credentials'])
        self.assertFalse(guidance['pre_transfer_step_2']['authenticator_app_integration_verified'])
        self.assertTrue(guidance['account_verification']['follow_official_prompts'])
        for key in ('two_step_credential_replaces_registration_code','guaranteed_no_otp','bypass_supported'):
            self.assertFalse(guidance['account_verification'][key])
        self.assertEqual(guidance['reported_outcome']['evidence'],'maintainer_report_only')
        self.assertFalse(guidance['boundaries']['experimental_mac_restore_validated_by_this_report'])


if __name__=='__main__':
    unittest.main()
