# Gesture Mouse

Control the Windows mouse with one hand and a webcam.

## Gestures

| Feature | Gesture | Name on screen |
|---|---|---|
| Move cursor | Point with only your index finger up, and move your hand | `move` |
| Click | Pinch thumb + index finger and let go, keeping your hand still | `index_pinch`, then `click` |
| Double-click | From an open hand, pinch thumb + middle finger and let go within 1.2 s, keeping your hand still | `middle_pinch`, then `double_click` |
| Right-click | From an open hand, pinch thumb + ring finger and let go within 1.2 s, keeping your hand still | `ring_pinch`, then `right_click` |
| Zoom | From an open hand, pinch thumb + pinky finger: **quick pinch** = zoom in, **hold 0.5 s** = zoom out | `zoom` |
| Drag (move windows, select text) | Pinch thumb + index finger, keep holding, and move your hand (starts after 0.50 s) | `drag` |
| Drop | Open your fingers wide while dragging | `drag_release` |
| Scroll up / down | Index + middle fingers up, and move your hand up / down | `scroll` |
| Pause, to reposition your hand | Open palm or fist | `open_palm` / `fist` |

You may also see `none` (no known gesture, or changing between gestures) and
`no_hand` (no hand visible).

### Tips

- The cursor follows your index **knuckle** (circled in the preview), not the
  fingertip, so it stays still while you pinch.
- The box in the preview maps to your whole screen. Its edges are the screen edges.
- Clicks and double-clicks happen when you let go.
- An index pinch that stays still is a click, however long you hold it. Moving makes it a drag.
- To scroll further, close your hand, move it back, and raise two fingers again.
- If the camera loses your hand for more than 0.5 s during a drag, the window is dropped.
- Gestures cannot click or drag the preview window itself. Move it with your physical mouse.

## Quick Start

```powershell
# 1. Clone and enter the repo
git clone https://github.com/natat0/gesture-mouse.git
cd gesture-mouse

# 2. Create venv and install dependencies
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt

# 3. Download the MediaPipe hand model (auto-runs on first launch, or do it manually)
python download_model.py

# 4. Test with dry-run (no mouse control)
.venv\Scripts\python.exe main.py --dry-run

# 4. Run live
.venv\Scripts\python.exe main.py
```

The model (`hand_landmarker.task` ~7.8 MB) is downloaded automatically on first run from MediaPipe's official bucket. You can also run `python download_model.py` manually to fetch/verify it upfront.

## Running it

From the project folder, in PowerShell or Command Prompt:

```
.venv\Scripts\python.exe main.py --dry-run
```

`--dry-run` shows the camera, hand skeleton, active box, FPS and detected gesture
without touching your mouse. To control the real mouse, leave it out:

```
.venv\Scripts\python.exe main.py
```

## Quitting

- **Esc** works from any app.
- **q** works only while the preview window is focused.
- Closing the preview window also quits.

## Tuning

Settings are in `config.py`. Try changes with `--dry-run` first.

| Problem | Setting | Change |
|---|---|---|
| Double-clicks are missed | `DOUBLE_CLICK_MAX_SECONDS` (1.20) | Raise |
| Right-clicks are missed | `RIGHT_CLICK_MAX_SECONDS` (1.20) | Raise |
| Zoom steps too large/small | `ZOOM_HOLD_SECONDS` (0.50) | Adjust to change the quick/held threshold |
| Clicks turn into drags | `DRAG_MOVE_THRESHOLD` (0.06) | Raise |
| Drags take too long to start | `DRAG_HOLD_SECONDS` (0.50) or `DRAG_MOVE_THRESHOLD` (0.06) | Lower |
| Windows drop during a drag | `DRAG_OPEN_RATIO` (0.55) | Raise |
| Pinches are not detected | `PINCH_CLOSE_RATIO` (0.25) | Raise slightly |
| Cursor is shaky | `CURSOR_MIN_CUTOFF_HZ` (0.8) | Lower |
| Cursor lags behind fast moves | `CURSOR_SPEED_GAIN` (6.0) | Raise |
| Scrolling is too slow or fast | `SCROLL_STEPS_PER_FRAME_HEIGHT` (40) | Raise or lower |
| Screen edges are hard to reach | `ACTIVE_BOX_MARGIN_X` / `_Y` (0.25) | Raise |

## Limits

- One hand at a time, primary monitor only.
