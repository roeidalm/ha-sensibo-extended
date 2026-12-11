"""AC light setting."""

from homeassistant.components.select import SelectEntity

from .entity import SensiboEntity, setup_entities


async def async_setup_entry(hass, entry, async_add_entities):
    setup_entities(entry, async_add_entities, lambda c, d: [SensiboLight(c, d, "light", "Light")])


class SensiboLight(SensiboEntity, SelectEntity):
    @property
    def options(self):
        return (
            (self.device.get("remoteCapabilities") or {}).get("modes", {}).get((self.device.get("acState") or {}).get("mode"), {})
        ).get("light", [])

    @property
    def available(self):
        return super().available and bool(self.options)

    @property
    def current_option(self):
        return (self.device.get("acState") or {}).get("light")

    async def async_select_option(self, option):
        await self.coordinator.command(self.device_id, {"light": option})
