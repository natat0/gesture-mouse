#!/usr/bin/env python3
"""Download the MediaPipe Hand Landmarker model if not present."""

import urllib.request
import os
import sys

MODEL_URL = "https://storage.googleapis.com/mediapipe-models/hand_landmarker/hand_landmarker/float16/latest/hand_landmarker.task"
MODEL_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "models")
MODEL_PATH = os.path.join(MODEL_DIR, "hand_landmarker.task")
EXPECTED_SHA256 = "fbc2a30080c3c557093b5ddfc334698132eb341044ccee322ccf8bcf3607cde1"


def sha256_file(path: str) -> str:
    import hashlib
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(8192), b""):
            h.update(chunk)
    return h.hexdigest()


def main() -> int:
    os.makedirs(MODEL_DIR, exist_ok=True)

    if os.path.exists(MODEL_PATH):
        if sha256_file(MODEL_PATH) == EXPECTED_SHA256:
            print(f"Model already exists at {MODEL_PATH} (verified)")
            return 0
        else:
            print(f"Model exists but checksum mismatch, re-downloading...")

    print(f"Downloading hand_landmarker.task from MediaPipe...")
    try:
        urllib.request.urlretrieve(MODEL_URL, MODEL_PATH)
    except Exception as e:
        print(f"Download failed: {e}", file=sys.stderr)
        return 1

    if sha256_file(MODEL_PATH) != EXPECTED_SHA256:
        print("Checksum verification failed!", file=sys.stderr)
        os.remove(MODEL_PATH)
        return 1

    size = os.path.getsize(MODEL_PATH)
    print(f"Downloaded and verified: {MODEL_PATH} ({size:,} bytes)")
    return 0


if __name__ == "__main__":
    sys.exit(main())