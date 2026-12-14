"""Lecture seule de la loi d'eau (BSB 720-750 et 1020-1050) en HTTP/JSON.

Évite d'occuper la liste des publications MQTT de BSB-LAN.
"""
from __future__ import annotations

import asyncio
import logging
from datetime import timedelta

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.dispatcher import async_dispatcher_send
from homeassistant.helpers.event import async_track_time_interval
from homeassistant.util import dt as dt_util

from .bsb_http import async_get_json
from .const import DOMAIN
from .regime_api import valid_base_url

_LOGGER = logging.getLogger(__name__)
_INTERVAL = timedelta(hours=6)
# champ de la carte : (paramètre circuit 1, paramètre circuit 2)
CURVE_FIELDS = {
    "pente": (720, 1020), "decalage": (721, 1021), "bascule_ete_hiver": (730, 1030),
    "t_depart_min": (740, 1040), "t_depart_max": (741, 1041),
    "influence_ambiance": (750, 1050),
}


def number(item: object) -> float | None:
    """Valeur numérique d'une réponse JQ ; None si absente ou en erreur."""
    if not isinstance(item, dict) or str(item.get("error", 0)) != "0":
        return None
    try:
        return float(str(item.get("value", "")).replace(",", "."))
    except ValueError:
        return None


def parse_curves(data: dict) -> dict[str, dict]:
    """Courbes par circuit ; un circuit sans pente est ignoré."""
    curves = {}
    for circuit in (1, 2):
        curve = {field: number(data.get(str(pair[circuit - 1])))
                 for field, pair in CURVE_FIELDS.items()}
        if curve["pente"] is not None:
            curves[str(circuit)] = curve
    return curves


async def async_start_curve_reading(hass: HomeAssistant, entry: ConfigEntry):
    """Lit la loi d'eau au démarrage puis toutes les 6 heures."""
    url = str(entry.options.get("bsb_base_url", "")).strip()
    if not valid_base_url(url):
        return lambda: None
    base = url.rstrip("/")
    cache = hass.data.setdefault(DOMAIN, {}).setdefault("curves", {})
    session = async_get_clientsession(hass)
    lock = asyncio.Lock()
    active = True

    async def refresh():
        if not active or lock.locked():
            return
        async with lock:
            values = {}
            for pair in CURVE_FIELDS.values():
                for parameter in pair:
                    try:
                        payload = await async_get_json(session, base, f"JQ={parameter}")
                        values[str(parameter)] = payload.get(str(parameter))
                    except Exception as err:  # une lecture ratée ne bloque pas les autres
                        _LOGGER.warning("Lecture loi d'eau %s impossible : %r", parameter, err)
                    await asyncio.sleep(0.2)
            curves = parse_curves(values)
            if active and curves:  # en cas d'échec, on garde la dernière lecture
                cache[entry.entry_id] = {
                    "curves": curves,
                    "updated": dt_util.now().isoformat(timespec="seconds"),
                }
                async_dispatcher_send(hass, f"{DOMAIN}_curves_{entry.entry_id}")

    @callback
    def tick(_now):
        hass.async_create_task(refresh())

    unsubscribe = async_track_time_interval(hass, tick, _INTERVAL)
    task = hass.async_create_task(refresh())

    def stop():
        nonlocal active
        active = False
        unsubscribe()
        task.cancel()
        cache.pop(entry.entry_id, None)

    return stop
