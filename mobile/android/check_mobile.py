"""Drive the offline demo and About through Android UIAutomator. No network or account."""
import re
import subprocess
import time
import xml.etree.ElementTree as ET

from check_prompt import PACKAGE


def adb(*args):
    return subprocess.check_output(['adb', *args], timeout=35)


def screen(*items):
    for _ in range(6):
        adb('shell', 'rm', '-f', '/sdcard/welcome.xml')
        try:
            adb('shell', 'uiautomator', 'dump', '/sdcard/welcome.xml')
            nodes = ET.fromstring(adb('exec-out', 'cat', '/sdcard/welcome.xml'))
        except (ET.ParseError, subprocess.CalledProcessError):
            time.sleep(1)
            continue
        found = {}
        for node in nodes.iter('node'):
            if node.get('package') != PACKAGE:
                continue
            for field in ('text', 'content-desc'):
                value = node.get(field, '')
                for name in items:
                    if value == name or value.startswith(name + " ") or value.startswith(name + "\n"):
                        found[name] = node
        if all(name in found for name in items):
            return found
        time.sleep(1)
    raise RuntimeError(f'Missing expected demo or info controls: {items}')


def tap(key, *expect):
    node = screen(key, *expect)[key]
    assert node.get('enabled') == 'true'
    x1, y1, x2, y2 = map(int, re.findall(r'\d+', node.get('bounds', '')))
    assert x2 > x1 and y2 > y1
    adb('shell', 'input', 'tap', str((x1+x2)//2), str((y1+y2)//2))
    time.sleep(.65)


tap('Try demo', 'Server Setup')
tap('Done', 'Offline demo')
tap('Try demo', 'Server Setup')
screen('Offline demo', 'Done')
tap('Done')
tap('Manuals and info', 'Server Setup')
screen('Version 0.1.24 · Build 24', 'Creator · Alessandro De Salvo', 'Android, iPhone and iPad', 'User guide', 'Administrator guide')
print('Android WebView, demo reopen, native About and guide links before login OK.')
