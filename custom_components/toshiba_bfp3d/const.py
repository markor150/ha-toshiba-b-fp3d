"""Constants for Toshiba B-FP3D."""
from datetime import timedelta

DOMAIN = "toshiba_bfp3d"
DEFAULT_ADDRESS = "00:16:A4:0B:99:C1"

UUID_SERVICE = "5918f000-34de-11e5-a151-feff819cdc9f"
UUID_WRITE = "5918f001-34de-11e5-a151-feff819cdc9f"
UUID_NOTIFY = "5918f002-34de-11e5-a151-feff819cdc9f"
UUID_INDICATE = "5918f003-34de-11e5-a151-feff819cdc9f"

STATUS_REQUEST = b"\x1bWS\n\x00"

DEFAULT_LABEL_WIDTH_MM = 70.0
DEFAULT_LABEL_LENGTH_MM = 80.0
DEFAULT_LABEL_GAP_MM = 3.0
DEFAULT_X_MM = 5.0
DEFAULT_Y_MM = 10.0
DEFAULT_LINE_SPACING_MM = 8.0
# In automatic mode these are maximum sizes; the renderer selects the largest
# module that fits the label while preserving a four-module QR quiet zone.
DEFAULT_QR_CELL_DOTS = 20
DEFAULT_QR_MIN_CELL_DOTS = 4
DEFAULT_QR_AUTO_SIZE = True
DEFAULT_QR_ECC = "Q"
DEFAULT_BARCODE_MODULE_DOTS = 6
DEFAULT_BARCODE_AUTO_SIZE = True
DEFAULT_CENTER_CODES = True
DEFAULT_BARCODE_HEIGHT_MM = 30.0
DOTS_PER_MM = 203.0 / 25.4

# QR Model 2 byte-mode capacities (ASCII payload) for ECC L/M/Q/H, versions 1-40.
# Byte mode is intentionally used for the estimate; the printer may choose a more
# compact numeric/alphanumeric mode, so this estimate errs on the safe side.
QR_BYTE_CAPACITY = {
    "L": (17, 32, 53, 78, 106, 134, 154, 192, 230, 271, 321, 367, 425, 458, 520, 586, 644, 718, 792, 858, 929, 1003, 1091, 1171, 1273, 1367, 1465, 1528, 1628, 1732, 1840, 1952, 2068, 2188, 2303, 2431, 2563, 2699, 2809, 2953),
    "M": (14, 26, 42, 62, 84, 106, 122, 152, 180, 213, 251, 287, 331, 362, 412, 450, 504, 560, 624, 666, 711, 779, 857, 911, 997, 1059, 1125, 1190, 1264, 1370, 1452, 1538, 1628, 1722, 1809, 1911, 1989, 2099, 2213, 2331),
    "Q": (11, 20, 32, 46, 60, 74, 86, 108, 130, 151, 177, 203, 241, 258, 292, 322, 364, 394, 442, 482, 509, 565, 611, 661, 715, 751, 805, 868, 908, 982, 1030, 1112, 1168, 1228, 1283, 1351, 1423, 1499, 1579, 1663),
    "H": (7, 14, 24, 34, 44, 58, 64, 84, 98, 119, 137, 155, 177, 194, 220, 250, 280, 310, 338, 382, 403, 439, 461, 511, 535, 593, 625, 658, 698, 742, 790, 842, 898, 958, 983, 1051, 1093, 1139, 1219, 1273),
}
DEFAULT_FONT = "H"
DEFAULT_PRINT_MODE = "text"
LEGACY_DRAFT_LINE_COUNT = 8  # Used only when migrating v4 saved drafts.
MAX_PRINT_LINES = 20
MAX_TEXT_LENGTH = 3000

FONT_OPTIONS = {
    "A": "Times Roman Medium 12 pt",
    "B": "Times Roman Medium 15 pt",
    "C": "Times Roman Bold 15 pt",
    "D": "Times Roman Bold 18 pt",
    "E": "Times Roman Bold 21 pt",
    "F": "Times Roman Italic 18 pt",
    "G": "Helvetica Medium 9 pt",
    "H": "Helvetica Medium 15 pt",
    "I": "Helvetica Medium 18 pt",
    "J": "Helvetica Bold 18 pt",
    "K": "Helvetica Bold 21 pt",
    "L": "Helvetica Italic 18 pt",
    "M": "Presentation Bold 27 pt",
    "N": "Letter Gothic Medium 14.3 pt",
    "O": "Prestige Elite Medium 10.5 pt",
    "P": "Prestige Elite Bold 15 pt",
    "Q": "Courier Medium 15 pt",
    "R": "Courier Bold 18 pt",
    "S": "OCR-A 12 pt",
    "T": "OCR-B 12 pt",
}

# Conservative average character widths in mm at 1x built-in font size.
# Automatic wrapping intentionally errs on the safe side to avoid clipping.
FONT_CHAR_WIDTH_MM = {
    "A": 2.5, "B": 3.0, "C": 3.0, "D": 3.4, "E": 3.9,
    "F": 3.4, "G": 1.8, "H": 2.8, "I": 3.2, "J": 3.2,
    "K": 3.8, "L": 3.2, "M": 4.8, "N": 2.7, "O": 2.3,
    "P": 2.8, "Q": 2.8, "R": 3.2, "S": 2.4, "T": 2.4,
}

PRINT_MODES = {
    "text": "Tekst",
    "qr": "QR Code",
    "code128": "CODE128",
}

UPDATE_INTERVAL = timedelta(seconds=60)
BLE_CONNECT_TIMEOUT = 20
STATUS_TIMEOUT = 4
PRINT_STATUS_TIMEOUT = 25
BLE_CHUNK_SIZE = 20
BLE_CHUNK_DELAY = 0.015
