"""Turns hand landmarks into gestures and mouse events.

measure() and classify_pose() are stateless. GestureEngine adds what needs memory:
pinch hysteresis, drag hold, cooldowns and smoothing. It never touches the mouse;
it returns events that main.py dispatches.

Events: ("move", u, v)  ("click",)  ("double_click",)  ("press",)  ("release",)
("scroll", steps). u and v are 0..1 screen fractions.
"""

from dataclasses import dataclass, field
from math import hypot, pi
from typing import Dict, List, Optional, Tuple

import config as cfg

# Gesture names, as shown on the overlay
NO_HAND = "no_hand"
NONE = "none"
MOVE = "move"
INDEX_PINCH = "index_pinch"
MIDDLE_PINCH = "middle_pinch"
RING_PINCH = "ring_pinch"
CLICK = "click"
DOUBLE_CLICK = "double_click"
RIGHT_CLICK = "right_click"
ZOOM = "zoom"
DRAG = "drag"
DRAG_RELEASE = "drag_release"
SCROLL = "scroll"
OPEN_PALM = "open_palm"
FIST = "fist"

# MediaPipe landmark indices
WRIST, THUMB_TIP = 0, 4
KNUCKLE = {"index": 5, "middle": 9, "ring": 13, "pinky": 17}
MID_JOINT = {"index": 6, "middle": 10, "ring": 14, "pinky": 18}
TIP = {"index": 8, "middle": 12, "ring": 16, "pinky": 20}


@dataclass
class HandMeasure:
    extended: Dict[str, bool]
    pinch: Dict[str, float]  # thumb tip to fingertip / palm size
    reach: Dict[str, float]  # fingertip to its own knuckle / palm size


@dataclass
class GestureResult:
    gesture: str
    events: List[tuple] = field(default_factory=list)
    measure: Optional[HandMeasure] = None


def measure(xs: List[float], ys: List[float], aspect: float) -> HandMeasure:
    """aspect = frame width / height, so x and y distances use the same scale."""

    def dist(a: int, b: int) -> float:
        return hypot((xs[a] - xs[b]) * aspect, ys[a] - ys[b])

    palm = max(dist(WRIST, KNUCKLE["middle"]), 1e-6)
    return HandMeasure(
        extended={
            f: dist(WRIST, TIP[f]) > cfg.FINGER_EXTENDED_RATIO * dist(WRIST, MID_JOINT[f])
            for f in TIP
        },
        pinch={f: dist(THUMB_TIP, TIP[f]) / palm for f in ("index", "middle", "ring", "pinky")},
        reach={f: dist(TIP[f], KNUCKLE[f]) / palm for f in ("index", "middle", "ring", "pinky")},
    )


def classify_pose(m: HandMeasure) -> str:
    """Classify a non-pinching hand by which fingers are extended."""
    fingers = tuple(m.extended[f] for f in ("index", "middle", "ring", "pinky"))
    return {
        (True, False, False, False): MOVE,
        (True, True, False, False): SCROLL,
        (True, True, True, True): OPEN_PALM,
        (False, False, False, False): FIST,
    }.get(fingers, NONE)


def _clamp(value: float) -> float:
    return min(1.0, max(0.0, value))


def to_active_box(x: float, y: float) -> Tuple[float, float]:
    """Map a frame position to 0..1 inside the active box, clamped at its edges."""
    mx, my = cfg.ACTIVE_BOX_MARGIN_X, cfg.ACTIVE_BOX_MARGIN_Y
    return _clamp((x - mx) / (1 - 2 * mx)), _clamp((y - my) / (1 - 2 * my))


class GestureEngine:
    def __init__(self) -> None:
        self.cursor: Tuple[float, float] = (0.5, 0.5)
        self._speed = (0.0, 0.0)  # smoothed cursor speed, screen fractions per second
        self._move_time = float("-inf")
        self._last_seen = float("-inf")
        self._cooldown_until = float("-inf")
        self._pose = NONE
        self._last_pose = NONE  # last recognized pose; survives the change into a pinch
        self._pose_candidate = NONE
        self._pose_count = 0
        self._scroll_y: Optional[float] = None
        self._scroll_remainder = 0.0
        self._recenter_offset: Tuple[float, float] = (0.0, 0.0)  # cursor - hand offset for recenter
        self._recenter_pending: bool = False  # set when FIST confirmed, fires on next MOVE
        self._last_fist_time: float = 0.0  # for double-fist clear gesture
        self._closing: Optional[str] = None  # finger closing, not yet confirmed
        self._close_count = 0
        self._close_time = 0.0
        self._must_open = False  # after a pinch, wait for open fingers before the next
        self._reset_pinch()

    def _reset_pinch(self) -> None:
        self._pinch: Optional[str] = None  # finger in a confirmed pinch
        self._pinch_start = 0.0
        self._pinch_anchor = (0.0, 0.0)
        self.pinch_travel = 0.0  # farthest the hand moved during this pinch (for logging)
        self._open_count = 0
        self._open_time = 0.0
        self._dragging = False
        self._drag_offset = (0.0, 0.0)
        self._closing = None
        self._close_count = 0

    def update(self, landmarks, aspect: float, now: float) -> GestureResult:
        if landmarks is None:
            return self._on_hand_lost(now)
        self._last_seen = now
        xs, ys, _ = landmarks
        m = measure(xs, ys, aspect)
        anchor = to_active_box(xs[cfg.CURSOR_LANDMARK], ys[cfg.CURSOR_LANDMARK])

        if self._pinch is None:
            self._detect_pinch(m, anchor, now)
        result = None
        if self._pinch is not None:
            result = self._update_pinch(m, anchor, now)
        elif self._closing is not None:
            result = GestureResult(NONE)  # freeze the cursor while a pinch closes
        if result is None:
            result = self._update_pose(m, anchor, ys[cfg.CURSOR_LANDMARK], now)
        else:
            self._reset_pose()
        result.measure = m
        return result

    # ---- Tracking loss ----

    def _on_hand_lost(self, now: float) -> GestureResult:
        self._reset_pose()
        if self._pinch is None:
            self._last_pose = NONE
            self._reset_pinch()
            return GestureResult(NO_HAND)
        if now - self._last_seen <= cfg.TRACKING_LOST_GRACE_SECONDS:
            return GestureResult(DRAG if self._dragging else NO_HAND)
        # Lost for too long: let go of the button, and never click on a guess.
        events = [("release",)] if self._dragging else []
        self._reset_pinch()
        return GestureResult(NO_HAND, events)

    # ---- Pinches ----

    def _closed_finger(self, m: HandMeasure) -> Optional[str]:
        """The finger touching the thumb, or None."""
        # While pointing, the thumb often rests on the middle finger, so a middle
        # pinch only counts when it starts from an open palm. Same for ring and pinky.
        three_fingers_up = (m.extended["index"] and m.extended["middle"] and
                           m.extended["ring"] and not m.extended["pinky"])
        if three_fingers_up:
            # During three-finger navigation, only allow index/middle/ring pinches
            fingers = ("index", "middle", "ring")
        else:
            fingers = ("index", "middle", "ring", "pinky") if self._last_pose == OPEN_PALM else ("index",)
        hand_open = m.extended["ring"] or m.extended["pinky"]
        closed = [
            f
            for f in fingers
            if m.pinch[f] < cfg.PINCH_CLOSE_RATIO
            and (hand_open or m.reach[f] >= cfg.PINCH_MIN_REACH)
        ]
        if len(closed) >= 2:
            # The index finger tends to follow the middle one in, but not the reverse.
            # Ring finger is less likely to be accidental, but prefer middle over index,
            # ring over middle, and pinky over ring if clearly closer.
            if "middle" in closed and "index" in closed:
                middle_wins = m.pinch["middle"] <= m.pinch["index"] + cfg.PINCH_MIDDLE_BIAS
                if middle_wins:
                    closed.remove("index")
            if "ring" in closed and "middle" in closed:
                ring_wins = m.pinch["ring"] <= m.pinch["middle"] + cfg.PINCH_MIDDLE_BIAS
                if ring_wins:
                    closed.remove("middle")
            elif "ring" in closed and "index" in closed and "middle" not in closed:
                ring_wins = m.pinch["ring"] <= m.pinch["index"] + cfg.PINCH_MIDDLE_BIAS
                if ring_wins:
                    closed.remove("index")
            if "pinky" in closed and "ring" in closed:
                pinky_wins = m.pinch["pinky"] <= m.pinch["ring"] + cfg.PINCH_MIDDLE_BIAS
                if pinky_wins:
                    closed.remove("ring")
            elif "pinky" in closed and "middle" in closed and "ring" not in closed:
                pinky_wins = m.pinch["pinky"] <= m.pinch["middle"] + cfg.PINCH_MIDDLE_BIAS
                if pinky_wins:
                    closed.remove("middle")
            elif "pinky" in closed and "index" in closed and "ring" not in closed and "middle" not in closed:
                pinky_wins = m.pinch["pinky"] <= m.pinch["index"] + cfg.PINCH_MIDDLE_BIAS
                if pinky_wins:
                    closed.remove("index")
        return closed[0] if closed else None

    def _detect_pinch(self, m: HandMeasure, anchor, now: float) -> None:
        finger = self._closed_finger(m)
        if finger is None:
            self._must_open = False
        if finger is None or self._must_open or now < self._cooldown_until:
            self._closing, self._close_count = None, 0
            return
        if finger != self._closing:
            self._closing, self._close_count, self._close_time = finger, 0, now
        self._close_count += 1
        if self._close_count >= cfg.PINCH_CLOSE_FRAMES:
            start = self._close_time
            self._reset_pinch()
            self._pinch, self._pinch_start, self._pinch_anchor = finger, start, anchor

    def _update_pinch(self, m, anchor, now) -> Optional[GestureResult]:
        """Advance a confirmed pinch. None means "ignore it, use the pose instead"."""
        if self._pinch == "index" and not self._dragging and self._closed_finger(m) == "middle":
            self._pinch = "middle"  # the index finger just arrived first
        travel = hypot(anchor[0] - self._pinch_anchor[0], anchor[1] - self._pinch_anchor[1])
        self.pinch_travel = max(self.pinch_travel, travel)

        open_ratio = cfg.DRAG_OPEN_RATIO if self._dragging else cfg.PINCH_OPEN_RATIO
        open_frames = cfg.DRAG_OPEN_FRAMES if self._dragging else cfg.PINCH_OPEN_FRAMES
        if m.pinch[self._pinch] > open_ratio:
            if self._open_count == 0:
                self._open_time = now
            self._open_count += 1
        else:
            self._open_count = 0
        held = (self._open_time if self._open_count else now) - self._pinch_start
        opened = self._open_count >= open_frames

        if self._pinch == "middle" and (
            held > cfg.DOUBLE_CLICK_MAX_SECONDS
            or self.pinch_travel > cfg.DOUBLE_CLICK_MAX_TRAVEL
        ):
            # A resting thumb, not a double-click. It must not block pointing or clicks.
            if opened:
                self._reset_pinch()
            return None

        if self._pinch == "ring" and (
            held > cfg.RIGHT_CLICK_MAX_SECONDS
            or self.pinch_travel > cfg.RIGHT_CLICK_MAX_TRAVEL
        ):
            # A resting thumb, not a right-click. It must not block pointing or clicks.
            if opened:
                self._reset_pinch()
            return None

        if self._pinch == "pinky":
            # Zoom: discrete steps. Quick pinch = zoom in, held pinch = zoom out.
            if opened:
                finger = self._pinch
                self._reset_pinch()
                self._cooldown_until = now + cfg.CLICK_COOLDOWN_SECONDS
                self._must_open = True
                if held >= cfg.ZOOM_HOLD_SECONDS:
                    return GestureResult(ZOOM, [("zoom", -1)])  # zoom out
                else:
                    return GestureResult(ZOOM, [("zoom", 1)])   # zoom in
            return GestureResult(ZOOM)

        if opened:
            finger, dragging = self._pinch, self._dragging
            self._reset_pinch()
            self._cooldown_until = now + cfg.CLICK_COOLDOWN_SECONDS
            self._must_open = True
            if dragging:
                return GestureResult(DRAG_RELEASE, [("release",)])
            if finger == "index":
                return GestureResult(CLICK, [("click",)])
            if finger == "middle":
                return GestureResult(DOUBLE_CLICK, [("double_click",)])
            if finger == "ring":
                return GestureResult(RIGHT_CLICK, [("right_click",)])
            if finger == "pinky":
                # Pinky pinch doesn't fire a discrete click; zoom is handled continuously
                return GestureResult(ZOOM)
            return GestureResult(NONE)

        if self._pinch == "middle":
            return GestureResult(MIDDLE_PINCH)
        if self._pinch == "ring":
            return GestureResult(RING_PINCH)
        if self._pinch == "pinky":
            return GestureResult(ZOOM)

        if self._dragging:
            du, dv = self._drag_offset
            return GestureResult(DRAG, [self._move_towards(anchor[0] + du, anchor[1] + dv, now)])

        moved = travel >= cfg.DRAG_MOVE_THRESHOLD
        if moved and held >= cfg.DRAG_HOLD_SECONDS and self._open_count == 0:
            # Drag relative to where the cursor is, so the window does not jump.
            self._dragging = True
            self._drag_offset = (self.cursor[0] - anchor[0], self.cursor[1] - anchor[1])
            return GestureResult(DRAG, [("press",)])
        return GestureResult(INDEX_PINCH)

    # ---- Poses ----

    def _reset_pose(self) -> None:
        self._pose = self._pose_candidate = NONE
        self._pose_count = 0
        self._scroll_y = None
        self._scroll_remainder = 0.0

    def _update_pose(self, m, anchor, y, now) -> GestureResult:
        pose = classify_pose(m)
        x = anchor[0]

        # Pose debouncing - runs for ALL poses first
        if pose != self._pose_candidate:
            self._pose_candidate, self._pose_count = pose, 0
        self._pose_count += 1
        if self._pose_count >= cfg.POSE_DEBOUNCE_FRAMES:
            # FIST confirmed - arm recenter OR clear recenter if double fist
            if pose == FIST:
                # Check for double fist (fist -> open palm -> fist within 0.5s)
                if now - self._last_fist_time <= 0.5:
                    # Double fist detected - clear recenter offset
                    self._recenter_offset = (0.0, 0.0)
                self._last_fist_time = now
                self._recenter_pending = True
            # MOVE confirmed - fire recenter if armed
            elif self._recenter_pending and pose == MOVE:
                self._recenter_offset = (
                    self.cursor[0] - anchor[0],
                    self.cursor[1] - anchor[1]
                )
                self._recenter_pending = False
            # Any other pose confirmed - disarm recenter
            elif pose != NONE and pose != FIST:
                self._recenter_pending = False
            self._pose = pose
            if pose != NONE:
                self._last_pose = pose

        if pose != self._pose:
            return GestureResult(self._pose)

        if pose != SCROLL:
            self._scroll_y, self._scroll_remainder = None, 0.0
        if pose == MOVE:
            return GestureResult(MOVE, [self._move_towards(*anchor, now)])
        if pose == SCROLL:
            return GestureResult(SCROLL, self._scroll(y))
        return GestureResult(pose)

    def _scroll(self, y: float) -> List[tuple]:
        """Hand up scrolls up. Fractions carry over so slow movement still counts."""
        if self._scroll_y is not None:
            self._scroll_remainder += (self._scroll_y - y) * cfg.SCROLL_STEPS_PER_FRAME_HEIGHT
        self._scroll_y = y
        steps = int(self._scroll_remainder)
        self._scroll_remainder -= steps
        return [("scroll", steps)] if steps else []

    def _move_towards(self, u: float, v: float, now: float) -> tuple:
        """Smooth the cursor with a One Euro filter (cutoff rises with speed).
        Applies recenter offset if active (cursor = hand_position + offset).
        """
        # Apply recenter offset: target = hand_position + offset
        target_u = u + self._recenter_offset[0]
        target_v = v + self._recenter_offset[1]

        dt = now - self._move_time
        if not 0 < dt < cfg.CURSOR_FILTER_RESET_SECONDS:
            dt, self._speed = 1 / 30, (0.0, 0.0)
        self._move_time = now

        def weight(cutoff_hz: float) -> float:
            return 1 / (1 + 1 / (2 * pi * cutoff_hz * dt))

        position, speed = [], []
        for old, target, old_speed in zip(self.cursor, (target_u, target_v), self._speed):
            s = old_speed + weight(cfg.CURSOR_SPEED_CUTOFF_HZ) * ((target - old) / dt - old_speed)
            cutoff = cfg.CURSOR_MIN_CUTOFF_HZ + cfg.CURSOR_SPEED_GAIN * abs(s)
            position.append(_clamp(old + weight(cutoff) * (target - old)))
            speed.append(s)
        self.cursor, self._speed = tuple(position), tuple(speed)
        return ("move", *self.cursor)