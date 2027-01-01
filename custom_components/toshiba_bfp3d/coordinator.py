"""BLE communication, persistent draft settings and TPCL rendering for Toshiba B-FP3D."""
from __future__ import annotations

import asyncio
import logging
import math
import textwrap
import unicodedata
from datetime import datetime, timezone
from typing import Any

from bleak import BleakClient
from bleak_retry_connector import establish_connection

from homeassistant.components import bluetooth
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.storage import Store
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .const import (
    BLE_CHUNK_DELAY,
    BLE_CHUNK_SIZE,
    BLE_CONNECT_TIMEOUT,
    DEFAULT_BARCODE_AUTO_SIZE,
    DEFAULT_BARCODE_HEIGHT_MM,
    DEFAULT_BARCODE_MODULE_DOTS,
    DEFAULT_CENTER_CODES,
    DEFAULT_FONT,
    DEFAULT_LABEL_GAP_MM,
    DEFAULT_LABEL_LENGTH_MM,
    DEFAULT_LABEL_WIDTH_MM,
    DEFAULT_LINE_SPACING_MM,
    DEFAULT_PRINT_MODE,
    DEFAULT_QR_AUTO_SIZE,
    DEFAULT_QR_CELL_DOTS,
    DEFAULT_QR_ECC,
    DEFAULT_QR_MIN_CELL_DOTS,
    DOTS_PER_MM,
    QR_BYTE_CAPACITY,
    DEFAULT_X_MM,
    DEFAULT_Y_MM,
    DOMAIN,
    LEGACY_DRAFT_LINE_COUNT,
    FONT_CHAR_WIDTH_MM,
    FONT_OPTIONS,
    MAX_PRINT_LINES,
    MAX_TEXT_LENGTH,
    PRINT_MODES,
    PRINT_STATUS_TIMEOUT,
    STATUS_REQUEST,
    STATUS_TIMEOUT,
    UUID_INDICATE,
    UUID_NOTIFY,
    UUID_WRITE,
    UPDATE_INTERVAL,
)

_LOGGER = logging.getLogger(__name__)


def parse_status_frame(frame: bytes) -> dict[str, Any] | None:
    """Parse the fixed B-FP status frame observed from the printer."""
    if len(frame) < 13 or frame[0:2] != b"\x01\x02" or frame[-4:] != b"\x03\x04\r\n":
        return None
    try:
        status_code = frame[2:5].decode("ascii")
        unprinted_text = frame[5:9].decode("ascii")
        if not unprinted_text.isdigit():
            return None
    except UnicodeDecodeError:
        return None
    prefix = status_code[:2]
    if prefix == "00":
        state = "Gotowa"
    elif prefix == "02":
        state = "Zajęta"
    elif prefix == "40":
        state = "Wydruk zakończony"
    else:
        state = f"Status {status_code}"
    return {
        "status": state,
        "status_code": status_code,
        "status_prefix": prefix,
        "unprinted_labels": int(unprinted_text),
        "raw_hex": frame.hex(" ").upper(),
        "updated_at": datetime.now(timezone.utc).isoformat(),
    }


def _ascii_payload(value: str, *, field_name: str = "Dane") -> str:
    """Convert user data to safe printable ASCII without TPCL control bytes."""
    if not isinstance(value, str):
        raise HomeAssistantError(f"{field_name} muszą być tekstem.")
    replacements = str.maketrans({
        "ą": "a", "ć": "c", "ę": "e", "ł": "l", "ń": "n",
        "ó": "o", "ś": "s", "ź": "z", "ż": "z",
        "Ą": "A", "Ć": "C", "Ę": "E", "Ł": "L", "Ń": "N",
        "Ó": "O", "Ś": "S", "Ź": "Z", "Ż": "Z",
    })
    value = unicodedata.normalize("NFKD", value.translate(replacements))
    value = value.encode("ascii", errors="ignore").decode("ascii")
    return "".join(ch for ch in value if 0x20 <= ord(ch) <= 0x7E)


def normalize_print_lines(text: str, font: str, width_mm: float, x_mm: float) -> list[str]:
    """Split and conservatively wrap text into printable lines."""
    if not isinstance(text, str):
        raise HomeAssistantError("Treść etykiety musi być tekstem.")
    if font not in FONT_OPTIONS:
        raise HomeAssistantError("Nieobsługiwany font drukarki Toshiba.")
    available = width_mm - x_mm - 2.0
    chars_per_line = max(1, int(available / FONT_CHAR_WIDTH_MM.get(font, 2.8)))
    raw_lines = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    lines: list[str] = []
    for raw in raw_lines:
        line = " ".join(_ascii_payload(raw, field_name="Treść etykiety").replace("\t", " ").split())
        if not line:
            lines.append("")
        else:
            lines.extend(textwrap.wrap(
                line,
                width=chars_per_line,
                break_long_words=True,
                break_on_hyphens=True,
                replace_whitespace=True,
                drop_whitespace=True,
            ) or [""])
        if len(lines) > MAX_PRINT_LINES:
            raise HomeAssistantError(
                f"Po automatycznym zawinięciu etykieta przekracza {MAX_PRINT_LINES} wierszy."
            )
    if not any(lines):
        raise HomeAssistantError("Treść etykiety jest pusta.")
    if any(len(line) > 255 for line in lines):
        raise HomeAssistantError("Pojedynczy wiersz przekracza limit 255 znaków.")
    return lines


def build_label_size_command(width_mm: float, length_mm: float, gap_mm: float) -> bytes:
    """Build TPCL Label Size Set command (ESC D) in 0.1 mm units."""
    if not 20 <= width_mm <= 72:
        raise HomeAssistantError("Szerokość drukowania musi wynosić 20–72 mm.")
    if not 7 <= length_mm <= 995:
        raise HomeAssistantError("Efektywna długość druku musi wynosić 7–995 mm.")
    if not 3 <= gap_mm <= 7:
        raise HomeAssistantError("Przerwa między etykietami musi wynosić 3–7 mm.")
    pitch_mm = length_mm + gap_mm
    if pitch_mm > 999.9:
        raise HomeAssistantError("Skok etykiety przekracza 999,9 mm.")
    return (
        f"\x1bD{int(round(pitch_mm * 10)):04d},"
        f"{int(round(width_mm * 10)):04d},"
        f"{int(round(length_mm * 10)):04d}\n\x00"
    ).encode("ascii")


def _format_coord(value_mm: float, name: str, digits: int = 4) -> str:
    """Validate and format a TPCL coordinate expressed in tenths of mm."""
    if value_mm < 0 or value_mm > 999.9:
        raise HomeAssistantError(f"Pozycja {name} musi mieścić się w zakresie 0–999,9 mm.")
    return f"{int(round(value_mm * 10)):0{digits}d}"


def build_text_field_commands(
    lines: list[str], x_mm: float, y_mm: float, line_spacing_mm: float, font: str
) -> list[bytes]:
    """Create separate TPCL bitmap-font fields for each text line."""
    if font not in FONT_OPTIONS:
        raise HomeAssistantError("Nieobsługiwana czcionka Toshiba.")
    commands: list[bytes] = []
    for index, line in enumerate(lines):
        if not line:
            continue
        x = _format_coord(x_mm, "X")
        y = _format_coord(y_mm + index * line_spacing_mm, "Y")
        field_no = f"{index:03d}"
        commands.append(
            f"\x1bPC{field_no};{x},{y},1,1,{font},00,B\n\x00".encode("ascii")
        )
        commands.append(f"\x1bRC{field_no};{line}\n\x00".encode("ascii"))
    return commands


def estimate_qr_version(data: str, ecc: str) -> tuple[int, int]:
    """Estimate QR Model 2 version from conservative byte-mode capacity.

    Returns (version, side_modules). A byte-mode estimate can be larger than the
    printer's selected numeric/alphanumeric encoding, which is preferable to
    accidentally sizing a matrix too small.
    """
    if ecc not in QR_BYTE_CAPACITY:
        raise HomeAssistantError("Nieprawidłowy poziom korekcji QR.")
    payload = _ascii_payload(data, field_name="Dane QR").strip()
    if not payload:
        raise HomeAssistantError("Dane QR są puste.")
    byte_length = len(payload.encode("ascii"))
    for version, capacity in enumerate(QR_BYTE_CAPACITY[ecc], start=1):
        if byte_length <= capacity:
            return version, 17 + 4 * version
    raise HomeAssistantError(
        "Dane są zbyt długie dla QR Model 2 przy wybranym poziomie korekcji. "
        "Skróć zawartość lub wybierz niższą korekcję."
    )


def _qr_layout(
    data: str, width_mm: float, length_mm: float, x_margin_mm: float,
    y_margin_mm: float, max_cell_dots: int, ecc: str, auto_size: bool, centered: bool,
) -> dict[str, float | int]:
    """Choose a readable QR module size and reserve the mandatory quiet zone."""
    if not 2 <= max_cell_dots <= 52:
        raise HomeAssistantError("Maksymalny moduł QR musi wynosić 2–52 punkty.")
    if not (0 <= x_margin_mm < width_mm / 2 and 0 <= y_margin_mm < length_mm / 2):
        raise HomeAssistantError("Margines QR musi pozostawiać miejsce na kod.")
    version, matrix_modules = estimate_qr_version(data, ecc)
    total_modules = matrix_modules + 8  # 4-module quiet zone on each edge
    usable_width_mm = width_mm if centered else width_mm - 2 * x_margin_mm
    usable_height_mm = length_mm if centered else length_mm - 2 * y_margin_mm
    usable_w_dots = int(usable_width_mm * DOTS_PER_MM)
    usable_h_dots = int(usable_height_mm * DOTS_PER_MM)
    fit_cell_dots = min(usable_w_dots, usable_h_dots) // total_modules
    if auto_size:
        cell_dots = min(max_cell_dots, fit_cell_dots)
        if cell_dots < DEFAULT_QR_MIN_CELL_DOTS:
            raise HomeAssistantError(
                f"QR jest zbyt gęsty, aby wydrukować go czytelnie na tej etykiecie "
                f"(maksymalnie {fit_cell_dots} dots/moduł, minimum {DEFAULT_QR_MIN_CELL_DOTS}). "
                "Skróć dane QR albo zwiększ etykietę."
            )
    else:
        cell_dots = max_cell_dots
        if cell_dots > fit_cell_dots:
            raise HomeAssistantError(
                f"QR nie mieści się na etykiecie przy {cell_dots} dots. "
                f"Maksymalnie można ustawić {fit_cell_dots} dots."
            )
    quiet_zone_mm = 4 * cell_dots / DOTS_PER_MM
    matrix_mm = matrix_modules * cell_dots / DOTS_PER_MM
    total_mm = total_modules * cell_dots / DOTS_PER_MM
    if centered:
        origin_x = (width_mm - matrix_mm) / 2
        origin_y = (length_mm - matrix_mm) / 2
    else:
        origin_x = x_margin_mm + quiet_zone_mm
        origin_y = y_margin_mm + quiet_zone_mm
    if origin_x + matrix_mm + quiet_zone_mm > width_mm + 0.05:
        raise HomeAssistantError("QR nie mieści się w szerokości etykiety z marginesem ochronnym.")
    if origin_y + matrix_mm + quiet_zone_mm > length_mm + 0.05:
        raise HomeAssistantError("QR nie mieści się na długości etykiety z marginesem ochronnym.")
    return {
        "version": version, "matrix_modules": matrix_modules, "cell_dots": cell_dots,
        "matrix_mm": round(matrix_mm, 2), "total_mm": round(total_mm, 2),
        "quiet_zone_mm": round(quiet_zone_mm, 2),
        "x_mm": round(origin_x, 1), "y_mm": round(origin_y, 1),
    }


def estimate_code128_modules(data: str) -> int:
    """Conservative Code 128 width in modules, including 10-module quiet zones."""
    clean = _ascii_payload(data, field_name="Dane CODE128").strip()
    if clean.isdigit():
        data_codewords = math.ceil(len(clean) / 2) + (1 if len(clean) % 2 else 0)
    else:
        data_codewords = len(clean)
    return 11 * (data_codewords + 2) + 13 + 20


def _code128_layout(
    data: str, width_mm: float, length_mm: float, x_margin_mm: float,
    y_mm: float, max_module_dots: int, height_mm: float, auto_size: bool, centered: bool,
) -> dict[str, float | int]:
    """Choose CODE128 module width, retaining quiet zones and centering when requested."""
    if not 1 <= max_module_dots <= 15:
        raise HomeAssistantError("Maksymalny moduł CODE128 musi wynosić 1–15 punktów.")
    if not 0 <= x_margin_mm < width_mm / 2:
        raise HomeAssistantError("Margines X CODE128 musi pozostawiać miejsce na kod.")
    if not centered and y_mm < 0:
        raise HomeAssistantError("Pozycja Y CODE128 nie może być ujemna.")
    modules = estimate_code128_modules(data)
    usable_width_mm = width_mm if centered else width_mm - 2 * x_margin_mm
    usable_width_dots = int(usable_width_mm * DOTS_PER_MM)
    fit_module_dots = usable_width_dots // modules
    if auto_size:
        module_dots = min(max_module_dots, fit_module_dots)
        if module_dots < 2:
            raise HomeAssistantError(
                f"CODE128 jest zbyt szeroki. Przy tych danych zmieści się moduł {fit_module_dots} dots, "
                "a automatyczny tryb wymaga co najmniej 2 dots. Skróć kod."
            )
    else:
        module_dots = max_module_dots
        if module_dots > fit_module_dots:
            raise HomeAssistantError(
                f"CODE128 nie mieści się przy {module_dots} dots. Maksymalnie można ustawić {fit_module_dots} dots."
            )
    if not 1 <= height_mm <= 100:
        raise HomeAssistantError("Wysokość CODE128 musi wynosić 1–100 mm.")
    if height_mm > length_mm:
        raise HomeAssistantError("Wysokość CODE128 jest większa od długości etykiety.")
    total_width_mm = modules * module_dots / DOTS_PER_MM
    quiet_zone_mm = 10 * module_dots / DOTS_PER_MM
    bars_width_mm = total_width_mm - 2 * quiet_zone_mm
    if centered:
        origin_x = (width_mm - total_width_mm) / 2 + quiet_zone_mm
        origin_y = (length_mm - height_mm) / 2
    else:
        origin_x = x_margin_mm + quiet_zone_mm
        origin_y = y_mm
    if origin_x + bars_width_mm + quiet_zone_mm > width_mm + 0.05:
        raise HomeAssistantError("CODE128 nie mieści się w szerokości etykiety.")
    if origin_y + height_mm > length_mm + 0.05:
        raise HomeAssistantError("CODE128 nie mieści się na długości etykiety.")
    return {
        "module_dots": module_dots, "modules": modules,
        "total_width_mm": round(total_width_mm, 2),
        "bars_width_mm": round(bars_width_mm, 2),
        "quiet_zone_mm": round(quiet_zone_mm, 2),
        "height_mm": height_mm,
        "x_mm": round(origin_x, 1), "y_mm": round(origin_y, 1),
    }


def build_qr_command(
    data: str,
    x_mm: float,
    y_mm: float,
    cell_dots: int = DEFAULT_QR_CELL_DOTS,
    ecc: str = DEFAULT_QR_ECC,
    rotation: int = 0,
) -> bytes:
    """Build native TPCL QR format command for B-FP series."""
    payload = _ascii_payload(data, field_name="Dane QR").strip()
    if not payload:
        raise HomeAssistantError("Dane QR są puste.")
    if len(payload) > 1200:
        raise HomeAssistantError("Dane QR są zbyt długie (maksymalnie 1200 znaków w tym panelu).")
    if not 2 <= cell_dots <= 52:
        raise HomeAssistantError("Rozmiar modułu QR musi wynosić 2–52 punkty.")
    if ecc not in {"L", "M", "Q", "H"}:
        raise HomeAssistantError("Nieprawidłowy poziom korekcji QR.")
    if rotation not in {0, 1, 2, 3}:
        raise HomeAssistantError("Obrót QR musi wynosić 0, 1, 2 lub 3.")
    x = _format_coord(x_mm, "X")
    y = _format_coord(y_mm, "Y")
    # Select QR Model 2 explicitly; the B-FP3D product specification lists Model 2.
    # B-FP TPCL: XB<no>; x,y,T,<ECC>,<cell-dots>,A,<rotation>,M2=payload
    return f"\x1bXB00;{x},{y},T,{ecc},{cell_dots:02d},A,{rotation},M2={payload}\n\x00".encode("ascii")


def build_code128_command(
    data: str,
    x_mm: float,
    y_mm: float,
    module_dots: int = DEFAULT_BARCODE_MODULE_DOTS,
    height_mm: float = DEFAULT_BARCODE_HEIGHT_MM,
    rotation: int = 0,
) -> bytes:
    """Build native TPCL CODE128 format command for B-FP series."""
    payload = _ascii_payload(data, field_name="Dane CODE128").strip()
    if not payload:
        raise HomeAssistantError("Dane CODE128 są puste.")
    if len(payload) > 126:
        raise HomeAssistantError("CODE128 obsługuje w tej integracji maksymalnie 126 znaków.")
    if not 1 <= module_dots <= 15:
        raise HomeAssistantError("Szerokość modułu CODE128 musi wynosić 1–15 punktów.")
    if not 1 <= height_mm <= 100:
        raise HomeAssistantError("Wysokość CODE128 musi wynosić 1–100 mm.")
    if rotation not in {0, 1, 2, 3}:
        raise HomeAssistantError("Obrót kodu musi wynosić 0, 1, 2 lub 3.")
    x = _format_coord(x_mm, "X")
    y = _format_coord(y_mm, "Y")
    height = int(round(height_mm * 10))
    # Type 9 = CODE128 auto code selection, check digit type 1 = no user-specified digit.
    return (
        f"\x1bXB00;{x},{y},9,1,{module_dots:02d},{rotation},{height:04d}={payload}\n\x00"
    ).encode("ascii")


class ToshibaCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    """Poll printer status and render/issue labels for one Toshiba B-FP3D."""

    def __init__(self, hass: HomeAssistant, address: str,
                 label_width_mm: float = DEFAULT_LABEL_WIDTH_MM,
                 label_length_mm: float = DEFAULT_LABEL_LENGTH_MM,
                 label_gap_mm: float = DEFAULT_LABEL_GAP_MM) -> None:
        super().__init__(hass, _LOGGER, name=f"{DOMAIN}_{address}", update_interval=UPDATE_INTERVAL)
        self.address = address
        self.label_width_mm = float(label_width_mm)
        self.label_length_mm = float(label_length_mm)
        self.label_gap_mm = float(label_gap_mm)
        self._io_lock = asyncio.Lock()
        self.last_print: dict[str, Any] | None = None
        self._store = Store(hass, 1, f"{DOMAIN}_{address.replace(':', '').lower()}_draft")
        self.draft: dict[str, Any] = {
            "schema_version": 5,
            "text": "",
            "code_data": "",
            "mode": DEFAULT_PRINT_MODE,
            "font": DEFAULT_FONT,
            "x_mm": DEFAULT_X_MM,
            "y_mm": DEFAULT_Y_MM,
            "line_spacing_mm": DEFAULT_LINE_SPACING_MM,
            "qr_cell_dots": DEFAULT_QR_CELL_DOTS,
            "qr_auto_size": DEFAULT_QR_AUTO_SIZE,
            "qr_ecc": DEFAULT_QR_ECC,
            "barcode_module_dots": DEFAULT_BARCODE_MODULE_DOTS,
            "barcode_auto_size": DEFAULT_BARCODE_AUTO_SIZE,
            "center_codes": DEFAULT_CENTER_CODES,
            "barcode_height_mm": DEFAULT_BARCODE_HEIGHT_MM,
        }

    async def async_load_draft(self) -> None:
        """Restore settings and migrate the v4 eight-line draft to one text value."""
        stored = await self._store.async_load()
        if not isinstance(stored, dict):
            return
        stored_version = int(stored.get("schema_version", 3) or 3)
        for key in self.draft:
            if key != "schema_version" and key in stored:
                self.draft[key] = stored[key]
        # Preserve all previously entered lines, including intentional line breaks.
        if "text" not in stored and isinstance(stored.get("lines"), list):
            old_lines = [str(value) for value in stored["lines"][:LEGACY_DRAFT_LINE_COUNT]]
            self.draft["text"] = "\n".join(old_lines).rstrip("\n")[:MAX_TEXT_LENGTH]
        self.draft["text"] = str(self.draft.get("text", ""))[:MAX_TEXT_LENGTH]
        # Migrate the old v3 defaults (QR=3 dots, CODE128=2 dots) to v4 ceilings.
        if stored_version < 4:
            if stored.get("qr_cell_dots") == 3:
                self.draft["qr_cell_dots"] = DEFAULT_QR_CELL_DOTS
            if stored.get("barcode_module_dots") == 2:
                self.draft["barcode_module_dots"] = DEFAULT_BARCODE_MODULE_DOTS
            if stored.get("barcode_height_mm") == 20:
                self.draft["barcode_height_mm"] = DEFAULT_BARCODE_HEIGHT_MM
        self.draft["schema_version"] = 5
        self.draft.pop("lines", None)
        if self.draft.get("mode") not in PRINT_MODES:
            self.draft["mode"] = DEFAULT_PRINT_MODE
        if self.draft.get("font") not in FONT_OPTIONS:
            self.draft["font"] = DEFAULT_FONT
        for key, default in (("qr_auto_size", DEFAULT_QR_AUTO_SIZE),
                             ("barcode_auto_size", DEFAULT_BARCODE_AUTO_SIZE),
                             ("center_codes", DEFAULT_CENTER_CODES)):
            self.draft[key] = bool(self.draft.get(key, default))
        if stored_version < 5:
            await self.async_save_draft()

    async def async_save_draft(self) -> None:
        """Persist current editor values in Home Assistant storage."""
        await self._store.async_save(self.draft)

    async def async_set_draft_value(self, key: str, value: Any) -> None:
        allowed = {
            "text", "code_data", "mode", "font", "x_mm", "y_mm", "line_spacing_mm",
            "qr_cell_dots", "qr_auto_size", "qr_ecc", "barcode_module_dots",
            "barcode_auto_size", "center_codes", "barcode_height_mm",
        }
        if key not in allowed:
            raise HomeAssistantError("Nieznany parametr etykiety.")
        if key == "text":
            value = str(value)[:MAX_TEXT_LENGTH]
        self.draft[key] = value
        await self.async_save_draft()
        # Update the preview sensor immediately after an editor or setting change.
        self.async_update_listeners()

    def preview_attributes(self) -> dict[str, Any]:
        """Return the same calculated layout used by the printer for the preview card."""
        mode = str(self.draft.get("mode", DEFAULT_PRINT_MODE))
        attrs: dict[str, Any] = {
            "mode": mode,
            "mode_label": PRINT_MODES.get(mode, mode),
            "label_width_mm": self.label_width_mm,
            "label_length_mm": self.label_length_mm,
            "label_gap_mm": self.label_gap_mm,
            "text": str(self.draft.get("text", "")),
            "code_data": str(self.draft.get("code_data", "")),
            "x_mm": float(self.draft.get("x_mm", DEFAULT_X_MM)),
            "y_mm": float(self.draft.get("y_mm", DEFAULT_Y_MM)),
            "font": str(self.draft.get("font", DEFAULT_FONT)),
            "line_spacing_mm": float(self.draft.get("line_spacing_mm", DEFAULT_LINE_SPACING_MM)),
            "fits": False,
            "preview_lines": [],
        }
        try:
            if mode == "text":
                lines = normalize_print_lines(
                    attrs["text"], attrs["font"], self.label_width_mm, attrs["x_mm"]
                )
                spacing = attrs["line_spacing_mm"]
                last_baseline = attrs["y_mm"] + (len(lines) - 1) * spacing
                if last_baseline >= self.label_length_mm:
                    raise HomeAssistantError(
                        f"Tekst zajmuje {len(lines)} wierszy i nie mieści się na etykiecie "
                        f"o długości {self.label_length_mm:g} mm."
                    )
                attrs.update({
                    "preview_lines": lines,
                    "line_count": len(lines),
                    "estimated_last_line_y_mm": round(last_baseline, 2),
                    "fits": True,
                    "message": f"{len(lines)} wierszy — tekst mieści się na etykiecie",
                })
            elif mode == "qr":
                layout = _qr_layout(
                    attrs["code_data"], self.label_width_mm, self.label_length_mm,
                    attrs["x_mm"], attrs["y_mm"],
                    int(self.draft.get("qr_cell_dots", DEFAULT_QR_CELL_DOTS)),
                    str(self.draft.get("qr_ecc", DEFAULT_QR_ECC)),
                    bool(self.draft.get("qr_auto_size", DEFAULT_QR_AUTO_SIZE)),
                    bool(self.draft.get("center_codes", DEFAULT_CENTER_CODES)),
                )
                attrs.update(layout)
                attrs.update({"fits": True, "message": f"QR: moduł {layout['cell_dots']} dots, rozmiar matrycy {layout['matrix_mm']} mm"})
            elif mode == "code128":
                layout = _code128_layout(
                    attrs["code_data"], self.label_width_mm, self.label_length_mm,
                    attrs["x_mm"], attrs["y_mm"],
                    int(self.draft.get("barcode_module_dots", DEFAULT_BARCODE_MODULE_DOTS)),
                    float(self.draft.get("barcode_height_mm", DEFAULT_BARCODE_HEIGHT_MM)),
                    bool(self.draft.get("barcode_auto_size", DEFAULT_BARCODE_AUTO_SIZE)),
                    bool(self.draft.get("center_codes", DEFAULT_CENTER_CODES)),
                )
                attrs.update(layout)
                attrs.update({"fits": True, "message": f"CODE128: moduł {layout['module_dots']} dots, szerokość {layout['total_width_mm']} mm"})
            else:
                raise HomeAssistantError("Nieznany tryb drukowania.")
        except HomeAssistantError as err:
            attrs.update({"fits": False, "message": str(err), "preview_lines": []})
        return attrs

    @property
    def device_info(self):
        return {
            "identifiers": {(DOMAIN, self.address)},
            "name": "Toshiba B-FP3D",
            "manufacturer": "TOSHIBA TEC",
            "model": "B-FP3D",
            "connections": {("bluetooth", self.address)},
        }

    async def _connect(self) -> BleakClient:
        device = bluetooth.async_ble_device_from_address(self.hass, self.address, connectable=True)
        if device is None:
            raise RuntimeError(f"Drukarka {self.address} nie jest obecnie osiągalna przez Bluetooth.")
        return await establish_connection(
            BleakClient, device, f"Toshiba-B-FP3D-{self.address}", timeout=BLE_CONNECT_TIMEOUT
        )

    async def _subscribe(self, client: BleakClient):
        queue: asyncio.Queue[bytes] = asyncio.Queue()
        def callback(sender, data):
            raw = bytes(data)
            _LOGGER.debug("Toshiba BLE RX sender=%s data=%s", sender, raw.hex())
            try:
                queue.put_nowait(raw)
            except asyncio.QueueFull:
                _LOGGER.warning("Toshiba BLE receive queue is full")
        subscribed: list[str] = []
        for uuid in (UUID_NOTIFY, UUID_INDICATE):
            await client.start_notify(uuid, callback)
            subscribed.append(uuid)
        return queue, subscribed

    async def _write_stream(self, client: BleakClient, payload: bytes) -> None:
        for offset in range(0, len(payload), BLE_CHUNK_SIZE):
            await client.write_gatt_char(UUID_WRITE, payload[offset:offset + BLE_CHUNK_SIZE], response=True)
            await asyncio.sleep(BLE_CHUNK_DELAY)

    async def _wait_for_status(self, queue: asyncio.Queue[bytes], timeout: float,
                               expected_prefix: str | None = None) -> dict[str, Any] | None:
        loop = asyncio.get_running_loop()
        deadline = loop.time() + timeout
        while True:
            remaining = deadline - loop.time()
            if remaining <= 0:
                return None
            try:
                raw = await asyncio.wait_for(queue.get(), timeout=remaining)
            except asyncio.TimeoutError:
                return None
            parsed = parse_status_frame(raw)
            if parsed is None:
                continue
            if expected_prefix is not None and parsed["status_prefix"] != expected_prefix:
                continue
            return parsed

    async def _disconnect(self, client: BleakClient | None, subscribed: list[str]) -> None:
        if client is None or not client.is_connected:
            return
        for uuid in subscribed:
            try:
                await client.stop_notify(uuid)
            except Exception:
                _LOGGER.debug("Could not stop notification %s", uuid, exc_info=True)
        try:
            await client.disconnect()
        except Exception:
            _LOGGER.debug("Could not disconnect Toshiba BLE client", exc_info=True)

    async def _async_update_data(self) -> dict[str, Any]:
        async with self._io_lock:
            client = None
            subscribed: list[str] = []
            try:
                client = await self._connect()
                queue, subscribed = await self._subscribe(client)
                while not queue.empty():
                    try:
                        queue.get_nowait()
                    except asyncio.QueueEmpty:
                        break
                await self._write_stream(client, STATUS_REQUEST)
                status = await self._wait_for_status(queue, STATUS_TIMEOUT)
                if status is None:
                    raise UpdateFailed("Drukarka nie odesłała ramki statusowej.")
                status["label_size"] = self.label_size
                if self.last_print:
                    status["last_print"] = self.last_print
                return status
            except Exception as err:
                raise UpdateFailed(f"Nie można odczytać statusu Toshiba: {err}") from err
            finally:
                await self._disconnect(client, subscribed)

    @property
    def label_size(self) -> dict[str, float]:
        return {
            "width_mm": self.label_width_mm,
            "length_mm": self.label_length_mm,
            "gap_mm": self.label_gap_mm,
            "pitch_mm": self.label_length_mm + self.label_gap_mm,
        }

    async def async_print_text(self, text: str, x_mm: float = DEFAULT_X_MM,
                               y_mm: float = DEFAULT_Y_MM,
                               line_spacing_mm: float = DEFAULT_LINE_SPACING_MM,
                               font: str = DEFAULT_FONT,
                               auto_wrap: bool = True) -> dict[str, Any]:
        if font not in FONT_OPTIONS:
            raise HomeAssistantError("Nieobsługiwana czcionka Toshiba.")
        if not (0 <= x_mm < self.label_width_mm and 0 <= y_mm < self.label_length_mm):
            raise HomeAssistantError("Pozycja tekstu musi mieścić się w obszarze etykiety.")
        if not 2 <= line_spacing_mm <= 50:
            raise HomeAssistantError("Odstęp między wierszami musi wynosić 2–50 mm.")
        if auto_wrap:
            lines = normalize_print_lines(text, font, self.label_width_mm, x_mm)
        else:
            lines = [_ascii_payload(line) for line in text.replace("\r", "").split("\n")]
        if not lines or len(lines) > MAX_PRINT_LINES:
            raise HomeAssistantError(f"Liczba wierszy musi wynosić 1–{MAX_PRINT_LINES}.")
        if any(len(line) > 255 for line in lines):
            raise HomeAssistantError("Pojedynczy wiersz przekracza limit 255 znaków.")
        last_line_y = y_mm + (len(lines) - 1) * line_spacing_mm
        if last_line_y >= self.label_length_mm:
            max_lines = max(0, int((self.label_length_mm - y_mm - 0.01) // line_spacing_mm) + 1)
            raise HomeAssistantError(
                f"Tekst wymaga {len(lines)} wierszy, a na etykiecie mieści się około {max_lines}. "
                "Zmień długość etykiety, zmniejsz odstęp wierszy albo skróć tekst."
            )
        commands = build_text_field_commands(lines, x_mm, y_mm, line_spacing_mm, font)
        return await self._async_print_commands(commands, {
            "mode": "text", "text": "\n".join(lines), "line_count": sum(bool(x) for x in lines),
            "font": font, "line_spacing_mm": line_spacing_mm,
        })

    async def async_print_qr(
        self, data: str, x_mm: float = DEFAULT_X_MM, y_mm: float = DEFAULT_Y_MM,
        cell_dots: int = DEFAULT_QR_CELL_DOTS, ecc: str = DEFAULT_QR_ECC,
        auto_size: bool = True, centered: bool = True,
    ) -> dict[str, Any]:
        layout = _qr_layout(
            data, self.label_width_mm, self.label_length_mm, x_mm, y_mm,
            cell_dots, ecc, auto_size, centered,
        )
        command = build_qr_command(
            data, float(layout["x_mm"]), float(layout["y_mm"]),
            int(layout["cell_dots"]), ecc,
        )
        return await self._async_print_commands([command], {
            "mode": "qr", "data": _ascii_payload(data).strip(), "ecc": ecc,
            "auto_size": auto_size, "centered": centered, **layout,
        })

    async def async_print_code128(
        self, data: str, x_mm: float = DEFAULT_X_MM, y_mm: float = DEFAULT_Y_MM,
        module_dots: int = DEFAULT_BARCODE_MODULE_DOTS,
        height_mm: float = DEFAULT_BARCODE_HEIGHT_MM,
        auto_size: bool = True, centered: bool = True,
    ) -> dict[str, Any]:
        clean_data = _ascii_payload(data, field_name="Dane CODE128").strip()
        if not clean_data:
            raise HomeAssistantError("Dane CODE128 są puste.")
        if len(clean_data) > 126:
            raise HomeAssistantError("CODE128 obsługuje w tej integracji maksymalnie 126 znaków.")
        layout = _code128_layout(
            clean_data, self.label_width_mm, self.label_length_mm, x_mm, y_mm,
            module_dots, height_mm, auto_size, centered,
        )
        command = build_code128_command(
            clean_data, float(layout["x_mm"]), float(layout["y_mm"]),
            int(layout["module_dots"]), float(layout["height_mm"]),
        )
        return await self._async_print_commands([command], {
            "mode": "code128", "data": clean_data, "auto_size": auto_size,
            "centered": centered, **layout,
        })

    async def async_print_draft(self, mode_override: str | None = None) -> dict[str, Any]:
        mode = mode_override or self.draft.get("mode", DEFAULT_PRINT_MODE)
        x = float(self.draft.get("x_mm", DEFAULT_X_MM))
        y = float(self.draft.get("y_mm", DEFAULT_Y_MM))
        if mode == "text":
            text = str(self.draft.get("text", ""))
            return await self.async_print_text(
                text, x, y,
                float(self.draft.get("line_spacing_mm", DEFAULT_LINE_SPACING_MM)),
                str(self.draft.get("font", DEFAULT_FONT)),
                auto_wrap=True,
            )
        data = str(self.draft.get("code_data", ""))
        if mode == "qr":
            return await self.async_print_qr(
                data, x, y, int(self.draft.get("qr_cell_dots", DEFAULT_QR_CELL_DOTS)),
                str(self.draft.get("qr_ecc", DEFAULT_QR_ECC)),
                bool(self.draft.get("qr_auto_size", DEFAULT_QR_AUTO_SIZE)),
                bool(self.draft.get("center_codes", DEFAULT_CENTER_CODES)),
            )
        if mode == "code128":
            return await self.async_print_code128(
                data, x, y,
                int(self.draft.get("barcode_module_dots", DEFAULT_BARCODE_MODULE_DOTS)),
                float(self.draft.get("barcode_height_mm", DEFAULT_BARCODE_HEIGHT_MM)),
                bool(self.draft.get("barcode_auto_size", DEFAULT_BARCODE_AUTO_SIZE)),
                bool(self.draft.get("center_codes", DEFAULT_CENTER_CODES)),
            )
        raise HomeAssistantError("Nieznany tryb drukowania.")

    async def _async_print_commands(self, drawing_commands: list[bytes], summary: dict[str, Any]) -> dict[str, Any]:
        size_command = build_label_size_command(
            self.label_width_mm, self.label_length_mm, self.label_gap_mm
        )
        commands = [size_command, b"\x1bC\n\x00", *drawing_commands,
                    b"\x1bXS;I,0001,0002C1011\n\x00"]
        async with self._io_lock:
            client = None
            subscribed: list[str] = []
            try:
                _LOGGER.info("Connecting to Toshiba %s for print job", self.address)
                client = await self._connect()
                queue, subscribed = await self._subscribe(client)
                while not queue.empty():
                    try:
                        queue.get_nowait()
                    except asyncio.QueueEmpty:
                        break
                await self._write_stream(client, STATUS_REQUEST)
                before = await self._wait_for_status(queue, STATUS_TIMEOUT)
                if before is None:
                    raise HomeAssistantError("Brak statusu drukarki. Nic nie wysłano do druku.")
                if before["status_prefix"] != "00":
                    raise HomeAssistantError(f"Drukarka nie jest gotowa: {before['status']} (kod {before['status_code']}).")
                if before["unprinted_labels"] != 0:
                    raise HomeAssistantError(
                        f"Drukarka ma {before['unprinted_labels']} niewydrukowanych etykiet. Wstrzymano zadanie."
                    )
                for index, command in enumerate(commands, start=1):
                    await self._write_stream(client, command)
                    _LOGGER.debug("Toshiba TPCL command %s/%s sent (%s bytes)", index, len(commands), len(command))
                after = await self._wait_for_status(queue, PRINT_STATUS_TIMEOUT, expected_prefix="40")
                result = {
                    **summary,
                    "result": "completed" if after else "sent_no_confirmation",
                    "status": after,
                    "label_size": self.label_size,
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                }
                self.last_print = result
                _LOGGER.info("Toshiba print job %s: %s", result["result"], summary.get("mode"))
                if after:
                    status_data = dict(self.data or before)
                    status_data.update({
                        "status": "Wydruk zakończony", "status_code": after["status_code"],
                        "status_prefix": after["status_prefix"],
                        "unprinted_labels": after["unprinted_labels"],
                        "raw_hex": after["raw_hex"], "updated_at": after["updated_at"],
                        "last_print": result, "label_size": self.label_size,
                    })
                    self.async_set_updated_data(status_data)
                return result
            except HomeAssistantError:
                raise
            except Exception as err:
                raise HomeAssistantError(f"Błąd komunikacji z Toshiba B-FP3D: {err}") from err
            finally:
                await asyncio.sleep(0.12)
                await self._disconnect(client, subscribed)
