"""Validate the actual device product, including its required-reason manifest."""
import argparse
from pathlib import Path
import plistlib
import re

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
    # Verify the packaged device product as well as the runner's selected SDK.
    sdk = re.fullmatch(r'iphoneos([0-9]+)(?:[.][0-9]+)*', str(info.get('DTSDKName', '')))
    xcode = str(info.get('DTXcode', ''))
    if not sdk or int(sdk[1]) < 27 or not re.fullmatch(r'[0-9]{4}', xcode) or int(xcode) < 2700:
        raise ValueError('ITMS-90725: expected a device app built with Xcode 27 and iOS SDK 27 or later')
    # The reviewed client delegates HTTPS to iOS. Reassess before adding crypto libraries.
    if info.get('ITSAppUsesNonExemptEncryption') is not False:
        raise ValueError('Check the approved export compliance declaration in the device app')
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
    print('Verified device family, app identity, version, Xcode 27+, iOS SDK 27+, export compliance flag and privacy reason.')
