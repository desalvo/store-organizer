"""No device credentials needed to test the export policy."""
import datetime
from release import options, BUNDLE

profile = dict(TeamIdentifier=["TEAM"], UUID="fixture", ExpirationDate=datetime.datetime(2099, 1, 1),
               Entitlements={"application-identifier": "TEAM." + BUNDLE})
for method in ("app-store-connect", "release-testing"):
    source = dict(profile, ProvisionedDevices=["device"]) if method == "release-testing" else profile
    plan = options(source, "TEAM", method)
    assert plan["destination"] == "export" and plan["provisioningProfiles"] == {BUNDLE: "fixture"}
    for change in (dict(ExpirationDate=datetime.datetime(2000, 1, 1)), dict(TeamIdentifier=["B"]),
                   dict(Entitlements={"application-identifier":"TEAM.*"}), dict(ProvisionsAllDevices=True),
                   dict(ProvisionedDevices=[] if method == "release-testing" else ["device"]),
                   dict(Entitlements={**source["Entitlements"], "get-task-allow":True})):
        try:
            options(dict(source, **change), "TEAM", method)
        except ValueError:
            continue
        raise AssertionError(change)
print("Apple export policy verified")
