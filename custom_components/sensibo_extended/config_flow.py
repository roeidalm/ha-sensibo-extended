"""UI setup, safe reuse of an official entry and account-checked reauthentication."""

from __future__ import annotations

import probatio as vol
from homeassistant import config_entries
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import TextSelector, TextSelectorConfig, TextSelectorType

from .api import AuthenticationError, SensiboClient, SensiboError
from .const import DOMAIN


class SensiboExtendedFlow(config_entries.ConfigFlow, domain=DOMAIN):
    VERSION = 1

    async def async_step_user(self, user_input=None):
        return self.async_show_menu(step_id="user", menu_options=["existing", "api_key", "account"])

    async def _finish(self, data, step_id, schema, options=None):
        errors = {}
        client = SensiboClient(async_get_clientsession(self.hass), data.get("api_key", ""), data.get("cookies"))
        try:
            devices = await client.devices()
            if not devices:
                return self.async_abort(reason="no_devices")
            me = await client.me()
            account_id = str(me.get("id") or me.get("username") or me.get("email"))
            if account_id == "None":
                raise SensiboError("Could not identify the account")
            await self.async_set_unique_id(account_id)
            if self.source in (config_entries.SOURCE_REAUTH, config_entries.SOURCE_RECONFIGURE):
                entry = self._get_reauth_entry() if self.source == config_entries.SOURCE_REAUTH else self._get_reconfigure_entry()
                self._abort_if_unique_id_mismatch(reason="wrong_account")
                return self.async_update_reload_and_abort(entry, data_updates=data)
            self._abort_if_unique_id_configured()
            return self.async_create_entry(title="Sensibo Extended", data=data, options=options or {})
        except AuthenticationError:
            errors["base"] = "invalid_auth"
        except SensiboError:
            errors["base"] = "cannot_connect"
        return self.async_show_form(step_id=step_id, data_schema=schema, errors=errors)

    async def async_step_existing(self, user_input=None):
        entries = {e.entry_id: e.title for e in self.hass.config_entries.async_entries("sensibo")}
        if not entries:
            return self.async_abort(reason="no_existing_entry")
        schema = vol.Schema({vol.Required("entry_id"): vol.In(entries), vol.Optional("read_only", default=True): bool})
        if user_input:
            existing = self.hass.config_entries.async_get_entry(user_input["entry_id"])
            return await self._finish(
                {"api_key": existing.data["api_key"], "source_entry_id": existing.entry_id},
                "existing",
                schema,
                {"read_only": user_input.get("read_only", True)},
            )
        return self.async_show_form(step_id="existing", data_schema=schema)

    async def async_step_api_key(self, user_input=None):
        schema = vol.Schema(
            {vol.Required(vol.Secret("api_key")): TextSelector(TextSelectorConfig(type=TextSelectorType.PASSWORD))}
        )
        if user_input:
            return await self._finish({"api_key": user_input["api_key"], "cookies": {}}, "api_key", schema)
        return self.async_show_form(step_id="api_key", data_schema=schema)

    async def async_step_account(self, user_input=None):
        schema = vol.Schema(
            {
                vol.Required("username"): str,
                vol.Required(vol.Secret("password")): TextSelector(TextSelectorConfig(type=TextSelectorType.PASSWORD)),
            }
        )
        errors = {}
        if user_input:
            client = SensiboClient(async_get_clientsession(self.hass))
            try:
                await client.login(user_input["username"], user_input["password"])
                return await self._finish({"cookies": client.cookies, "api_key": ""}, "account", schema)
            except AuthenticationError:
                errors["base"] = "invalid_auth"
            except SensiboError, OSError, TimeoutError:
                errors["base"] = "cannot_connect"
        return self.async_show_form(step_id="account", data_schema=schema, errors=errors)

    async def async_step_reauth(self, entry_data):
        return self.async_show_menu(step_id="reauth", menu_options=["api_key", "account"])

    async def async_step_reconfigure(self, user_input=None):
        return self.async_show_menu(step_id="reconfigure", menu_options=["api_key", "account"])

    @staticmethod
    def async_get_options_flow(config_entry):
        return SensiboOptionsFlow()


class SensiboOptionsFlow(config_entries.OptionsFlow):
    async def async_step_init(self, user_input=None):
        if user_input:
            return self.async_create_entry(title="", data={**self.config_entry.options, **user_input})
        return self.async_show_form(
            step_id="init",
            data_schema=vol.Schema(
                {
                    vol.Optional("retention_days", default=self.config_entry.options.get("retention_days", 365)): vol.All(
                        vol.Coerce(int), vol.Range(min=0, max=36500)
                    ),
                    vol.Optional("read_only", default=self.config_entry.options.get("read_only", False)): bool,
                }
            ),
        )
