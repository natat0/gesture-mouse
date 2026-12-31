# All tunable numbers live here. "Ratio" values are distances divided by palm
# size, so they do not change as the hand moves nearer to or farther from the camera.

# --- Camera ---
CAMERA_INDEX = 0
FRAME_WIDTH = 640
FRAME_HEIGHT = 480

# --- Preview window / debug overlay ---
PREVIEW_WIDTH = 960
PREVIEW_HEIGHT = 720
DEBUG_FONT_SCALE = 0.5
DEBUG_FONT_THICKNESS = 1
DEBUG_BG_ALPHA = 0.6  # opacity of the dark strip behind the text
DEBUG_TEXT_COLOR = (255, 255, 255)
DEBUG_BOX_COLOR = (0, 0, 0)
DEBUG_MARGIN = 10  # pixels from frame edges
DEBUG_LINE_HEIGHT = 20
ACTIVE_BOX_COLOR = (255, 128, 0)
SKELETON_LINE_COLOR = (0, 200, 255)
SKELETON_POINT_COLOR = (0, 255, 255)
ACTION_DISPLAY_SECONDS = 1.0  # how long "last action" stays on screen
FPS_HISTORY_SIZE = 30  # frames in the FPS moving average

# --- Hand landmarker model ---
MODEL_PATH = "models/hand_landmarker.task"  # relative to the project root
NUM_HANDS = 1
MIN_HAND_DETECTION_CONFIDENCE = 0.5
MIN_HAND_PRESENCE_CONFIDENCE = 0.5
MIN_TRACKING_CONFIDENCE = 0.5

# --- Cursor movement ---
# Fraction of the frame cut off each side. The box left over maps to the full screen.
ACTIVE_BOX_MARGIN_X = 0.25
ACTIVE_BOX_MARGIN_Y = 0.25
# 5 = index knuckle. It barely moves during a pinch, so clicks land where you aimed.
CURSOR_LANDMARK = 5
# Cursor smoothing adapts to speed: strong when the hand is nearly still, light when fast.
CURSOR_MIN_CUTOFF_HZ = 0.8  # lower = steadier when still, but slower to settle
CURSOR_SPEED_GAIN = 6.0  # higher = less lag in fast moves, but more jitter
CURSOR_SPEED_CUTOFF_HZ = 1.0  # smoothing of the speed estimate itself
CURSOR_FILTER_RESET_SECONDS = 0.2  # start fresh after a pause this long

# --- Poses ---
FINGER_EXTENDED_RATIO = 1.1  # wrist-to-tip / wrist-to-middle-joint
POSE_DEBOUNCE_FRAMES = 2  # frames a pose must persist before it acts

# --- Pinches (hysteresis: close below CLOSE, open only above OPEN) ---
PINCH_CLOSE_RATIO = 0.25
PINCH_OPEN_RATIO = 0.40
PINCH_CLOSE_FRAMES = 2
PINCH_OPEN_FRAMES = 2
# Fingertip-to-knuckle ratio. Rejects fists and a thumb resting on a curled finger.
# Not needed when the ring or pinky finger is up, since the hand is clearly open.
PINCH_MIN_REACH = 0.5
# If both fingers touch the thumb, it is a middle pinch unless index is closer by this much.
PINCH_MIDDLE_BIAS = 0.10
CLICK_COOLDOWN_SECONDS = 0.25  # after a pinch ends, before another can start
DOUBLE_CLICK_MAX_SECONDS = 1.20  # a middle pinch held longer than this is ignored
DOUBLE_CLICK_MAX_TRAVEL = 0.06  # and so is one where the hand moves (fraction of active box)

# --- Right-click (thumb + ring finger pinch) ---
RIGHT_CLICK_MAX_SECONDS = 1.20
RIGHT_CLICK_MAX_TRAVEL = 0.06

# --- Zoom (thumb + pinky pinch) ---
ZOOM_HOLD_SECONDS = 0.50  # hold this long for zoom out; quicker = zoom in

# --- Drag ---
# A drag needs both: held this long, and moved this far (fraction of the active box).
# A pinch that stays still is a click, however long it lasts.
DRAG_HOLD_SECONDS = 0.50
DRAG_MOVE_THRESHOLD = 0.06
DRAG_OPEN_RATIO = 0.55  # wider than PINCH_OPEN_RATIO so windows do not drop
DRAG_OPEN_FRAMES = 4
TRACKING_LOST_GRACE_SECONDS = 0.5  # keep holding through brief tracking dropouts

# --- Scroll ---
SCROLL_STEPS_PER_FRAME_HEIGHT = 40  # wheel notches for moving the full frame height

# --- Navigation (three-finger flick) ---
NAV_FLICK_THRESHOLD = 15  # sensitivity for horizontal flick detection

# --- Legacy: no code reads these. Kept because AGENTS.md says never remove constants. ---
LANDRMARKER_OUTPUT_MODE = "landmask"
LANDMARK_SMOOTHING_ALPHA = 0.6
PINCH_SMOOTHING_ALPHA = 0.3
PINCH_DISTANCE_THRESHOLD = 0.05
PINCH_DEBOUNCE_FRAMES = 3
PINCH_COOLDOWN_SECONDS = 1.0
GESTURE_COOLDOWN_BASE_MS = 1000
MOUSE_MOVE_SMOOTHING = True
MOUSE_ACCELERATION = 2.0
MAX_MOUSE_DELTA = 100
