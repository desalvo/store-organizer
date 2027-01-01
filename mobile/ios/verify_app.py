"""Validate the actual device product, including its required-reason manifest."""
import argparse
from pathlib import Path
import plistlib

BUNDLE = "eu.desalvo.storeorganizer"


def verify(app, version=None, build=None):
    info = plistlib.loads((app / 'Info.plist').read_bytes())
    if (info.get('CFBundleIdentifier') != BUNDLE or set(info.get('UIDeviceFamily', [])) != {1, 2}
            or info.get('CFBundlePackageType') != 'APPL' or info.get('CFBundleSupportedPlatforms') != ['iPhoneOS']):
        raise ValueError('Expected the Store Organizer device app for iPhone and iPad')
    if version is not None and info.get('CFBundleShortVersionString') != version:
        raise ValueError('Unexpected marketing version')
    if build is not None and info.get('CFBundleVersion') != build:
        raise ValueError('Unexpected build number')
    manifest = plistlib.loads((app / 'PrivacyInfo.xcprivacy').read_bytes())
    entries = manifest.get('NSPrivacyAccessedAPITypes', [])
    if not any(item.get('NSPrivacyAccessedAPIType') == 'NSPrivacyAccessedAPICategoryUserDefaults'
               and item.get('NSPrivacyAccessedAPITypeReasons') == ['CA92.1'] for item in entries):
        raise ValueError('Missing app-local defaults reason CA92.1')
    if manifest.get('NSPrivacyTracking') or manifest.get('NSPrivacyTrackingDomains'):
        raise ValueError('Review the privacy manifest before introducing tracking')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('app', type=Path)
    parser.add_argument('version')
    parser.add_argument('build')
    args = parser.parse_args()
    verify(args.app, args.version, args.build)
    print('Verified device family, app identity, version and privacy reason.')
