"""Hand tracking with the MediaPipe Tasks API (not the deprecated mp.solutions.hands).

Runs HandLandmarker in VIDEO mode: detect_for_video() is synchronous and tracks
between frames, and needs a strictly increasing timestamp.
"""

import os
import sys
import time
from typing import List, Optional, Tuple

import cv2
import mediapipe as mp
from mediapipe.tasks.python import BaseOptions
from mediapipe.tasks.python.vision import (
    HandLandmarker,
    HandLandmarkerOptions,
    RunningMode,
)

import config as cfg

Landmarks = Tuple[List[float], List[float], List[float]]

_MODEL_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "models")
_MODEL_PATH = os.path.join(_MODEL_DIR, "hand_landmarker.task")
_MODEL_URL = "https://storage.googleapis.com/mediapipe-models/hand_landmarker/hand_landmarker/float16/latest/hand_landmarker.task"
_EXPECTED_SHA256 = "fbc2a30080c3c557093b5ddfc334698132eb341044ccee322ccf8bcf3607cde1"


def _sha256_file(path: str) -> str:
    import hashlib
    h = __import__("hashlib").sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(8192), b""):
            h.update(chunk)
    return h.hexdigest()


def _ensure_model() -> None:
    """Download the model if missing or corrupted."""
    if os.path.isfile(_MODEL_PATH):
        import hashlib
        h = hashlib.sha256()
        with open(_MODEL_PATH, "rb") as f:
            for chunk in iter(lambda: f.read(8192), b""):
                h.update(chunk)
        if h.hexdigest() == "fbc2a30080c3c557093b5ddfc334698132eb341044ccee322ccf8bcf3607cde1":
            return
    print("Downloading hand_landmarker.task from MediaPipe...", flush=True)
    os.makedirs(os.path.dirname(_MODEL_PATH), exist_ok=True)
    import urllib.request
    urllib.request.urlretrieve(
        "https://storage.googleapis.com/mediapipe-models/hand_landmarker/hand_landmarker/float16/latest/hand_landmarker.task",
        _MODEL_PATH
    )
    # Verify
    import hashlib
    h = hashlib.sha256()
    with open(_MODEL_PATH, "rb") as f:
        for chunk in iter(lambda: f.read(8192), b""):
            h.update(chunk)
    if h.hexdigest() != "fbc2a30080c3c557093b5ddfc334698132eb341044ccee322ccf8bcf3607cde1":
        raise RuntimeError("Model checksum verification failed")


class HandTracker:
    def __init__(self) -> None:
        _ensure_model()
        self._last_timestamp_ms = -1
        # create_from_options is the supported constructor; HandLandmarker(options) fails.
        self._landmarker = HandLandmarker.create_from_options(
            HandLandmarkerOptions(
                base_options=BaseOptions(model_asset_path=_MODEL_PATH),
                running_mode=RunningMode.VIDEO,
                num_hands=cfg.NUM_HANDS,
                min_hand_detection_confidence=cfg.MIN_HAND_DETECTION_CONFIDENCE,
                min_hand_presence_confidence=cfg.MIN_HAND_PRESENCE_CONFIDENCE,
                min_tracking_confidence=cfg.MIN_TRACKING_CONFIDENCE,
            )
        )

    def _next_timestamp_ms(self) -> int:
        """Monotonic clock in ms, bumped if two frames land in the same millisecond."""
        now_ms = int(time.monotonic() * 1000)
        self._last_timestamp_ms = max(now_ms, self._last_timestamp_ms + 1)
        return self._last_timestamp_ms

    def get_landmarks(self, frame) -> Optional[Landmarks]:
        """Return (xs, ys, zs) for 21 landmarks, normalized to the frame, or None."""
        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
        result = self._landmarker.detect_for_video(image, self._next_timestamp_ms())
        if not result.hand_landmarks:
            return None
        hand = result.hand_landmarks[0]
        return [p.x for p in hand], [p.y for p in hand], [p.z for p in hand]

    def close(self) -> None:
        self._landmarker.close()
