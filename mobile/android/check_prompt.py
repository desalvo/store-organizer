"""Inspect a fresh UIAutomator dump from the disposable API 35 emulator."""
import sys
import xml.etree.ElementTree as ET

PACKAGE = "eu.desalvo.storeorganizer"


def visible(path):
    try:
        tree = ET.parse(path)
    except (OSError, ET.ParseError):
        print("No complete UI hierarchy")
        return False
    packages = set()
    for node in tree.iter("node"):
        packages.add(node.get("package", ""))
        if (node.get("package") == PACKAGE and node.get("class") == "android.widget.EditText"
                and node.get("enabled") == "true" and any("https://" in (value or "") or "Server address" in (value or "") for value in
                    [node.get("text"),node.get("hint"),node.get("content-desc")])
                and node.get("bounds") not in (None, "", "[0,0][0,0]")):
            return True
    # Identify system overlays without printing field contents or URLs.
    print("Visible packages", sorted(packages))
    return False


if __name__ == "__main__":
    sys.exit(0 if visible(sys.argv[1]) else 1)
