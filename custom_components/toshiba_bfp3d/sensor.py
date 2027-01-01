"""Sensors for Toshiba B-FP3D."""
from __future__ import annotations

from homeassistant.components.sensor import SensorEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_ADDRESS
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity import EntityCategory
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import ToshibaCoordinator


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities
) -> None:
    coordinator: ToshibaCoordinator = hass.data[DOMAIN][entry.entry_id]["coordinator"]
    async_add_entities(
        [
            ToshibaStatusSensor(coordinator, entry.data[CONF_ADDRESS]),
            ToshibaUnprintedSensor(coordinator, entry.data[CONF_ADDRESS]),
            ToshibaPreviewSensor(coordinator, entry.data[CONF_ADDRESS]),
        ]
    )


class ToshibaStatusSensor(CoordinatorEntity[ToshibaCoordinator], SensorEntity):
    """Printer status sensor."""

    _attr_has_entity_name = True
    _attr_name = "Status"
    _attr_icon = "mdi:printer"

    def __init__(self, coordinator: ToshibaCoordinator, address: str) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{address}_status"
        self._attr_device_info = coordinator.device_info

    @property
    def native_value(self):
        if not self.coordinator.data:
            return None
        return self.coordinator.data.get("status")

    @property
    def extra_state_attributes(self):
        if not self.coordinator.data:
            return {}
        data = self.coordinator.data
        return {
            "kod_statusu": data.get("status_code"),
            "niewydrukowane_etykiety": data.get("unprinted_labels"),
            "raw_status_hex": data.get("raw_hex"),
            "ostatnia_aktualizacja": data.get("updated_at"),
            "ostatni_wydruk": data.get("last_print"),
        }


class ToshibaUnprintedSensor(CoordinatorEntity[ToshibaCoordinator], SensorEntity):
    """Number of labels waiting to be printed."""

    _attr_has_entity_name = True
    _attr_name = "Niewydrukowane etykiety"
    _attr_icon = "mdi:label-multiple"
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, coordinator: ToshibaCoordinator, address: str) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{address}_unprinted_labels"
        self._attr_device_info = coordinator.device_info

    @property
    def native_value(self):
        if not self.coordinator.data:
            return None
        return self.coordinator.data.get("unprinted_labels")


class ToshibaPreviewSensor(CoordinatorEntity[ToshibaCoordinator], SensorEntity):
    """Calculated label layout consumed by the bundled Lovelace editor card."""

    _attr_has_entity_name = True
    _attr_name = "Podgląd etykiety"
    _attr_icon = "mdi:label-outline"

    def __init__(self, coordinator: ToshibaCoordinator, address: str) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{address}_label_preview"
        self._attr_device_info = coordinator.device_info

    @property
    def native_value(self):
        return "Mieści się" if self.coordinator.preview_attributes().get("fits") else "Sprawdź układ"

    @property
    def extra_state_attributes(self):
        return self.coordinator.preview_attributes()
