"""Export the reviewed CI archive through Xcode cloud signing for internal TestFlight only."""
import base64
import hashlib
import os
from pathlib import Path
import plistlib
import re
import subprocess
import sys
import tempfile
import zipfile

from apple_gate import trusted
from verify_app import verify


def number(run, attempt):
    # The workflow run counter only increases. Rebuilding an archive also bumps its suffix.
    if not (1 <= int(run) <= 9976 and 1 <= int(attempt) <= 99):
        raise ValueError('Run counter outside CFBundleVersion range')
    return f'{23 + int(run)}.{int(attempt)}'


def settings(team):
    return dict(method='app-store-connect', destination='upload', signingStyle='automatic',
                teamID=team, manageAppVersionAndBuildNumber=False, testFlightInternalTestingOnly=True,
                uploadSymbols=True)


def credentials(env):
    team, kid, issuer = (env.get(name, '').strip() for name in ('APPLE_TEAM_ID', 'ASC_KEY_ID', 'ASC_ISSUER_ID'))
    if not all(re.fullmatch('[A-Z0-9]{10}', value) for value in (team, kid)):
        raise ValueError('Set the ten-character APPLE_TEAM_ID and ASC_KEY_ID in apple-testflight')
    if not re.fullmatch(r'[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}', issuer, re.I):
        raise ValueError('Expected the App Store Connect team issuer UUID in ASC_ISSUER_ID')
    try:
        pem = base64.b64decode(''.join(env.pop('ASC_PRIVATE_KEY_BASE64', '').split()), validate=True)
    except ValueError:
        raise ValueError('Check the encoded App Store Connect key') from None
    if not re.fullmatch(rb'-----BEGIN PRIVATE KEY-----\r?\n[A-Za-z0-9+/=\r\n]+\n-----END PRIVATE KEY-----\s*', pem):
        raise ValueError('Expected a Base64-encoded App Store Connect .p8 file')
    return team, kid, issuer, pem


def check_archive(archive, version, build):
    products = archive / 'Products' / 'Applications'
    app = products / 'StoreOrganizer.app'
    if list(products.glob('*.app')) != [app] or any(p.is_symlink() for p in app.rglob('*')):
        raise ValueError('Unexpected archive contents')
    verify(app, version, build)
    properties = plistlib.loads((archive / 'Info.plist').read_bytes())['ApplicationProperties']
    if (properties['ApplicationPath'] != 'Applications/StoreOrganizer.app'
            or properties['CFBundleVersion'] != build or properties['CFBundleShortVersionString'] != version):
        raise ValueError('Archive properties do not match the reviewed product')


def unpack(source, digest, folder):
    if hashlib.sha256(source.read_bytes()).hexdigest() != digest:
        raise ValueError('Archive digest does not match the iOS job')
    # Only the .xcarchive from this run is needed. No build scripts run with the key.
    with zipfile.ZipFile(source) as bundle:
        for entry in bundle.infolist():
            path = Path(entry.filename)
            if (not path.parts or path.parts[0] != 'StoreOrganizer.xcarchive' or '..' in path.parts
                    or (entry.external_attr >> 16) & 0o170000 == 0o120000):
                raise ValueError('Unexpected archive path')
    subprocess.run(['/usr/bin/ditto', '-x', '-k', source, folder], check=True)
    return folder / 'StoreOrganizer.xcarchive'


def upload(archive, folder, auth, run=subprocess.run):
    team, kid, issuer, pem = auth
    options = folder / 'ExportOptions.plist'
    options.write_bytes(plistlib.dumps(settings(team)))
    key = folder / f'AuthKey_{kid}.p8'
    with os.fdopen(os.open(key, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600), 'wb') as stream:
        stream.write(pem)
    try:
        # Never pass the key contents in arguments, subprocess environments or build logs.
        safe_env = {k: os.environ[k] for k in ('HOME','PATH','TMPDIR','LANG','DEVELOPER_DIR') if k in os.environ}
        result = run(['/usr/bin/xcodebuild', '-exportArchive', '-archivePath', archive,
                      '-exportPath', folder / 'export', '-exportOptionsPlist', options,
                      '-allowProvisioningUpdates', '-authenticationKeyPath', key,
                      '-authenticationKeyID', kid, '-authenticationKeyIssuerID', issuer],
                     env=safe_env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=1200)
        if result.returncode:
            hints = [(b'Cloud signing', 'Check cloud distribution permissions for the team key.'),
                     (b'401', 'Verify the issuer and key identifiers and key revocation status.'),
                     (b'provisioning', 'Check the explicit App ID, capabilities and provisioning access.'),
                     (b'ITMS-90189', 'Start a fresh CI run to create a new build number.')]
            hint = next((msg for tag, msg in hints if tag in result.stdout), 'Check App Store Connect and Xcode signing access.')
            raise ValueError(f'Xcode export/upload failed ({result.returncode}). {hint}')
    finally:
        key.unlink(missing_ok=True)


def main():
    if sys.argv[1:] == ['number']:
        print(number(os.environ['GITHUB_RUN_NUMBER'], os.environ['GITHUB_RUN_ATTEMPT']))
        return
    if len(sys.argv) != 4 or sys.argv[1] not in ('verify', 'upload'):
        sys.exit('Usage: testflight.py number | verify ARCHIVE VERSION | upload ZIP VERSION')
    _, mode, source, version = sys.argv
    build = os.environ['IOS_BUILD']
    if mode == 'verify':
        check_archive(Path(source), version, build)
        return
    if not trusted(os.environ) or os.environ.get('REVIEWED_SHA') != os.environ['GITHUB_SHA']:
        sys.exit('Refusing to sign outside the reviewed main commit')
    if not re.fullmatch(r'[1-9][0-9]{0,3}\.[1-9][0-9]?', build) or build.split('.')[0] != str(23 + int(os.environ['GITHUB_RUN_NUMBER'])):
        sys.exit('Build number is not from this run')
    os.umask(0o077)
    auth = credentials(os.environ)
    with tempfile.TemporaryDirectory(dir=os.environ['RUNNER_TEMP']) as private:
        folder = Path(private)
        archive = unpack(Path(source), os.environ['IOS_DIGEST'], folder)
        check_archive(archive, version, build)
        upload(archive, folder, auth)
    print(f'Uploaded {version} ({build}) for internal testing. Verify Apple processing and distribution in TestFlight.')


if __name__ == '__main__':
    main()
