"""Gesture mouse entry point.

    python main.py --dry-run   show tracking and gestures, never touch the mouse
    python main.py             control the real mouse

Quit with q or Esc in the preview window, by closing it, or with Esc from any app.
"""

import argparse
import ctypes
import os
import time
from collections import deque
from ctypes import wintypes

import cv2

import config as cfg
from gesture_recognizer import DRAG, MOVE, GestureEngine
from hand_tracker import HandTracker
from mouse_controller import (
    PROCESS_PER_MONITOR_DPI_AWARE,
    DryRunMouse,
    MouseCtrl,
    enable_dpi_awareness,
    screen_size,
)

WINDOW = "Gesture Mouse"
VK_ESCAPE = 0x1B
BUTTON_EVENTS = ("click", "double_click", "right_click", "press", "zoom", "nav_switch")

# Private handle, so these signatures do not affect pynput's use of user32.
_user32 = ctypes.WinDLL("user32")
_user32.WindowFromPoint.argtypes = [wintypes.POINT]
_user32.WindowFromPoint.restype = wintypes.HWND
_user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, wintypes.LPDWORD]
HAND_CONNECTIONS = [
    (0, 1), (1, 2), (2, 3), (3, 4),
    (0, 5), (5, 6), (6, 7), (7, 8),
    (5, 9), (9, 10), (10, 11), (11, 12),
    (9, 13), (13, 14), (14, 15), (15, 16),
    (13, 17), (0, 17), (17, 18), (18, 19), (19, 20),
]


def draw_skeleton(frame, landmarks) -> None:
    h, w = frame.shape[:2]
    points = [(int(x * w), int(y * h)) for x, y in zip(landmarks[0], landmarks[1])]
    for a, b in HAND_CONNECTIONS:
        cv2.line(frame, points[a], points[b], cfg.SKELETON_LINE_COLOR, 2)
    for point in points:
        cv2.circle(frame, point, 3, cfg.SKELETON_POINT_COLOR, -1)
    cv2.circle(frame, points[cfg.CURSOR_LANDMARK], 7, cfg.ACTIVE_BOX_COLOR, 2)


def draw_overlay(frame, lines) -> None:
    h, w = frame.shape[:2]
    mx, my = int(w * cfg.ACTIVE_BOX_MARGIN_X), int(h * cfg.ACTIVE_BOX_MARGIN_Y)
    cv2.rectangle(frame, (mx, my), (w - mx, h - my), cfg.ACTIVE_BOX_COLOR, 2)

    strip = frame[: cfg.DEBUG_MARGIN + cfg.DEBUG_LINE_HEIGHT * len(lines)]
    shade = strip.copy()
    shade[:] = cfg.DEBUG_BOX_COLOR
    cv2.addWeighted(shade, cfg.DEBUG_BG_ALPHA, strip, 1 - cfg.DEBUG_BG_ALPHA, 0, strip)
    for i, line in enumerate(lines, start=1):
        cv2.putText(
            frame, line, (cfg.DEBUG_MARGIN, cfg.DEBUG_LINE_HEIGHT * i),
            cv2.FONT_HERSHEY_SIMPLEX, cfg.DEBUG_FONT_SCALE, cfg.DEBUG_TEXT_COLOR,
            cfg.DEBUG_FONT_THICKNESS, cv2.LINE_AA,
        )


def escape_pressed() -> bool:
    """True if Esc is down or was tapped since the last call, whichever app has focus."""
    return ctypes.windll.user32.GetAsyncKeyState(VK_ESCAPE) != 0


def should_quit() -> bool:
    key = cv2.waitKey(1) & 0xFF
    return (
        key in (ord("q"), 27)
        or escape_pressed()
        or cv2.getWindowProperty(WINDOW, cv2.WND_PROP_VISIBLE) < 1
    )


def over_own_window(mouse) -> bool:
    """True if the cursor is on a window belonging to this app.

    Holding our own title bar makes Windows block the main loop until the button is
    released, and the main loop is what releases it.
    """
    (u, v), (width, height) = mouse.position(), screen_size()
    point = wintypes.POINT(round(u * (width - 1)), round(v * (height - 1)))
    pid = wintypes.DWORD()
    _user32.GetWindowThreadProcessId(_user32.WindowFromPoint(point), ctypes.byref(pid))
    return pid.value == os.getpid()


def describe_segment(gesture: str, seconds: float, closest: dict, travel: float) -> str:
    """Log line for a finished gesture; shows why a pinch was or was not detected."""
    pinches = "".join(
        f", {finger} pinch {ratio:.2f} reach {reach:.2f}"
        for finger, (ratio, reach) in closest.items()
    )
    moved = f", hand moved {travel:.3f}" if travel else ""
    return f"    {gesture} lasted {seconds:.2f}s{pinches}{moved}"


def run(cap, tracker, mouse, mode: str) -> None:
    engine = GestureEngine()
    gesture, gesture_start = None, 0.0
    travel = 0.0  # farthest the hand moved while pinching, this gesture
    closest = {}  # finger -> (smallest pinch ratio, reach at that moment) this gesture
    last_action, last_action_time = "-", float("-inf")
    frame_times = deque(maxlen=cfg.FPS_HISTORY_SIZE)
    width, height = screen_size()

    cv2.namedWindow(WINDOW, cv2.WINDOW_NORMAL)
    cv2.resizeWindow(WINDOW, cfg.PREVIEW_WIDTH, cfg.PREVIEW_HEIGHT)
    cv2.setWindowProperty(WINDOW, cv2.WND_PROP_TOPMOST, 1)
    escape_pressed()  # discard any Esc tapped before start

    while True:
        ok, frame = cap.read()
        if not ok:
            print("Camera stopped returning frames.", flush=True)
            return
        frame = cv2.flip(frame, 1)  # mirror view
        now = time.monotonic()
        landmarks = tracker.get_landmarks(frame)

        if gesture not in (MOVE, DRAG):
            engine.cursor = mouse.position()  # respect movement of the physical mouse
        result = engine.update(landmarks, frame.shape[1] / frame.shape[0], now)
        for name, *args in result.events:
            if name in BUTTON_EVENTS and over_own_window(mouse):
                print(f"ignored {name}: cursor is over the preview window", flush=True)
                continue
            getattr(mouse, name)(*args)
            if name != "move":
                last_action, last_action_time = " ".join([name, *map(str, args)]), now
        if result.gesture != gesture:
            if gesture is not None:
                print(describe_segment(gesture, now - gesture_start, closest, travel), flush=True)
            gesture, gesture_start, closest, travel = result.gesture, now, {}, 0.0
            print(f"gesture: {gesture}", flush=True)
        travel = max(travel, engine.pinch_travel)
        if result.measure:
            for finger, ratio in result.measure.pinch.items():
                if finger not in closest or ratio < closest[finger][0]:
                    closest[finger] = (ratio, result.measure.reach[finger])

        frame_times.append(now)
        span = frame_times[-1] - frame_times[0]
        fps = (len(frame_times) - 1) / span if span > 0 else 0.0
        if now - last_action_time > cfg.ACTION_DISPLAY_SECONDS:
            last_action = "-"
        u, v = engine.cursor
        lines = [
            f"{mode}   FPS: {fps:.1f}   (q / Esc to quit)",
            f"Gesture: {gesture}   Action: {last_action}",
            f"Cursor: {round(u * (width - 1))}, {round(v * (height - 1))}",
        ]
        if result.measure:
            pinch = result.measure.pinch
            lines[2] += f"   Pinch index: {pinch['index']:.2f}  middle: {pinch['middle']:.2f}  ring: {pinch['ring']:.2f}  pinky: {pinch['pinky']:.2f}"
        if landmarks:
            draw_skeleton(frame, landmarks)
        draw_overlay(frame, lines)
        cv2.imshow(WINDOW, frame)
        if should_quit():
            print(f"quit requested during: {gesture}", flush=True)
            return


def main() -> None:
    parser = argparse.ArgumentParser(description="Control the mouse with hand gestures.")
    parser.add_argument(
        "--dry-run", action="store_true",
        help="show tracking and gestures without moving or clicking the OS mouse",
    )
    args = parser.parse_args()

    # Must come before any window, screen-size or cursor call.
    dpi_level = enable_dpi_awareness()
    width, height = screen_size()
    mode = "DRY RUN" if args.dry_run else "LIVE"
    print(f"{mode} | DPI awareness {dpi_level} | screen {width}x{height}", flush=True)
    if dpi_level != PROCESS_PER_MONITOR_DPI_AWARE and not args.dry_run:
        raise SystemExit("DPI awareness could not be enabled; refusing to control the mouse.")

    cap = cv2.VideoCapture(cfg.CAMERA_INDEX)
    if not cap.isOpened():
        raise SystemExit(f"Could not open camera {cfg.CAMERA_INDEX}.")
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, cfg.FRAME_WIDTH)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, cfg.FRAME_HEIGHT)

    mouse = DryRunMouse() if args.dry_run else MouseCtrl()
    tracker = None
    try:
        tracker = HandTracker()
        run(cap, tracker, mouse, mode)
    finally:
        mouse.release()  # never leave the button held, even after a crash
        if tracker:
            tracker.close()
        cap.release()
        cv2.destroyAllWindows()
        print("Stopped.", flush=True)


if __name__ == "__main__":
    main()
