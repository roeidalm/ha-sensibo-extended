"""Factual fallback for installations with only HA's built-in intent agent."""

import re


def local_answer(device, question, language):
    """Return measured facts for supported questions, never a proposed action."""
    if not re.search(r"temperature|humidity|readings|status|filter|טמפרטורה|לחות|מצב|מסנ", question, re.IGNORECASE):
        return None
    he = language.startswith("he")
    measurements = device["measurements"]
    temperature, humidity = measurements.get("temperature"), measurements.get("humidity")
    text = (
        f"הנתונים האחרונים ב־Home Assistant: טמפרטורה {temperature if temperature is not None else 'לא זמינה'}°C, לחות {humidity if humidity is not None else 'לא זמינה'}%. "
        if he
        else f"Latest Home Assistant readings: temperature {temperature if temperature is not None else 'unavailable'}°C, humidity {humidity if humidity is not None else 'unavailable'}%. "
    )
    required = device["filter"].get("required")
    if required is not None:
        text += (
            ("נדרש ניקוי מסנן. " if required else "אין תזכורת פעילה לניקוי מסנן. ")
            if he
            else ("Filter cleaning is due. " if required else "No active filter cleaning reminder. ")
        )
    text += (
        "זהו סיכום מקומי של הנתונים, ללא שינוי הגדרות." if he else "This is a local factual summary. No settings were changed."
    )
    return {
        "response": {
            "response_type": "query_answer",
            "language": language,
            "speech": {"plain": {"speech": text}},
            "data": {"source": "sensibo_extended_local", "measurement_time": device.get("measurement_time")},
        }
    }
