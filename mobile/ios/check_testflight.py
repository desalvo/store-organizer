"""Synthetic archives, GitHub responses and Xcode process. No network or real signing."""
import base64
import hashlib
from pathlib import Path
import plistlib
import subprocess
import tempfile
import unittest
import zipfile

from apple_gate import BASE, ENVIRONMENT, OWNER, REPO, ready
from testflight import check_archive, credentials, number, settings, unpack, upload
from verify_app import BUNDLE, verify

HERE = Path(__file__).parent.resolve()


class GateTests(unittest.TestCase):
    def setUp(self):
        self.context = dict(GITHUB_REPOSITORY=REPO, GITHUB_REF='refs/heads/main',
                            GITHUB_EVENT_NAME='push', GITHUB_SHA='current', GITHUB_RUN_ID='42')
        self.rule = dict(type='required_reviewers', reviewers=[dict(type='User', reviewer=dict(login=OWNER))])
        self.branch = dict(name='main', type='branch')
        self.review = dict(state='approved', user=dict(login=OWNER), environments=[dict(id=12)])
        self.responses = {
            '/git/ref/heads/main': dict(object=dict(sha='current')),
            BASE: dict(name=ENVIRONMENT, id=12, protection_rules=[self.rule], deployment_branch_policy={
                'protected_branches': False, 'custom_branch_policies': True}),
            BASE + '/deployment-branch-policies': dict(total_count=1, branch_policies=[self.branch]),
            '/actions/runs/42/approvals': [self.review],
        }

    def allowed(self):
        return ready(self.context, True, self.responses.__getitem__)

    def test_require_exact_approved_environment(self):
        self.assertTrue(self.allowed())
        self.context['GITHUB_EVENT_NAME'] = 'workflow_dispatch'
        self.assertTrue(self.allowed())
        self.review['environments'][0]['id'] += 1
        self.assertFalse(self.allowed())

    def test_reject_untrusted_triggers(self):
        for key, value in [('GITHUB_REPOSITORY','other/fork'), ('GITHUB_REF','refs/tags/main'),
                           ('GITHUB_REF','refs/heads/feature'), ('GITHUB_EVENT_NAME','pull_request'),
                           ('GITHUB_EVENT_NAME','pull_request_target')]:
            with self.assertRaises(ValueError):
                ready(dict(self.context, **{key:value}), False, self.fail)

    def test_head_moved(self):
        self.context['GITHUB_SHA'] = 'old'
        self.assertFalse(self.allowed())

    def test_no_protections(self):
        self.responses[BASE]['deployment_branch_policy'] = None
        self.assertFalse(self.allowed())

    def test_branch_or_tag(self):
        for name, kind in [('main','tag'), ('*','branch'), ('release','branch')]:
            self.branch.update(name=name,type=kind)
            self.assertFalse(self.allowed())
        self.branch.update(name='main',type='branch')
        self.responses[BASE + '/deployment-branch-policies']['total_count'] = 2
        self.assertFalse(self.allowed())

    def test_no_alternate_reviewers(self):
        self.rule['reviewers'].append(dict(type='User',reviewer=dict(login='other')))
        self.assertFalse(self.allowed())
        self.rule['reviewers'].clear()
        self.assertFalse(self.allowed())

    def test_approval_is_mandatory(self):
        self.review['user']['login'] = 'other'
        self.assertFalse(self.allowed())
        self.review.update(state='rejected', user=dict(login=OWNER))
        self.assertFalse(self.allowed())
        self.responses['/actions/runs/42/approvals'].clear()
        self.assertFalse(self.allowed())
        self.assertTrue(ready(self.context, False, self.responses.__getitem__))


class ExportTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.archive = self.root / 'StoreOrganizer.xcarchive'
        self.app = self.archive / 'Products/Applications/StoreOrganizer.app'
        self.app.mkdir(parents=True)
        self.info = dict(CFBundleIdentifier=BUNDLE, CFBundleVersion='32.1', CFBundleShortVersionString='0.1.23',
                         CFBundleSupportedPlatforms=['iPhoneOS'], UIDeviceFamily=[1,2], CFBundlePackageType='APPL',
                         DTSDKName='iphoneos27.0', DTXcode='2700', MinimumOSVersion='16.0',
                         ITSAppUsesNonExemptEncryption=False)
        (self.app / 'Info.plist').write_bytes(plistlib.dumps(self.info))
        (self.archive / 'Info.plist').write_bytes(plistlib.dumps(dict(ApplicationProperties=dict(
            self.info, ApplicationPath='Applications/StoreOrganizer.app'))))
        self.manifest = self.app / 'PrivacyInfo.xcprivacy'
        self.manifest.write_bytes((HERE / 'StoreOrganizer/PrivacyInfo.xcprivacy').read_bytes())

    def test_generated_numbers(self):
        self.assertEqual(number('9', '1'), '32.1')
        self.assertEqual(number('9', '2'), '32.2')
        self.assertEqual(number('10', '1'), '33.1')
        for pair in [(0,1),(1,100),(9977,1)]:
            with self.assertRaises(ValueError):
                number(*pair)

    def test_archive(self):
        check_archive(self.archive,'0.1.23','32.1')
        for change in (dict(CFBundleIdentifier='wrong'), dict(UIDeviceFamily=[1]), dict(CFBundleVersion='32.2'),
                       dict(CFBundleShortVersionString='0.1.22'), dict(CFBundleSupportedPlatforms=['iPhoneSimulator'])):
            (self.app / 'Info.plist').write_bytes(plistlib.dumps(dict(self.info, **change)))
            with self.assertRaises(ValueError):
                check_archive(self.archive,'0.1.23','32.1')

    def test_app_store_sdk_floor(self):
        for sdk, xcode in [('iphoneos26.5','2660'), ('iphoneos26.5','2710'), ('iphoneos27.0','2660'),
                           ('iphonesimulator27.1','2710'), ('iphoneos27bad','2710'), ('','2710'),
                           ('iphoneos27.1',''), ('iphoneos27.1','bad')]:
            with self.subTest(sdk=sdk, xcode=xcode):
                info = dict(self.info, DTSDKName=sdk, DTXcode=xcode)
                (self.app / 'Info.plist').write_bytes(plistlib.dumps(info))
                with self.assertRaisesRegex(ValueError, 'ITMS-90725'):
                    check_archive(self.archive,'0.1.23','32.1')
        for sdk, xcode in [('iphoneos27.0','2700'), ('iphoneos27.2','2720'), ('iphoneos28.0','2800')]:
            info = dict(self.info, DTSDKName=sdk, DTXcode=xcode)
            (self.app / 'Info.plist').write_bytes(plistlib.dumps(info))
            check_archive(self.archive,'0.1.23','32.1')

    def test_export_compliance_flag(self):
        key = 'ITSAppUsesNonExemptEncryption'
        source = plistlib.loads((HERE / 'StoreOrganizer/Info.plist').read_bytes())
        self.assertIs(source.get(key), False)
        for value in (None, True, 'NO', 0):
            with self.subTest(value=value):
                info = dict(self.info)
                if value is None:
                    del info[key]
                else:
                    info[key] = value
                (self.app / 'Info.plist').write_bytes(plistlib.dumps(info))
                with self.assertRaisesRegex(ValueError, 'export compliance'):
                    check_archive(self.archive,'0.1.23','32.1')

    def test_privacy(self):
        self.manifest.write_bytes(self.manifest.read_bytes().replace(b'CA92.1',b'CA92.9'))
        with self.assertRaises(ValueError):
            verify(self.app)
        self.manifest.unlink()
        with self.assertRaises(FileNotFoundError):
            verify(self.app)

    def test_changed_artifact_and_escape(self):
        bundle = self.root / 'candidate.zip'
        with zipfile.ZipFile(bundle,'w') as stream:
            stream.writestr('StoreOrganizer.xcarchive/../escape','x')
        for digest in ('wrong', hashlib.sha256(bundle.read_bytes()).hexdigest()):
            with self.assertRaises(ValueError):
                unpack(bundle,digest,self.root)

    def test_credential_input(self):
        data = b'-----BEGIN PRIVATE KEY-----\nZml4dHVyZQ==\n-----END PRIVATE KEY-----\n'
        env = dict(ASC_PRIVATE_KEY_BASE64=base64.encodebytes(data).decode(), APPLE_TEAM_ID='A'*10,
                   ASC_KEY_ID='B'*10, ASC_ISSUER_ID='11111111-2222-3333-4444-555555555555')
        for field in env:
            with self.assertRaises(ValueError):
                credentials(dict(env, **{field:'!'}))
        self.assertEqual(credentials(env)[3],data)
        self.assertNotIn('ASC_PRIVATE_KEY_BASE64',env)

    def test_internal_upload_and_cleanup(self):
        for code in (0, 1):
            def fake(command, **kwargs):
                key=Path(command[command.index('-authenticationKeyPath')+1])
                self.assertEqual(key.stat().st_mode & 0o777, 0o600)
                self.assertEqual(key.read_bytes(),b'synthetic')
                self.assertNotIn('ASC_PRIVATE_KEY_BASE64',kwargs['env'])
                self.assertNotIn(b'synthetic',command)
                self.assertIn('-allowProvisioningUpdates',command)
                config=plistlib.loads((self.root / 'ExportOptions.plist').read_bytes())
                self.assertEqual(config,settings('T'))
                self.assertIs(config['testFlightInternalTestingOnly'], True)
                self.assertFalse(config['manageAppVersionAndBuildNumber'])
                self.assertEqual(config['destination'],'upload')
                self.assertEqual(config['signingStyle'],'automatic')
                return subprocess.CompletedProcess(command, code, b'synthetic')
            args=(self.archive, self.root, ('T','K','I',b'synthetic'), fake)
            if code:
                with self.assertRaises(ValueError) as error:
                    upload(*args)
                self.assertNotIn('synthetic',str(error.exception))
            else:
                upload(*args)
            self.assertEqual(list(self.root.glob('*.p8')),[])


if __name__ == '__main__':
    unittest.main()
