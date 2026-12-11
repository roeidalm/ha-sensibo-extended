"""Native cloud timer, Climate React and PureBoost switches."""

from homeassistant.components.switch import SwitchEntity
from homeassistant.exceptions import HomeAssistantError

from .api import SensiboError, identifier
from .entity import SensiboEntity, setup_entities


async def async_setup_entry(hass, entry, async_add_entities):
    def factory(c, d):
        yield SensiboSwitch(c, d, "timer_on_switch", "Timer")
        yield SensiboSwitch(c, d, "climate_react_switch", "Climate React")
        if c.data[d].get("productModel") == "pure":
            yield SensiboSwitch(c, d, "pure_boost_switch", "Pure Boost")

    setup_entities(entry, async_add_entities, factory)


class SensiboSwitch(SensiboEntity, SwitchEntity):
    @property
    def is_on(self):
        if self.key == "timer_on_switch":
            return bool(self.device.get("timer"))
        key = "smartMode" if self.key == "climate_react_switch" else "pureBoostConfig"
        return bool((self.device.get(key) or {}).get("enabled"))

    async def _set(self, on):
        try:
            if self.key == "timer_on_switch":
                await self.coordinator.client.timer(self.device_id, 10 if on else None)
            elif self.key == "climate_react_switch":
                await self.coordinator.client.enable_cloud_react(self.device_id, on)
            else:
                await self.coordinator.client.request(
                    "PUT",
                    f"/v2/pods/{identifier(self.device_id)}/pureboost",
                    {**(self.device.get("pureBoostConfig") or {}), "enabled": on},
                )
            await self.coordinator.refresh_device(self.device_id)
        except SensiboError as error:
            raise HomeAssistantError(str(error)) from error

    async def async_turn_on(self, **kwargs):
        await self._set(True)

    async def async_turn_off(self, **kwargs):
        await self._set(False)
