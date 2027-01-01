"""Native text entity for the QR/CODE128 payload."""
from __future__ import annotations

from homeassistant.components.text import TextEntity, TextMode
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant

from .const import DOMAIN
from .coordinator import ToshibaCoordinator


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry, async_add_entities) -> None:
    coordinator: ToshibaCoordinator = hass.data[DOMAIN][entry.entry_id]["coordinator"]
    async_add_entities([ToshibaCodeData(coordinator, entry.data["address"])])


class ToshibaCodeData(TextEntity):
    """Payload used when the selected print mode is QR or CODE128."""

    _attr_has_entity_name = True
    _attr_mode = TextMode.TEXT
    _attr_native_min = 0
    _attr_native_max = 1200
    _attr_name = "Dane kodu QR / CODE128"
    _attr_icon = "mdi:qrcode-edit"

    def __init__(self, coordinator: ToshibaCoordinator, address: str) -> None:
        self.coordinator = coordinator
        self._attr_unique_id = f"{address}_code_data"
        self._attr_device_info = coordinator.device_info

    @property
    def native_value(self) -> str:
        return self.coordinator.draft["code_data"]

    async def async_set_value(self, value: str) -> None:
        await self.coordinator.async_set_draft_value("code_data", value[:1200])
        self.async_write_ha_state()
