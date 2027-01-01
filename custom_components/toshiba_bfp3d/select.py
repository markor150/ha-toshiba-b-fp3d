"""Native select entities for print mode, fonts and QR correction."""
from __future__ import annotations

from homeassistant.components.select import SelectEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant

from .const import DOMAIN, FONT_OPTIONS, PRINT_MODES
from .coordinator import ToshibaCoordinator


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry, async_add_entities) -> None:
    coordinator: ToshibaCoordinator = hass.data[DOMAIN][entry.entry_id]["coordinator"]
    async_add_entities([
        ToshibaSelect(coordinator, entry.data["address"], "mode", "Tryb drukowania", list(PRINT_MODES.values()), "mdi:printer-3d"),
        ToshibaSelect(coordinator, entry.data["address"], "font", "Czcionka", [f"{key} — {label}" for key, label in FONT_OPTIONS.items()], "mdi:format-font"),
        ToshibaSelect(coordinator, entry.data["address"], "qr_ecc", "Korekcja QR", ["L", "M", "Q", "H"], "mdi:qrcode"),
    ])


class ToshibaSelect(SelectEntity):
    """A persistent select setting for one Toshiba printer."""

    _attr_has_entity_name = True

    def __init__(self, coordinator: ToshibaCoordinator, address: str,
                 key: str, name: str, options: list[str], icon: str) -> None:
        self.coordinator = coordinator
        self.key = key
        self._attr_name = name
        self._attr_options = options
        self._attr_icon = icon
        self._attr_unique_id = f"{address}_{key}"
        self._attr_device_info = coordinator.device_info

    @property
    def current_option(self) -> str | None:
        value = str(self.coordinator.draft.get(self.key))
        if self.key == "mode":
            return PRINT_MODES.get(value, value)
        if self.key == "font":
            return f"{value} — {FONT_OPTIONS.get(value, value)}"
        return value

    async def async_select_option(self, option: str) -> None:
        if self.key == "mode":
            option = next((key for key, label in PRINT_MODES.items() if label == option), option)
        if self.key == "font":
            option = str(option).split(" — ", 1)[0]
        if option not in (PRINT_MODES if self.key == "mode" else FONT_OPTIONS if self.key == "font" else ["L", "M", "Q", "H"]):
            return
        await self.coordinator.async_set_draft_value(self.key, option)
        self.async_write_ha_state()
