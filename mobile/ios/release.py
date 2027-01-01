"""Offline Xcode export with an installed Apple Distribution identity and profile."""
import argparse
import datetime
import hashlib
from pathlib import Path
import plistlib
import subprocess
import tempfile

from verify_app import BUNDLE, verify


def options(profile, team, method):
    ent = profile["Entitlements"]
    devices = bool(profile.get("ProvisionedDevices"))
    if (method not in ("app-store-connect", "release-testing")
            or team not in profile["TeamIdentifier"]
            or ent.get("application-identifier") != team + "." + BUNDLE
            or ent.get("get-task-allow") or profile.get("ProvisionsAllDevices")
            or (method == "release-testing") != devices
            or profile["ExpirationDate"] <= datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None)):
        raise ValueError("Check profile, team, expiration, method and app identifier")
    return dict(method=method, destination="export", teamID=team, signingStyle="manual",
                signingCertificate="Apple Distribution", manageAppVersionAndBuildNumber=False,
                provisioningProfiles={BUNDLE: profile["UUID"]})


def run(*args):
    subprocess.run(args, check=True, cwd=Path(__file__).resolve().parent)


def export(profile_path, team, method, output):
    if output.exists():
        raise FileExistsError(output)
    profile = plistlib.loads(subprocess.check_output(["security", "cms", "-D", "-i", str(profile_path)]))
    settings = options(profile, team, method)
    with tempfile.TemporaryDirectory() as work:
        folder = Path(work)
        config = folder / "export.plist"
        config.write_bytes(plistlib.dumps(settings))
        archive, result = folder / "StoreOrganizer.xcarchive", folder / "export"
        run("python3", "../text.py")
        run("swift", "Icon.swift")
        run("xcodegen", "generate")
        run("xcodebuild", "-project", "StoreOrganizer.xcodeproj", "-scheme", "StoreOrganizer",
            "-configuration", "Release", "-destination", "generic/platform=iOS", "-archivePath", archive,
            "CODE_SIGN_STYLE=Manual", "DEVELOPMENT_TEAM=" + team, "CODE_SIGN_IDENTITY=Apple Distribution",
            "PROVISIONING_PROFILE_SPECIFIER=" + profile["UUID"], "archive")
        run("xcodebuild", "-exportArchive", "-archivePath", archive, "-exportPath", result,
            "-exportOptionsPlist", config)
        ipa, = result.glob("*.ipa")
        unpack = folder / "inspect"
        run("ditto", "-x", "-k", ipa, unpack)
        app, = (unpack / "Payload").glob("*.app")
        run("codesign", "--verify", "--deep", "--strict", app)
        verify(app)
        embedded = plistlib.loads(subprocess.check_output(
            ["security", "cms", "-D", "-i", str(app / "embedded.mobileprovision")]))
        if embedded["UUID"] != profile["UUID"] or plistlib.loads((app / "Info.plist").read_bytes())["CFBundleIdentifier"] != BUNDLE:
            raise ValueError("Unexpected signing profile or bundle")
        output.mkdir(mode=0o700)
        content = ipa.read_bytes()
        (output / ipa.name).write_bytes(content)
        (output / "SHA256SUMS").write_text(hashlib.sha256(content).hexdigest() + "  " + ipa.name + "\n")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("profile", type=Path)
    cli.add_argument("team")
    cli.add_argument("method", choices=("app-store-connect", "release-testing"))
    cli.add_argument("output", type=Path)
    args = cli.parse_args()
    export(args.profile.resolve(), args.team, args.method, args.output.resolve())
