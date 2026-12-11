"""Explicit maintenance actions."""

import time

from homeassistant.components.button import ButtonEntity
from homeassistant.const import EntityCategory
from homeassistant.exceptions import HomeAssistantError

from .api import SensiboError
from .entity import SensiboEntity, setup_entities


async def async_setup_entry(hass, entry, async_add_entities):
    setup_entities(
        entry, async_add_entities, lambda c, d: [SensiboButton(c, d, "reset_filter"), SensiboButton(c, d, "import_history")]
    )


class SensiboButton(SensiboEntity, ButtonEntity):
    _attr_entity_category = EntityCategory.CONFIG

    def __init__(self, c, d, key):
        super().__init__(c, d, key, "Reset filter" if key == "reset_filter" else "Import history")

    async def async_press(self):
        if self.key == "import_history":
            await self.coordinator.import_history(7, self.device_id)
            return
        try:
            await self.coordinator.client.reset_filter(self.device_id)
            local = self.coordinator.state["devices"].setdefault(self.device_id, {})
            local.update(filter_seconds=0, last_cleaned=time.time())
            await self.coordinator.save()
            await self.coordinator.refresh_device(self.device_id)
            await self.coordinator.history.add_event(self.device_id, "filter_reset", "manual", {})
        except SensiboError as error:
            raise HomeAssistantError(str(error)) from error
