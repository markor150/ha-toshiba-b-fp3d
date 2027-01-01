"""Switches controlling automatic symbol sizing and code centering."""
from __future__ import annotations

from homeassistant.components.switch import SwitchEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant

from .const import DEFAULT_BARCODE_AUTO_SIZE, DEFAULT_CENTER_CODES, DEFAULT_QR_AUTO_SIZE, DOMAIN
from .coordinator import ToshibaCoordinator


SWITCHES = (
    ("qr_auto_size", "Automatyczny rozmiar QR", "mdi:qrcode"),
    ("barcode_auto_size", "Automatyczny rozmiar CODE128", "mdi:barcode"),
    ("center_codes", "Wyśrodkuj kody", "mdi:align-horizontal-center"),
)
DEFAULTS = {
    "qr_auto_size": DEFAULT_QR_AUTO_SIZE,
    "barcode_auto_size": DEFAULT_BARCODE_AUTO_SIZE,
    "center_codes": DEFAULT_CENTER_CODES,
}


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry, async_add_entities) -> None:
    coordinator: ToshibaCoordinator = hass.data[DOMAIN][entry.entry_id]["coordinator"]
    async_add_entities([ToshibaPrintSwitch(coordinator, entry.data["address"], *item) for item in SWITCHES])


class ToshibaPrintSwitch(SwitchEntity):
    """Persistent printer setting switch."""

    _attr_has_entity_name = True

    def __init__(self, coordinator: ToshibaCoordinator, address: str, key: str, name: str, icon: str) -> None:
        self.coordinator = coordinator
        self.key = key
        self._attr_name = name
        self._attr_icon = icon
        self._attr_unique_id = f"{address}_{key}"
        self._attr_device_info = coordinator.device_info

    @property
    def is_on(self) -> bool:
        return bool(self.coordinator.draft.get(self.key, DEFAULTS[self.key]))

    async def async_turn_on(self, **kwargs) -> None:
        await self.coordinator.async_set_draft_value(self.key, True)
        self.async_write_ha_state()

    async def async_turn_off(self, **kwargs) -> None:
        await self.coordinator.async_set_draft_value(self.key, False)
        self.async_write_ha_state()
