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
    nodes = [node for node in tree.iter("node") if node.get("package")==PACKAGE
             and node.get("enabled")=="true" and node.get("bounds") not in (None, "", "[0,0][0,0]")]
    # The input lives inside the WebView. Instrumentation checks its DOM state.
    if any(n.get("class") == "android.webkit.WebView" for n in nodes) and any(
            n.get("text")=="Server Setup" for n in nodes):
        return True
    print("Visible application view classes", sorted({n.get("class","") for n in nodes}))
    return False


if __name__ == "__main__":
    sys.exit(0 if visible(sys.argv[1]) else 1)
