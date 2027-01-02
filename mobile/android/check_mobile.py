"""Exercise the actual Android WebView and native dialog on a disposable device."""
import re
import subprocess
from check_prompt import PACKAGE

runner = PACKAGE + '.test/androidx.test.runner.AndroidJUnitRunner'
result = subprocess.run(['adb', 'shell', 'am', 'instrument', '-w', runner],
                        capture_output=True, timeout=150, text=True, check=True)
print(result.stdout)
if not re.search(r'^OK \(1 test\)', result.stdout, re.MULTILINE):
    raise SystemExit('Android instrumentation failed')
