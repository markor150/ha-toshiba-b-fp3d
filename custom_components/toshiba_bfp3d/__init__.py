"""Toshiba B-FP3D Home Assistant integration."""
from __future__ import annotations

import logging

import voluptuous as vol

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_ADDRESS
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers import device_registry as dr

from .const import (
    DEFAULT_BARCODE_HEIGHT_MM,
    DEFAULT_BARCODE_MODULE_DOTS,
    DEFAULT_FONT,
    DEFAULT_LINE_SPACING_MM,
    DEFAULT_QR_CELL_DOTS,
    DEFAULT_QR_ECC,
    DEFAULT_X_MM,
    DEFAULT_Y_MM,
    DOMAIN,
    FONT_OPTIONS,
)
from .coordinator import ToshibaCoordinator

_LOGGER = logging.getLogger(__name__)
CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)

PLATFORMS = ["sensor", "binary_sensor", "text", "number", "select", "switch", "button"]

PRINT_TEXT_SCHEMA = vol.Schema({
    vol.Required("device_id"): str,
    vol.Required("text"): vol.All(str, vol.Length(min=1, max=5000)),
    vol.Optional("x_mm", default=DEFAULT_X_MM): vol.Coerce(float),
    vol.Optional("y_mm", default=DEFAULT_Y_MM): vol.Coerce(float),
    vol.Optional("line_spacing_mm", default=DEFAULT_LINE_SPACING_MM): vol.Coerce(float),
    vol.Optional("font", default=DEFAULT_FONT): vol.In(list(FONT_OPTIONS)),
    vol.Optional("auto_wrap", default=True): bool,
})
PRINT_QR_SCHEMA = vol.Schema({
    vol.Required("device_id"): str,
    vol.Required("data"): vol.All(str, vol.Length(min=1, max=1200)),
    vol.Optional("x_mm", default=DEFAULT_X_MM): vol.Coerce(float),
    vol.Optional("y_mm", default=DEFAULT_Y_MM): vol.Coerce(float),
    vol.Optional("cell_dots", default=DEFAULT_QR_CELL_DOTS): vol.All(vol.Coerce(int), vol.Range(min=2, max=52)),
    vol.Optional("ecc", default=DEFAULT_QR_ECC): vol.In(["L", "M", "Q", "H"]),
    vol.Optional("auto_size", default=True): bool,
    vol.Optional("centered", default=True): bool,
})
PRINT_CODE128_SCHEMA = vol.Schema({
    vol.Required("device_id"): str,
    vol.Required("data"): vol.All(str, vol.Length(min=1, max=126)),
    vol.Optional("x_mm", default=DEFAULT_X_MM): vol.Coerce(float),
    vol.Optional("y_mm", default=DEFAULT_Y_MM): vol.Coerce(float),
    vol.Optional("module_dots", default=DEFAULT_BARCODE_MODULE_DOTS): vol.All(vol.Coerce(int), vol.Range(min=1, max=15)),
    vol.Optional("height_mm", default=DEFAULT_BARCODE_HEIGHT_MM): vol.All(vol.Coerce(float), vol.Range(min=1, max=100)),
    vol.Optional("auto_size", default=True): bool,
    vol.Optional("centered", default=True): bool,
})
PRINT_TEST_SCHEMA = vol.Schema({vol.Required("device_id"): str})
SET_DRAFT_TEXT_SCHEMA = vol.Schema({
    vol.Required("device_id"): str,
    vol.Required("text"): vol.All(str, vol.Length(max=3000)),
})


async def async_setup(hass: HomeAssistant, config: dict) -> bool:
    """Register service actions shared by all Toshiba printers."""
    hass.data.setdefault(DOMAIN, {})

    async def _get_coordinator(device_id: str) -> ToshibaCoordinator:
        registry = dr.async_get(hass)
        device = registry.async_get(device_id)
        if device is None:
            raise HomeAssistantError("Nie znaleziono urządzenia Toshiba.")
        address = next((identifier[1] for identifier in device.identifiers if identifier[0] == DOMAIN), None)
        if address is None:
            raise HomeAssistantError("Wybrane urządzenie nie jest drukarką Toshiba.")
        for entry in hass.config_entries.async_entries(DOMAIN):
            if entry.data.get(CONF_ADDRESS) == address:
                runtime = hass.data[DOMAIN].get(entry.entry_id)
                if runtime:
                    return runtime["coordinator"]
        raise HomeAssistantError("Drukarka nie jest aktualnie skonfigurowana lub integracja nie działa.")

    async def _print_text(call: ServiceCall) -> None:
        coordinator = await _get_coordinator(call.data["device_id"])
        await coordinator.async_print_text(
            call.data["text"], call.data.get("x_mm", DEFAULT_X_MM),
            call.data.get("y_mm", DEFAULT_Y_MM),
            call.data.get("line_spacing_mm", DEFAULT_LINE_SPACING_MM),
            call.data.get("font", DEFAULT_FONT), call.data.get("auto_wrap", True),
        )

    async def _print_qr(call: ServiceCall) -> None:
        coordinator = await _get_coordinator(call.data["device_id"])
        await coordinator.async_print_qr(
            call.data["data"], call.data.get("x_mm", DEFAULT_X_MM),
            call.data.get("y_mm", DEFAULT_Y_MM),
            call.data.get("cell_dots", DEFAULT_QR_CELL_DOTS),
            call.data.get("ecc", DEFAULT_QR_ECC),
            call.data.get("auto_size", True), call.data.get("centered", True),
        )

    async def _print_code128(call: ServiceCall) -> None:
        coordinator = await _get_coordinator(call.data["device_id"])
        await coordinator.async_print_code128(
            call.data["data"], call.data.get("x_mm", DEFAULT_X_MM),
            call.data.get("y_mm", DEFAULT_Y_MM),
            call.data.get("module_dots", DEFAULT_BARCODE_MODULE_DOTS),
            call.data.get("height_mm", DEFAULT_BARCODE_HEIGHT_MM),
            call.data.get("auto_size", True), call.data.get("centered", True),
        )

    async def _print_test(call: ServiceCall) -> None:
        coordinator = await _get_coordinator(call.data["device_id"])
        await coordinator.async_print_text("TOSHIBA B-FP3D\nTEST", 5, 10, 8, "H")

    async def _set_draft_text(call: ServiceCall) -> None:
        coordinator = await _get_coordinator(call.data["device_id"])
        await coordinator.async_set_draft_value("text", call.data["text"])

    service_map = {
        "print_text": (_print_text, PRINT_TEXT_SCHEMA),
        "print_qr": (_print_qr, PRINT_QR_SCHEMA),
        "print_code128": (_print_code128, PRINT_CODE128_SCHEMA),
        "print_test": (_print_test, PRINT_TEST_SCHEMA),
        "set_draft_text": (_set_draft_text, SET_DRAFT_TEXT_SCHEMA),
    }
    for service, (handler, schema) in service_map.items():
        if not hass.services.has_service(DOMAIN, service):
            hass.services.async_register(DOMAIN, service, handler, schema=schema)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up a Toshiba printer and create all native entities."""
    address = entry.data[CONF_ADDRESS]
    options = entry.options
    coordinator = ToshibaCoordinator(
        hass, address,
        options.get("label_width_mm", 70.0),
        options.get("label_length_mm", 80.0),
        options.get("label_gap_mm", 3.0),
    )
    await coordinator.async_load_draft()
    await coordinator.async_refresh()
    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = {"coordinator": coordinator}
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload the printer platforms."""
    if await hass.config_entries.async_unload_platforms(entry, PLATFORMS):
        hass.data[DOMAIN].pop(entry.entry_id, None)
        return True
    return False
