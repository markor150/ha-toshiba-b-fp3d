"""Config and options flow for Toshiba B-FP3D."""
from __future__ import annotations

import re

import voluptuous as vol

from homeassistant import config_entries
from homeassistant.config_entries import OptionsFlowWithReload
from homeassistant.const import CONF_ADDRESS
from homeassistant.core import callback
from homeassistant.helpers import selector

from .const import DEFAULT_ADDRESS, DEFAULT_LABEL_GAP_MM, DEFAULT_LABEL_LENGTH_MM, DEFAULT_LABEL_WIDTH_MM, DOMAIN


class ToshibaBFP3DConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Configure a Toshiba printer by Bluetooth address."""

    VERSION = 1

    async def async_step_user(self, user_input=None):
        errors = {}
        if user_input is not None:
            address = user_input[CONF_ADDRESS].strip().upper()
            if not re.fullmatch(r"(?:[0-9A-F]{2}:){5}[0-9A-F]{2}", address):
                errors["base"] = "invalid_address"
            else:
                await self.async_set_unique_id(address)
                self._abort_if_unique_id_configured()
                return self.async_create_entry(title="Toshiba B-FP3D", data={CONF_ADDRESS: address})
        schema = vol.Schema({vol.Required(CONF_ADDRESS, default=DEFAULT_ADDRESS): str})
        return self.async_show_form(step_id="user", data_schema=schema, errors=errors)

    @staticmethod
    @callback
    def async_get_options_flow(config_entry):
        return ToshibaBFP3DOptionsFlow()


class ToshibaBFP3DOptionsFlow(OptionsFlowWithReload):
    """Configure the physical label media for this printer."""

    async def async_step_init(self, user_input=None):
        current = self.config_entry.options
        if user_input is not None:
            return self.async_create_entry(title="", data=user_input)
        schema = vol.Schema({
            vol.Required("label_width_mm", default=current.get("label_width_mm", DEFAULT_LABEL_WIDTH_MM)): selector.NumberSelector(
                selector.NumberSelectorConfig(min=20, max=72, step=0.5, mode=selector.NumberSelectorMode.BOX, unit_of_measurement="mm")),
            vol.Required("label_length_mm", default=current.get("label_length_mm", DEFAULT_LABEL_LENGTH_MM)): selector.NumberSelector(
                selector.NumberSelectorConfig(min=7, max=995, step=0.5, mode=selector.NumberSelectorMode.BOX, unit_of_measurement="mm")),
            vol.Required("label_gap_mm", default=current.get("label_gap_mm", DEFAULT_LABEL_GAP_MM)): selector.NumberSelector(
                selector.NumberSelectorConfig(min=3, max=7, step=0.5, mode=selector.NumberSelectorMode.BOX, unit_of_measurement="mm")),
        })
        return self.async_show_form(step_id="init", data_schema=schema)
