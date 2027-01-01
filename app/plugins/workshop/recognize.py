"""One CPU transcription per process, with bounded input and a verified local model."""

import hashlib
import sys

if __name__ == "__main__":
    import numpy as np
    from pywhispercpp.model import Model

    path, language, digest = sys.argv[1:]
    with open(path, "rb") as f:
        if hashlib.file_digest(f, "sha256").hexdigest() != digest:
            sys.exit(1)
    prompt = {
        "it": "Magazzino, ubicazioni, giacenze, relè, condensatori, resistenze, sensori, multimetro, volt, ampere, viti, cassetti, sonde, laboratorio.",
        "en": "Warehouse, stock, shelves, relays, sensors, resistors, capacitors, volts, screws.",
        "fr": "Entrepôt, stock, relais, capteurs, résistances, condensateurs, volts.",
        "de": "Lager, Bestand, Relais, Sensoren, Widerstände, Kondensatoren, Volt.",
    }
    model = Model(
        path,
        initial_prompt=prompt.get(language, ""),
        n_threads=2,
        language=language,
        print_progress=False,
        print_realtime=False,
        print_timestamps=False,
        no_context=True,
        translate=False,
    )
    audio = np.frombuffer(sys.stdin.buffer.read(1024000), dtype=np.float32).copy()
    print(" ".join(segment.text.strip() for segment in model.transcribe(audio)))
