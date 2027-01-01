"""Native number entities for the Toshiba label editor."""
from __future__ import annotations

from dataclasses import dataclass
from homeassistant.components.number import NumberEntity, NumberMode
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant

from .const import DOMAIN
from .coordinator import ToshibaCoordinator


@dataclass(frozen=True)
class NumberSetting:
    key: str
    name: str
    minimum: float
    maximum: float
    step: float
    unit: str
    icon: str


SETTINGS = (
    NumberSetting("x_mm", "Margines X", 0, 72, 0.5, "mm", "mdi:arrow-left-right"),
    NumberSetting("y_mm", "Margines Y", 0, 995, 0.5, "mm", "mdi:arrow-up-down"),
    NumberSetting("line_spacing_mm", "Odstęp wierszy", 2, 50, 0.5, "mm", "mdi:format-line-spacing"),
    NumberSetting("qr_cell_dots", "Maksymalny moduł QR (auto)", 2, 52, 1, "dots", "mdi:qrcode"),
    NumberSetting("barcode_module_dots", "Maksymalny moduł CODE128 (auto)", 1, 15, 1, "dots", "mdi:barcode"),
    NumberSetting("barcode_height_mm", "Wysokość CODE128", 1, 100, 1, "mm", "mdi:barcode"),
)


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry, async_add_entities) -> None:
    coordinator: ToshibaCoordinator = hass.data[DOMAIN][entry.entry_id]["coordinator"]
    async_add_entities([ToshibaNumber(coordinator, entry.data["address"], setting) for setting in SETTINGS])


class ToshibaNumber(NumberEntity):
    """A persistent per-printer print setting."""

    _attr_has_entity_name = True
    _attr_mode = NumberMode.BOX

    def __init__(self, coordinator: ToshibaCoordinator, address: str, setting: NumberSetting) -> None:
        self.coordinator = coordinator
        self.setting = setting
        self._attr_name = setting.name
        self._attr_icon = setting.icon
        self._attr_unique_id = f"{address}_{setting.key}"
        self._attr_native_min_value = setting.minimum
        self._attr_native_max_value = setting.maximum
        self._attr_native_step = setting.step
        self._attr_native_unit_of_measurement = setting.unit
        self._attr_device_info = coordinator.device_info

    @property
    def native_value(self) -> float:
        return float(self.coordinator.draft[self.setting.key])

    async def async_set_native_value(self, value: float) -> None:
        await self.coordinator.async_set_draft_value(self.setting.key, value)
        self.async_write_ha_state()
