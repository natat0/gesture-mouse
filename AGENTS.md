# Gesture Mouse Project

## Architecture

- **config.py**: all tunable numbers (smoothing, pinch thresholds, active box margins, cooldowns). Additive-only: never remove or rename a constant.
- **hand_tracker.py**: `HandTracker` wraps `HandLandmarker` in VIDEO mode. `get_landmarks(frame)` returns `(xs, ys, zs)` or `None`.
- **gesture_recognizer.py**: `measure()` and `classify_pose()` are stateless. `GestureEngine` holds the state (hysteresis, drag hold, cooldowns, smoothing) and returns events. It never touches the mouse.
- **mouse_controller.py**: DPI awareness, `MouseCtrl` (real, pynput) and `DryRunMouse` (prints only). Both have the same methods. No MediaPipe dependency.
- **main.py**: capture loop, overlay, quit handling. Dispatches each event to the mouse method of the same name.

## Gestures

| Action | Gesture |
|---|---|
| Move cursor | Index finger only extended |
| Click | Thumb + index pinch with the hand still (fires on release) |
| Double-click | Quick thumb + middle pinch, starting from an open palm (fires on release) |
| Right-click | Quick thumb + ring pinch, starting from an open palm (fires on release) |
| Zoom | Thumb + pinky pinch: quick = zoom in, hold 0.5 s = zoom out |
| Drag | Thumb + index pinch, held **and** moved; open the fingers to drop |
| Scroll | Index + middle extended, move hand up or down |
| Window switch | Three fingers extended, flick left/right |
| Nothing (reposition) | Open palm or fist |

## Adding a gesture

1. Pose: add it to `classify_pose()` and handle it in `GestureEngine._update_pose()`. Pinch: extend `_detect_pinch()` / `_update_pinch()`.
2. Return an event. For a new kind of event, add a method with that name to both `MouseCtrl` and `DryRunMouse`.
3. Put its thresholds in `config.py`, as ratios of palm size.
4. Test with `python main.py --dry-run` before running live.

## Requirements

- Use the MediaPipe Tasks API (`mediapipe.tasks.python.vision.HandLandmarker`), **not** the deprecated `mp.solutions.hands`.
- Create it with `HandLandmarker.create_from_options()`; use VIDEO mode and `detect_for_video()` with strictly increasing timestamps.
- Call `enable_dpi_awareness()` before any window, screen-size or cursor call.
- `--dry-run` must never import pynput or touch the OS mouse.
- Always release the mouse button on exit, including after errors.
- Never send clicks or presses to the app's own window: holding its title bar blocks the main loop.
- All tunable numbers in `config.py`.
- On-screen debug overlay: FPS, detected gesture state, landmark skeleton, active box.
- **q** or **Esc** quits immediately. Esc must work while another app has focus.
- Packages: `opencv-python`, `mediapipe`, `numpy`, `pynput`.
- Model: `models/hand_landmarker.task`.
