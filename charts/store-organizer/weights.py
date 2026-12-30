"""Fetch only the two pinned files. Verify cached files before starting inference."""
import hashlib
import os
import shutil
import time
import urllib.request
from pathlib import Path

base = "https://huggingface.co/Qwen/Qwen3-VL-2B-Instruct-GGUF/resolve/52d6c8ffea26cc873ac5ad116f8631268d7eb503/"
assets = [
    ("Qwen3VL-2B-Instruct-Q4_K_M.gguf", "model.gguf", "089d75c52f4b7ffc56ba998ffc50aae89fcafc755f9e7208aacca281dca6c2ae"),
    ("mmproj-Qwen3VL-2B-Instruct-Q8_0.gguf", "vision.gguf", "f9a68fabba69c3b81e153367b2c7521030b0fa8bb0de400c9599c8e6725f9c82"),
]


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


for filename, local, expected in assets:
    dest = Path("/models") / local
    if dest.is_file() and digest(dest) == expected:
        print(filename, "already verified")
        continue
    for index in range(3):
        tmp = dest.with_suffix(".part")
        try:
            print("Downloading", filename)
            with urllib.request.urlopen(base + filename, timeout=180) as src, tmp.open("wb") as target:
                shutil.copyfileobj(src, target, 1024 * 1024)
            if digest(tmp) != expected:
                raise ValueError("SHA-256 mismatch for " + filename)
            os.replace(tmp, dest)
            print(filename, "verified")
            break
        except (OSError, ValueError):
            if index == 2:
                raise
            time.sleep(5)
        finally:
            tmp.unlink(missing_ok=True)
