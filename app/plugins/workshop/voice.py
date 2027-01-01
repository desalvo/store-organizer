"""Opt-in local transcription. No audio or transcript retention. Backups retain catalog identities only."""

import hashlib
import os
from pathlib import Path
import subprocess  # nosec B404
import sys
import tempfile

import requests

from ...i18n import tr
from ...paths import project_path

BASE = "https://huggingface.co/ggerganov/whisper.cpp/resolve/main/"
MODELS = {
    "small": (487601967, "1be3a9b2063867b937e64e2ec7483364a79917e157fa98c5d94b5c1fffea987b"),
    "base": (147951465, "60ed5bc3dd14eea856493d334349b405782ddcaf0028d4b5df4088345fba2efe"),
    "tiny": (77691713, "be07e048e1e599ad46341c8d2a135645097a538221678b7acdd1b1919c6e1b21"),
}


def directory():
    return project_path(os.getenv("STORE_ORGANIZER_DATA_DIR", "data")) / ".voice"


def path(key):
    if key not in MODELS:
        raise ValueError(tr("Modello non valido."))
    return directory() / ("ggml-" + key + ".bin")


def installed():
    return [
        k
        for k, (size, _) in MODELS.items()
        if path(k).is_file() and not path(k).is_symlink() and path(k).stat().st_size == size
    ]


def install(key):
    target = path(key)
    target.parent.mkdir(parents=True, exist_ok=True)
    size, digest = MODELS[key]
    tmp = None
    try:
        with requests.get(BASE + target.name, stream=True, timeout=(8, 60)) as response:
            response.raise_for_status()
            sha = hashlib.sha256()
            with tempfile.NamedTemporaryFile(dir=target.parent, delete=False) as out:
                tmp = Path(out.name)
                for data in response.iter_content(262144):
                    if out.tell() + len(data) > size:
                        raise ValueError(tr("Modello non valido."))
                    sha.update(data)
                    out.write(data)
                if out.tell() != size or sha.hexdigest() != digest:
                    raise ValueError(tr("Modello non valido."))
            tmp.replace(target)
    except (OSError, requests.RequestException) as exc:
        raise ValueError(tr("Installazione modello non riuscita.")) from exc
    finally:
        if tmp:
            tmp.unlink(missing_ok=True)


def decode(raw, ext, language, key):
    if key not in installed():
        raise ValueError(tr("Installa il modello vocale o configura il servizio privato."))
    formats = {"wav": "wav", "webm": "matroska", "mp4": "mov", "ogg": "ogg"}
    try:
        pcm = subprocess.run(  # nosec B603
            [
                "/usr/bin/ffmpeg",
                "-v",
                "error",
                "-nostdin",
                "-protocol_whitelist",
                "pipe",
                "-f",
                formats[ext],
                "-i",
                "pipe:0",
                "-t",
                "16",
                "-ac",
                "1",
                "-ar",
                "16000",
                "-f",
                "f32le",
                "pipe:1",
            ],
            input=raw,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            check=True,
            timeout=12,
        ).stdout
        if not 6400 < len(pcm) <= 1024000:
            raise ValueError(tr("Audio non valido."))
        return (
            subprocess.run(  # nosec B603
                [
                    sys.executable,
                    str(Path(__file__).with_name("recognize.py")),
                    str(path(key)),
                    language,
                    MODELS[key][1],
                ],
                input=pcm,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                check=True,
                timeout=70,
            )
            .stdout.decode()
            .strip()
        )
    except (OSError, subprocess.SubprocessError) as exc:
        raise ValueError(tr("Audio non valido.")) from exc
