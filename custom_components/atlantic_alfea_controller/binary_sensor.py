"""Diagnostic and alert binary sensors."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import timedelta
from typing import Any, Callable

from homeassistant.components.binary_sensor import BinarySensorDeviceClass, BinarySensorEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers.entity import EntityCategory
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.event import async_track_time_interval
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.util import dt as dt_util

from .clock import clock_offset_seconds, clock_source_ids, clock_source_is_fresh
from .const import CLOCK_DESYNC_THRESHOLD_SECONDS, DOMAIN
from .helpers import circuit_pump_is_on, generator_is_defrosting, source_entity, split_bsb_status, state_is_on, state_value, track_entities
from .runtime import AlfeaRuntimeMonitor
from .ecs_heater_json import heater_state, json_enabled


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    entities: list[BinarySensorEntity] = []
    entities.extend(AlfeaCircuitPumpBinarySensor(hass, entry, circuit) for circuit in (1, 2))
    if entry.data.get("override_c1"):
        entities.append(AlfeaOverrideBinarySensor(hass, entry, 1, "override_c1"))
    if entry.data.get("override_c2"):
        entities.append(AlfeaOverrideBinarySensor(hass, entry, 2, "override_c2"))
    if entry.data.get("compressor_state"):
        entities.append(
            AlfeaBinaryProxy(
                hass,
                entry,
                "compressor_state",
                "COMP - État",
                "mdi:engine",
                BinarySensorDeviceClass.RUNNING,
            )
        )
    if entry.data.get("defrost"):
        entities.append(
            AlfeaBinaryProxy(
                hass,
                entry,
                "defrost",
                "PAC - Dégivrage DI6",
                "mdi:snowflake-alert",
                BinarySensorDeviceClass.RUNNING,
                EntityCategory.DIAGNOSTIC,
            )
        )
    entities.append(AlfeaDefrostBinarySensor(hass, entry))
    if entry.data.get("dhw_electric_heater") or json_enabled(entry):
        entities.append(
            AlfeaEcsHeaterBinarySensor(hass, entry)
        )
    if entry.data.get("dhw_pump"):
        entities.append(
            AlfeaBinaryProxy(
                hass,
                entry,
                "dhw_pump",
                "ECS - Pompe",
                "mdi:pump",
                BinarySensorDeviceClass.RUNNING,
                EntityCategory.DIAGNOSTIC,
            )
        )
    if isinstance(entry.runtime_data, AlfeaRuntimeMonitor):
        entities.extend(
            AlfeaAlertBinarySensor(entry, entry.runtime_data, description)
            for description in ALERT_DESCRIPTIONS
        )
    if all(clock_source_ids(hass, entry)):
        entities.append(AlfeaClockDesyncBinarySensor(hass, entry))
    entities.append(AlfeaBsbOfflineBinarySensor(hass, entry))
    async_add_entities(entities)


class AlfeaCircuitPumpBinarySensor(BinarySensorEntity):
    """Physical circuit circulation from validated read-only BSB outputs."""

    _attr_has_entity_name = True
    _attr_device_class = BinarySensorDeviceClass.RUNNING
    _attr_icon = "mdi:pump"

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry, circuit: int) -> None:
        self.hass = hass
        self._entry = entry
        self._circuit = circuit
        self._parameter = 9031 if circuit == 1 else 8760
        self._attr_name = f"C{circuit} - Circulateur"
        self._attr_unique_id = f"{entry.entry_id}_circuit_pump_c{circuit}"
        self._attr_device_info = DeviceInfo(identifiers={(DOMAIN, entry.entry_id)})

    def _source(self) -> str | None:
        return source_entity(self.hass, self._entry, f"circuit_pump_c{self._circuit}", self._parameter)

    @property
    def is_on(self) -> bool | None:
        return circuit_pump_is_on(self.hass, self._entry, self._circuit)

    @property
    def extra_state_attributes(self) -> dict[str, int | str]:
        return {"parametre_bsb": self._parameter, "source": "QX1" if self._circuit == 1 else "Pompe CC2"}

    async def async_added_to_hass(self) -> None:
        self.async_on_remove(track_entities(self.hass, [self._source()], self.async_write_ha_state))
        self.async_on_remove(async_dispatcher_connect(
            self.hass, f"{DOMAIN}_pump_feedback_{self._entry.entry_id}", self.async_write_ha_state
        ))


class AlfeaOverrideBinarySensor(BinarySensorEntity):
    """Report the native room-setpoint override/deviation state.

    Tests on this Alfea controller established code 1 as the neutral state.
    A temporary native override changed the value away from 1 and returned to
    1 when cancelled. This entity is deliberately read-only: the integration
    does not invent the write protocol for starting an override.
    """

    _attr_has_entity_name = True
    _attr_icon = "mdi:thermometer-chevron-up"

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry, circuit: int, key: str) -> None:
        self.hass = hass
        self._source = entry.data[key]
        self._circuit = circuit
        self._attr_name = f"C{circuit} - Dérogation"
        self._attr_unique_id = f"{entry.entry_id}_{key}_active"
        self._attr_device_info = DeviceInfo(identifiers={(DOMAIN, entry.entry_id)})

    @property
    def is_on(self) -> bool | None:
        raw = state_value(self.hass, self._source)
        code, _text = split_bsb_status(raw)
        if code is None:
            return None
        return code != 1

    @property
    def extra_state_attributes(self) -> dict[str, object | None]:
        raw = state_value(self.hass, self._source)
        code, text = split_bsb_status(raw)
        return {
            "code_bsb": code,
            "etat_bsb": text,
            "etat_neutre_valide": 1,
            "parametre_bsb": 701 if self._circuit == 1 else 1001,
        }

    async def async_added_to_hass(self) -> None:
        self.async_on_remove(track_entities(self.hass, [self._source], self.async_write_ha_state))


class AlfeaBinaryProxy(BinarySensorEntity):
    _attr_has_entity_name = True

    def __init__(
        self,
        hass: HomeAssistant,
        entry: ConfigEntry,
        key: str,
        name: str,
        icon: str,
        device_class: BinarySensorDeviceClass | None = None,
        entity_category: EntityCategory | None = None,
    ) -> None:
        self.hass = hass
        self._source = entry.data.get(key)
        self._attr_name = name
        self._attr_icon = icon
        self._attr_device_class = device_class
        self._attr_entity_category = entity_category
        self._attr_unique_id = f"{entry.entry_id}_{key}"
        self._attr_device_info = DeviceInfo(identifiers={(DOMAIN, entry.entry_id)})

    @property
    def is_on(self) -> bool | None:
        return state_is_on(self.hass, self._source)

    async def async_added_to_hass(self) -> None:
        self.async_on_remove(track_entities(self.hass, [self._source], self.async_write_ha_state))


class AlfeaDefrostBinarySensor(BinarySensorEntity):
    """Defrost cycle in progress, derived from the general state (BSB 8006).

    Nothing extra is read from the heat pump: the text of the existing
    « PAC - État » entity is evaluated.
    """

    _attr_has_entity_name = True
    _attr_device_class = BinarySensorDeviceClass.RUNNING
    _attr_icon = "mdi:snowflake-melt"
    _attr_name = "PAC - Dégivrage en cours"
    _attr_should_poll = False

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        self.hass = hass
        self._entry = entry
        self._attr_unique_id = f"{entry.entry_id}_defrost_active"
        self._attr_device_info = DeviceInfo(identifiers={(DOMAIN, entry.entry_id)})

    def _source(self) -> str | None:
        return source_entity(self.hass, self._entry, "pac_state", 8006)

    @property
    def is_on(self) -> bool | None:
        return generator_is_defrosting(state_value(self.hass, self._source()))

    @property
    def extra_state_attributes(self) -> dict[str, int | str | None]:
        return {"parametre_bsb": 8006, "etat_general": state_value(self.hass, self._source())}

    async def async_added_to_hass(self) -> None:
        self.async_on_remove(track_entities(self.hass, [self._source()], self.async_write_ha_state))


class AlfeaEcsHeaterBinarySensor(AlfeaBinaryProxy):
    """Keep the existing entity ID while using the JSON 8821 state."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        super().__init__(hass, entry, "dhw_electric_heater", "ECS - Appoint électrique",
                         "mdi:water-boiler", BinarySensorDeviceClass.RUNNING,
                         EntityCategory.DIAGNOSTIC)
        self._entry = entry

    @property
    def is_on(self) -> bool | None:
        return heater_state(self.hass, self._entry)

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        self.async_on_remove(async_dispatcher_connect(
            self.hass, f"{DOMAIN}_ecs_heater_{self._entry.entry_id}",
            self.async_write_ha_state,
        ))


@dataclass(frozen=True)
class AlertDescription:
    key: str
    name: str
    icon: str
    value_fn: Callable[[AlfeaRuntimeMonitor], bool | None]
    attributes_fn: Callable[[AlfeaRuntimeMonitor], dict[str, Any]]
    entity_category: EntityCategory | None = EntityCategory.DIAGNOSTIC


ALERT_DESCRIPTIONS = (
    AlertDescription(
        "short_cycle_problem",
        "Alarme - COMP  Cycles courts répétés",
        "mdi:timer-alert-outline",
        lambda monitor: monitor.short_cycle_problem,
        lambda monitor: {
            "seuil_cycle_minutes": monitor.short_cycle_threshold,
            "source_seuil": monitor.short_cycle_threshold_source,
            "dernier_cycle_minutes": monitor.last_cycle_duration_minutes,
            "dernier_cycle_court": monitor.last_cycle_was_short,
            "cycles_courts_derniere_heure": monitor.short_cycles_last_hour,
            "cycles_courts_6_heures": monitor.short_cycles_last_six_hours,
            "regle_alerte": "2 en 1 h ou 3 en 6 h",
            "phase_apprentissage": not monitor.cycle_learning_complete,
        },
    ),
    AlertDescription(
        "restart_too_soon_problem",
        "Alarme - COMP  Redémarrages trop rapprochés",
        "mdi:timer-refresh-outline",
        lambda monitor: monitor.restart_too_soon_problem,
        lambda monitor: {
            "temps_arret_minimum_minutes": monitor.configured_min_off_minutes,
            "dernier_arret_minutes": monitor.last_off_duration_minutes,
            "dernier_redemarrage_trop_rapproche": monitor.last_restart_was_too_soon,
            "redemarrages_rapproches_derniere_heure": monitor.early_restarts_last_hour,
            "redemarrages_rapproches_6_heures": monitor.early_restarts_last_six_hours,
            "regle_alerte": "2 en 1 h ou 3 en 6 h",
            "phase_apprentissage": monitor.last_off_duration_minutes is None,
        },
    ),
    AlertDescription(
        "frequent_starts_problem",
        "Alarme - COMP  Démarrages fréquents",
        "mdi:restart-alert",
        lambda monitor: monitor.frequent_starts_problem,
        lambda monitor: {
            "seuil_par_heure": monitor.frequent_starts_threshold,
            "demarrages_derniere_heure": monitor.starts_last_hour,
            "fenetre_complete": monitor.starts_window_complete,
            "phase_apprentissage": not monitor.starts_window_complete,
        },
    ),
    AlertDescription(
        "flow_gap_problem",
        "Alarme - PAC - Écart de température anormal",
        "mdi:thermometer-alert",
        lambda monitor: monitor.flow_gap_problem,
        lambda monitor: {
            "seuil_ecart_degC": monitor.flow_gap_threshold,
            "temporisation_minutes": monitor.flow_gap_duration,
            "ecart_actuel_degC": monitor.flow_gap,
            "ecs_en_charge": monitor.dhw_charging,
            "surveillance_suspendue_ecs": monitor.dhw_charging is True,
        },
    ),
    AlertDescription(
        "compressor_alert",
        "Alarme - COMP  Synthèse",
        "mdi:engine-off-outline",
        lambda monitor: monitor.compressor_alert,
        lambda monitor: {
            "cycles_courts_repetes": monitor.short_cycle_problem,
            "redemarrage_trop_rapproche": monitor.restart_too_soon_problem,
            "demarrages_frequents": monitor.frequent_starts_problem,
            "ecart_temperature": monitor.flow_gap_problem is True,
            "supervision_complete": monitor.supervision_complete,
            "phase_apprentissage": not monitor.supervision_complete,
        },
        EntityCategory.DIAGNOSTIC,
    ),
)


class AlfeaAlertBinarySensor(BinarySensorEntity):
    _attr_has_entity_name = True
    _attr_device_class = BinarySensorDeviceClass.PROBLEM

    def __init__(
        self,
        entry: ConfigEntry,
        monitor: AlfeaRuntimeMonitor,
        description: AlertDescription,
    ) -> None:
        self._monitor = monitor
        self._description = description
        self._attr_name = description.name
        self._attr_icon = description.icon
        self._attr_entity_category = description.entity_category
        self._attr_unique_id = f"{entry.entry_id}_{description.key}"
        self._attr_device_info = DeviceInfo(identifiers={(DOMAIN, entry.entry_id)})

    @property
    def is_on(self) -> bool:
        # Learning or unavailable source data must never be shown as a fault.
        return self._description.value_fn(self._monitor) is True

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return self._description.attributes_fn(self._monitor)

    async def async_added_to_hass(self) -> None:
        self.async_on_remove(self._monitor.async_add_listener(self.async_write_ha_state))



class AlfeaClockDesyncBinarySensor(BinarySensorEntity):
    """Report a significant difference between PAC and Home Assistant clocks."""

    _attr_has_entity_name = True
    _attr_name = "Alarme - Horloge PAC désynchronisée"
    _attr_icon = "mdi:clock-alert-outline"
    _attr_device_class = BinarySensorDeviceClass.PROBLEM
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        self.hass = hass
        self._entry = entry
        self._attr_unique_id = f"{entry.entry_id}_pac_clock_desynchronized"
        self._attr_device_info = DeviceInfo(identifiers={(DOMAIN, entry.entry_id)})

    @property
    def is_on(self) -> bool | None:
        # A stale BSB sample cannot prove that the PAC clock is wrong. Keep the
        # diagnostic unknown rather than raising a false alarm.
        if not clock_source_is_fresh(self.hass, self._entry):
            return None
        offset = clock_offset_seconds(self.hass, self._entry)
        if offset is None:
            return None
        return abs(offset) > CLOCK_DESYNC_THRESHOLD_SECONDS

    @property
    def extra_state_attributes(self) -> dict[str, int | bool] | None:
        offset = clock_offset_seconds(self.hass, self._entry)
        if offset is None:
            return None
        return {
            "decalage_secondes": offset,
            "seuil_secondes": CLOCK_DESYNC_THRESHOLD_SECONDS,
            "lecture_bsb_recente": clock_source_is_fresh(self.hass, self._entry),
        }

    @callback
    def _handle_clock_interval(self, _now) -> None:
        """Refresh the clock diagnostic from the Home Assistant event loop."""
        self.async_write_ha_state()

    async def async_added_to_hass(self) -> None:
        self.async_on_remove(
            track_entities(
                self.hass,
                list(clock_source_ids(self.hass, self._entry)),
                self.async_write_ha_state,
            )
        )
        self.async_on_remove(
            async_track_time_interval(
                self.hass,
                self._handle_clock_interval,
                timedelta(minutes=5),
            )
        )


_OFFLINE_DELAY_SECONDS = 120
_OFFLINE_MIN_SOURCES = 3


class AlfeaBsbOfflineBinarySensor(BinarySensorEntity):
    """Problem when the BSB-LAN MQTT entities stay unavailable.

    A single unavailable parameter is a mapping problem; most of them at once
    means the gateway (or the MQTT broker) no longer answers.
    """

    _attr_has_entity_name = True
    _attr_device_class = BinarySensorDeviceClass.PROBLEM
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_name = "PAC - BSB-LAN hors ligne"
    _attr_should_poll = False

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        self.hass = hass
        self._entry = entry
        self._attr_unique_id = f"{entry.entry_id}_bsb_lan_offline"
        self._attr_device_info = DeviceInfo(identifiers={(DOMAIN, entry.entry_id)})

    def _sources(self) -> list[str]:
        registry = er.async_get(self.hass)
        found = set()
        for value in self._entry.data.values():
            if not isinstance(value, str) or "." not in value:
                continue
            entity = registry.async_get(value)
            if entity is not None and entity.platform == "mqtt":
                found.add(value)
        return sorted(found)

    def _offline_since(self):
        """Return since when most sources are unavailable, else None."""
        sources = self._sources()
        since = []
        for entity_id in sources:
            state = self.hass.states.get(entity_id)
            if state is not None and state.state == "unavailable":
                since.append(state.last_changed)
        if len(sources) < _OFFLINE_MIN_SOURCES or len(since) < 0.8 * len(sources):
            return None
        # Moment from which the 80 % threshold has been reached.
        return sorted(since)[-(-len(sources) * 4 // 5) - 1]

    @property
    def is_on(self) -> bool:
        since = self._offline_since()
        return since is not None and (
            dt_util.utcnow() - since
        ).total_seconds() >= _OFFLINE_DELAY_SECONDS

    @property
    def extra_state_attributes(self) -> dict[str, object]:
        since = self._offline_since()
        return {"hors_ligne_depuis": since.isoformat() if since else None}

    @property
    def _issue_id(self) -> str:
        return f"bsb_lan_offline_{self._entry.entry_id}"

    @callback
    def _sync_repair_issue(self) -> None:
        """Show a native Home Assistant repair notice while the gateway is offline."""
        since = self._offline_since()
        if self.is_on and since is not None:
            ir.async_create_issue(
                self.hass, DOMAIN, self._issue_id,
                is_fixable=False, severity=ir.IssueSeverity.ERROR,
                translation_key="bsb_lan_offline",
                translation_placeholders={
                    "since": dt_util.as_local(since).strftime("%d/%m %H:%M")},
            )
        else:
            ir.async_delete_issue(self.hass, DOMAIN, self._issue_id)

    @callback
    def _delete_repair_issue(self) -> None:
        ir.async_delete_issue(self.hass, DOMAIN, self._issue_id)

    @callback
    def _refresh(self, _now=None) -> None:
        self.async_write_ha_state()
        self._sync_repair_issue()

    async def async_added_to_hass(self) -> None:
        self.async_on_remove(
            async_track_time_interval(self.hass, self._refresh, timedelta(seconds=30))
        )
        self.async_on_remove(self._delete_repair_issue)
