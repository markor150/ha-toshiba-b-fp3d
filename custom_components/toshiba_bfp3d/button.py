"""Native action buttons for Toshiba B-FP3D."""
from __future__ import annotations

from homeassistant.components.button import ButtonEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant

from .const import DOMAIN
from .coordinator import ToshibaCoordinator


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry, async_add_entities) -> None:
    coordinator: ToshibaCoordinator = hass.data[DOMAIN][entry.entry_id]["coordinator"]
    async_add_entities([
        ToshibaPrintButton(coordinator, entry.data["address"], "print", "Drukuj etykietę", "mdi:printer"),
        ToshibaPrintButton(coordinator, entry.data["address"], "qr", "Drukuj QR", "mdi:qrcode"),
        ToshibaPrintButton(coordinator, entry.data["address"], "code128", "Drukuj CODE128", "mdi:barcode"),
        ToshibaPrintButton(coordinator, entry.data["address"], "test", "Drukuj test", "mdi:printer-check"),
    ])


class ToshibaPrintButton(ButtonEntity):
    """Run the selected print operation using the saved editor values."""

    _attr_has_entity_name = True

    def __init__(self, coordinator: ToshibaCoordinator, address: str,
                 action: str, name: str, icon: str) -> None:
        self.coordinator = coordinator
        self.action = action
        self._attr_name = name
        self._attr_icon = icon
        self._attr_unique_id = f"{address}_{action}_button"
        self._attr_device_info = coordinator.device_info

    async def async_press(self) -> None:
        if self.action == "test":
            await self.coordinator.async_print_text("TOSHIBA B-FP3D\nTEST", 5, 10, 8, "H")
        elif self.action == "qr":
            await self.coordinator.async_print_draft("qr")
        elif self.action == "code128":
            await self.coordinator.async_print_draft("code128")
        else:
            await self.coordinator.async_print_draft()
        self.async_write_ha_state()
