"""Sensor platform for the Luxtronik 2.0 (Home Assistant) integration.

Exposes Luxtronik 2.0 heat pump data as HA sensor entities:

- Core sensors (enabled by default): 6 temperature sensors, 1 operating mode,
  2 status sensors (compressor/pump), 1 conditional power sensor. (SENS-01 to SENS-03)
- Disabled-by-default sensors: all 251 calculations and 1,126 parameters from the
  full register database, allowing users to enable individual data points via the
  HA entity registry UI. (SENS-04)

All raw integer values come from coordinator.data (dict[int, int]) and are converted
to display values via the luxtronik library's from_heatpump() method. See the
conversion chain reference in 06-RESEARCH.md.

Data flow:
    Controller wire int -> coordinator._sync_read() [to_heatpump()] -> raw int stored
    -> coordinator.data["calculations"][idx] or ["parameters"][idx]
    -> entity native_value: from_heatpump(raw_int) -> display value
"""

from __future__ import annotations

import datetime
import logging
from dataclasses import dataclass
from typing import Any, Callable

import luxtronik.calculations as _lc
import luxtronik.parameters as _lp

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.entity import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .bath_boost import BathBoostManager
from .const import DOMAIN, MANUFACTURER, MODEL
from .coordinator import LuxtronikCoordinator

_LOGGER = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Luxtronik datatype library objects — instantiated ONCE at module load.
# These are the conversion objects used by value_fn callables.
# Using a single Calculations() / Parameters() instance avoids repeated
# library init cost when building the 1,377 entity descriptions. (Pitfall 6)
# ---------------------------------------------------------------------------
_lux_calcs = _lc.Calculations()
_lux_params = _lp.Parameters()


def _seconds_to_hours(raw: int | None) -> float | None:
    """Convert a Luxtronik operating-time counter from seconds to hours.

    The luxtronik library exposes indices 56/63/64/65 as the ``Seconds``
    datatype, whose ``from_heatpump()`` returns the raw seconds value unchanged.
    These counters are surfaced with a native unit of hours, so divide by 3600.
    Display precision is handled by ``suggested_display_precision`` — the stored
    value keeps full precision so the TOTAL_INCREASING statistic stays smooth.
    (Fixes #1: raw seconds were previously displayed with a "h" unit.)
    """
    if raw is None:
        return None
    return raw / 3600


# ---------------------------------------------------------------------------
# LuxtronikSensorEntityDescription
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class LuxtronikSensorEntityDescription(SensorEntityDescription):
    """Extends HA SensorEntityDescription with Luxtronik-specific fields.

    Attributes:
        data_source: Which coordinator.data key to read from.
            Either ``"calculations"`` (read-only computed values) or
            ``"parameters"`` (read/write controller parameters).
        lux_index: Luxtronik library index for this data point.
            Used as the key into coordinator.data[data_source].
        value_fn: Optional callable ``(raw_int) -> display_value`` wrapping the
            luxtronik datatype's ``from_heatpump()`` method.
            If None, the raw integer value is returned directly.
    """

    data_source: str = "calculations"
    lux_index: int = 0
    value_fn: Callable[[int], Any] | None = None


# ---------------------------------------------------------------------------
# Core sensor descriptions (SENS-01 to SENS-04)
# Enabled by default (entity_registry_enabled_default=True, the HA default)
# ---------------------------------------------------------------------------

# D-01: Temperature sensors — 6 core temperature measurements.
# All use SensorDeviceClass.TEMPERATURE, native °C, MEASUREMENT state class, 1 decimal.
# from_heatpump(raw_int) returns float (divides by 10 internally for Celsius type).

CORE_SENSOR_DESCRIPTIONS: tuple[LuxtronikSensorEntityDescription, ...] = (
    # SENS-01: Outside temperature — Luxtronik calculation index 15 (ID_WEB_Temperatur_TA)
    LuxtronikSensorEntityDescription(
        key="outside_temperature",
        name="Luxtronik Outside Temperature",
        device_class=SensorDeviceClass.TEMPERATURE,
        native_unit_of_measurement="°C",
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=1,
        icon="mdi:thermometer",
        data_source="calculations",
        lux_index=15,
        value_fn=_lux_calcs.calculations[15].from_heatpump,  # D-01, D-16
    ),
    # SENS-01: Flow temperature — calculation index 10 (ID_WEB_Temperatur_TVL)
    LuxtronikSensorEntityDescription(
        key="flow_temperature",
        name="Luxtronik Flow Temperature",
        device_class=SensorDeviceClass.TEMPERATURE,
        native_unit_of_measurement="°C",
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=1,
        icon="mdi:thermometer-chevron-up",
        data_source="calculations",
        lux_index=10,
        value_fn=_lux_calcs.calculations[10].from_heatpump,  # D-01, D-16
    ),
    # SENS-01: Return temperature — calculation index 11 (ID_WEB_Temperatur_TRL)
    LuxtronikSensorEntityDescription(
        key="return_temperature",
        name="Luxtronik Return Temperature",
        device_class=SensorDeviceClass.TEMPERATURE,
        native_unit_of_measurement="°C",
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=1,
        icon="mdi:thermometer-chevron-down",
        data_source="calculations",
        lux_index=11,
        value_fn=_lux_calcs.calculations[11].from_heatpump,  # D-01, D-16
    ),
    # SENS-01: Hot water tank temperature — calculation index 17 (ID_WEB_Temperatur_TBW)
    LuxtronikSensorEntityDescription(
        key="hot_water_temperature",
        name="Luxtronik Hot Water Temperature",
        device_class=SensorDeviceClass.TEMPERATURE,
        native_unit_of_measurement="°C",
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=1,
        icon="mdi:water-thermometer",
        data_source="calculations",
        lux_index=17,
        value_fn=_lux_calcs.calculations[17].from_heatpump,  # D-01, D-16
    ),
    # SENS-01: Source inlet temperature — calculation index 19 (ID_WEB_Temperatur_TWE)
    LuxtronikSensorEntityDescription(
        key="source_in_temperature",
        name="Luxtronik Source Inlet Temperature",
        device_class=SensorDeviceClass.TEMPERATURE,
        native_unit_of_measurement="°C",
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=1,
        icon="mdi:thermometer-water",
        data_source="calculations",
        lux_index=19,
        value_fn=_lux_calcs.calculations[19].from_heatpump,  # D-01, D-16
    ),
    # SENS-01: Source outlet temperature — calculation index 20 (ID_WEB_Temperatur_TWA)
    LuxtronikSensorEntityDescription(
        key="source_out_temperature",
        name="Luxtronik Source Outlet Temperature",
        device_class=SensorDeviceClass.TEMPERATURE,
        native_unit_of_measurement="°C",
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=1,
        icon="mdi:thermometer-water",
        data_source="calculations",
        lux_index=20,
        value_fn=_lux_calcs.calculations[20].from_heatpump,  # D-01, D-16
    ),
    # SENS-02, D-02: Operating mode — calculation index 80 (ID_WEB_WP_BZ_akt).
    # from_heatpump() returns lowercase string ("heating", "hot water", etc.)
    # Apply .title() to match D-02 spec: "Heating", "Hot Water", "Defrost", etc.
    # See Pitfall 3 in RESEARCH.md for details on the lowercase-to-title transform.
    LuxtronikSensorEntityDescription(
        key="operating_mode",
        name="Luxtronik Operating Mode",
        icon="mdi:heat-pump",
        data_source="calculations",
        lux_index=80,
        value_fn=lambda raw: (  # D-02, D-18
            _lux_calcs.calculations[80].from_heatpump(raw).title()
            if _lux_calcs.calculations[80].from_heatpump(raw) is not None
            else None
        ),
    ),
    # SENS-02, D-03: Compressor status — calculation index 44 (ID_WEB_VD1out).
    # from_heatpump() returns Python bool. D-03 requires "Running"/"Stopped" strings.
    # See Pitfall 4 in RESEARCH.md for the bool-to-string conversion requirement.
    LuxtronikSensorEntityDescription(
        key="compressor_running",
        name="Luxtronik Compressor",
        icon="mdi:engine",
        data_source="calculations",
        lux_index=44,
        value_fn=lambda raw: (  # D-03, D-18
            "Running" if _lux_calcs.calculations[44].from_heatpump(raw) else "Stopped"
        ),
    ),
    # SENS-02, D-03: Heating circulation pump status — calculation index 39 (ID_WEB_HUPout).
    # calc 39 is the HUP (Heizungsumwälzpumpe, heat pump <-> heating circuit/buffer),
    # NOT the domestic hot water circulation pump (that is ZIP, calc 46 below). The
    # display name was corrected from "Circulation Pump" to avoid confusion with ZIP
    # (field feedback 2026-11-02). key/lux_index are kept so entity_id/unique_id/
    # statistics stay stable.
    # Same bool-to-string conversion pattern as compressor (D-03).
    LuxtronikSensorEntityDescription(
        key="circulation_pump_running",
        name="Luxtronik Heating Circulation Pump (HUP)",
        icon="mdi:pump",
        data_source="calculations",
        lux_index=39,
        value_fn=lambda raw: (  # D-03, D-18
            "Running" if _lux_calcs.calculations[39].from_heatpump(raw) else "Stopped"
        ),
    ),
    # Pump status sensors — enabled by default, essential for monitoring.
    # calc[38]: Hot water circulation pump (BUP - Brauchwasser-Umwälzpumpe)
    LuxtronikSensorEntityDescription(
        key="hot_water_pump",
        name="Luxtronik Hot Water Pump",
        icon="mdi:pump",
        data_source="calculations",
        lux_index=38,
        value_fn=lambda raw: (
            "Running" if _lux_calcs.calculations[38].from_heatpump(raw) else "Stopped"
        ),
    ),
    # calc[46]: Circulation pump (ZIP - Zirkulationspumpe)
    LuxtronikSensorEntityDescription(
        key="circulation_pump_zip",
        name="Luxtronik Circulation Pump ZIP",
        icon="mdi:pump",
        data_source="calculations",
        lux_index=46,
        value_fn=lambda raw: (
            "Running" if _lux_calcs.calculations[46].from_heatpump(raw) else "Stopped"
        ),
    ),
    # calc[43]: Brine/source pump (VBO - Verdampfer/Solepumpe)
    LuxtronikSensorEntityDescription(
        key="brine_pump",
        name="Luxtronik Brine Pump",
        icon="mdi:pump",
        data_source="calculations",
        lux_index=43,
        value_fn=lambda raw: (
            "Running" if _lux_calcs.calculations[43].from_heatpump(raw) else "Stopped"
        ),
    ),
    # calc[47]: Additional circulation pump (ZUP - Zusatz-Umwälzpumpe)
    LuxtronikSensorEntityDescription(
        key="additional_pump",
        name="Luxtronik Additional Pump",
        icon="mdi:pump",
        data_source="calculations",
        lux_index=47,
        value_fn=lambda raw: (
            "Running" if _lux_calcs.calculations[47].from_heatpump(raw) else "Stopped"
        ),
    ),
    # calc[40]: Mixer heating circuit 1 open (MA1out)
    LuxtronikSensorEntityDescription(
        key="mixer_hk1",
        name="Luxtronik Mixer HK1",
        icon="mdi:valve",
        data_source="calculations",
        lux_index=40,
        value_fn=lambda raw: (
            "Open" if _lux_calcs.calculations[40].from_heatpump(raw) else "Closed"
        ),
    ),
    # SENS-03, D-04: Heat pump power output — calculation index 257 (Heat_Output).
    # from_heatpump() returns int in Watts.
    # CONDITIONAL: Only added to entities if index 257 exists in coordinator.data.
    # See async_setup_entry and Pitfall 2 in RESEARCH.md for the conditional guard.
    LuxtronikSensorEntityDescription(
        key="heat_pump_power",
        name="Luxtronik Heat Pump Power",
        device_class=SensorDeviceClass.POWER,
        native_unit_of_measurement="W",
        state_class=SensorStateClass.MEASUREMENT,
        icon="mdi:lightning-bolt",
        data_source="calculations",
        lux_index=257,
        value_fn=_lux_calcs.calculations[257].from_heatpump,  # D-04, D-17
    ),
    # Operating hours — enabled by default, every WP owner needs these.
    # Luxtronik stores these counters in SECONDS (library datatype ``Seconds``,
    # whose from_heatpump() returns the raw seconds unchanged); _seconds_to_hours
    # divides by 3600 so the "h" unit is truthful. (Fixes #1.)
    # Calculation index 56: Compressor 1 operating hours (ID_WEB_Zaehler_BetrZeitVD1)
    LuxtronikSensorEntityDescription(
        key="operating_hours_compressor",
        name="Luxtronik Compressor Operating Hours",
        icon="mdi:timer-cog",
        native_unit_of_measurement="h",
        state_class=SensorStateClass.TOTAL_INCREASING,
        suggested_display_precision=1,
        data_source="calculations",
        lux_index=56,
        value_fn=_seconds_to_hours,
    ),
    # Calculation index 63: Total heat pump operating hours (ID_WEB_Zaehler_BetrZeitWP)
    LuxtronikSensorEntityDescription(
        key="operating_hours_heatpump",
        name="Luxtronik Heat Pump Operating Hours",
        icon="mdi:timer",
        native_unit_of_measurement="h",
        state_class=SensorStateClass.TOTAL_INCREASING,
        suggested_display_precision=1,
        data_source="calculations",
        lux_index=63,
        value_fn=_seconds_to_hours,
    ),
    # Calculation index 64: Heating circuit operating hours (ID_WEB_Zaehler_BetrZeitHz)
    LuxtronikSensorEntityDescription(
        key="operating_hours_heating",
        name="Luxtronik Heating Operating Hours",
        icon="mdi:radiator",
        native_unit_of_measurement="h",
        state_class=SensorStateClass.TOTAL_INCREASING,
        suggested_display_precision=1,
        data_source="calculations",
        lux_index=64,
        value_fn=_seconds_to_hours,
    ),
    # Calculation index 65: Hot water operating hours (ID_WEB_Zaehler_BetrZeitBW)
    LuxtronikSensorEntityDescription(
        key="operating_hours_hot_water",
        name="Luxtronik Hot Water Operating Hours",
        icon="mdi:water-boiler",
        native_unit_of_measurement="h",
        state_class=SensorStateClass.TOTAL_INCREASING,
        suggested_display_precision=1,
        data_source="calculations",
        lux_index=65,
        value_fn=_seconds_to_hours,
    ),
    # Heat quantity meter (Wärmemengenzähler) — enabled by default.
    # Luxtronik stores kWh * 10; from_heatpump() divides by 10 → kWh.
    # calc[151]: WMZ Heizung (heat quantity for space heating)
    LuxtronikSensorEntityDescription(
        key="heat_quantity_heating",
        name="Luxtronik Heat Quantity Heating",
        device_class=SensorDeviceClass.ENERGY,
        native_unit_of_measurement="kWh",
        state_class=SensorStateClass.TOTAL_INCREASING,
        suggested_display_precision=1,
        icon="mdi:radiator",
        data_source="calculations",
        lux_index=151,
        value_fn=_lux_calcs.calculations[151].from_heatpump,
    ),
    # calc[152]: WMZ Brauchwasser (heat quantity for domestic hot water)
    LuxtronikSensorEntityDescription(
        key="heat_quantity_hot_water",
        name="Luxtronik Heat Quantity Hot Water",
        device_class=SensorDeviceClass.ENERGY,
        native_unit_of_measurement="kWh",
        state_class=SensorStateClass.TOTAL_INCREASING,
        suggested_display_precision=1,
        icon="mdi:water-boiler",
        data_source="calculations",
        lux_index=152,
        value_fn=_lux_calcs.calculations[152].from_heatpump,
    ),
    # calc[154]: WMZ Seit (total heat quantity since commissioning)
    LuxtronikSensorEntityDescription(
        key="heat_quantity_total",
        name="Luxtronik Heat Quantity Total",
        device_class=SensorDeviceClass.ENERGY,
        native_unit_of_measurement="kWh",
        state_class=SensorStateClass.TOTAL_INCREASING,
        suggested_display_precision=1,
        icon="mdi:counter",
        data_source="calculations",
        lux_index=154,
        value_fn=_lux_calcs.calculations[154].from_heatpump,
    ),
    # WW Hysteresis — parameter 74 (ID_Einst_BWS_Hyst_akt).
    # Read directly from the controller — shows the actual hysteresis value in Kelvin.
    # This determines when hot water heating starts: setpoint minus hysteresis.
    LuxtronikSensorEntityDescription(
        key="ww_hysteresis",
        name="Luxtronik WW Hysteresis",
        native_unit_of_measurement="K",
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=1,
        icon="mdi:thermometer-alert",
        data_source="parameters",
        lux_index=74,
        value_fn=_lux_params.parameters[74].from_heatpump,
    ),
    # EVU lockout contact status — calc[31] (ID_WEB_EVUin).
    # Bool: False = contact open = LOCKED OUT, True = contact closed = FREE.
    # Dashboard uses this for conditional EVU-Sperre/EVU-Freigabe display.
    LuxtronikSensorEntityDescription(
        key="evu_lockout_status",
        name="Luxtronik EVU Lockout Status",
        icon="mdi:electric-switch-closed",
        data_source="calculations",
        lux_index=31,
        value_fn=lambda raw: str(_lux_calcs.calculations[31].from_heatpump(raw)),
    ),
    # Status display — what the Luxtronik main menu shows.
    # calc[117]: Status line 1 (e.g., "heatpump idle", "heatpump running")
    LuxtronikSensorEntityDescription(
        key="status_line_1",
        name="Luxtronik Status",
        icon="mdi:information-outline",
        data_source="calculations",
        lux_index=117,
        value_fn=lambda raw: (
            _lux_calcs.calculations[117].from_heatpump(raw).replace("_", " ").title()
            if _lux_calcs.calculations[117].from_heatpump(raw) is not None
            else None
        ),
    ),
    # calc[119]: Status line 3 — status reason (e.g., "lock time", "flow rate")
    LuxtronikSensorEntityDescription(
        key="status_reason",
        name="Luxtronik Status Reason",
        icon="mdi:help-circle-outline",
        data_source="calculations",
        lux_index=119,
        value_fn=lambda raw: (
            _lux_calcs.calculations[119].from_heatpump(raw).replace("_", " ").title()
            if _lux_calcs.calculations[119].from_heatpump(raw) is not None
            else None
        ),
    ),
    # calc[120]: Time in current status (seconds since last mode change).
    # Shows how long the WP has been in the current operating state.
    LuxtronikSensorEntityDescription(
        key="status_since_seconds",
        name="Luxtronik Status Duration",
        icon="mdi:timer-sand",
        native_unit_of_measurement="s",
        device_class=SensorDeviceClass.DURATION,
        state_class=SensorStateClass.MEASUREMENT,
        data_source="calculations",
        lux_index=120,
        value_fn=_lux_calcs.calculations[120].from_heatpump,
    ),
)

# ---------------------------------------------------------------------------
# Disabled-by-default sensor descriptions (SENS-04)
# Core calculation indices — skip these when building the "all calcs" list.
# These 10 indices are already covered by CORE_SENSOR_DESCRIPTIONS above.
# ---------------------------------------------------------------------------

_CORE_CALC_INDICES: frozenset[int] = frozenset({10, 11, 15, 17, 19, 20, 31, 38, 39, 40, 43, 44, 46, 47, 56, 63, 64, 65, 80, 117, 119, 120, 151, 152, 154, 257})


def _build_extra_calc_descriptions() -> tuple[LuxtronikSensorEntityDescription, ...]:
    """Build disabled-by-default descriptions for non-core calculations.

    Iterates all 251 calculation objects from the luxtronik library, skipping
    the 10 core indices already covered by CORE_SENSOR_DESCRIPTIONS. Each
    description uses entity_registry_enabled_default=False (D-08) and
    EntityCategory.DIAGNOSTIC.

    Returns:
        A tuple of LuxtronikSensorEntityDescription, one per non-core calculation.
    """
    descs: list[LuxtronikSensorEntityDescription] = []
    for idx, calc_obj in _lux_calcs.calculations.items():
        if idx in _CORE_CALC_INDICES or calc_obj is None:
            continue
        if not hasattr(calc_obj, "from_heatpump"):
            continue

        # Determine device class and unit from luxtronik type name.
        data_type = type(calc_obj).__name__
        device_class: SensorDeviceClass | None = None
        unit: str | None = None
        state_class: SensorStateClass | None = None
        if data_type == "Celsius":
            device_class = SensorDeviceClass.TEMPERATURE
            unit = "°C"
            state_class = SensorStateClass.MEASUREMENT
        elif data_type == "Power":
            device_class = SensorDeviceClass.POWER
            unit = "W"
            state_class = SensorStateClass.MEASUREMENT

        calc_name = getattr(calc_obj, "name", f"Calculation {idx}")

        descs.append(
            LuxtronikSensorEntityDescription(
                key=f"calc_{idx}",
                name=f"Luxtronik {calc_name}",  # D-11: derived from library name
                device_class=device_class,
                native_unit_of_measurement=unit,
                state_class=state_class,
                entity_registry_enabled_default=False,  # D-08
                entity_category=EntityCategory.DIAGNOSTIC,
                data_source="calculations",
                lux_index=idx,
                value_fn=calc_obj.from_heatpump,
            )
        )
    return tuple(descs)


_CORE_PARAM_INDICES: frozenset[int] = frozenset({74})


def _build_param_descriptions() -> tuple[LuxtronikSensorEntityDescription, ...]:
    """Build disabled-by-default descriptions for all 1,126 parameters.

    Iterates all parameter objects from the luxtronik library, skipping
    core parameter indices already covered by CORE_SENSOR_DESCRIPTIONS.
    Each description uses entity_registry_enabled_default=False (D-08)
    and EntityCategory.DIAGNOSTIC.

    Returns:
        A tuple of LuxtronikSensorEntityDescription, one per parameter.
    """
    descs: list[LuxtronikSensorEntityDescription] = []
    for idx, param_obj in _lux_params.parameters.items():
        if param_obj is None:
            continue
        if idx in _CORE_PARAM_INDICES:
            continue
        if not hasattr(param_obj, "from_heatpump"):
            continue

        # Determine device class and unit from luxtronik type name.
        data_type = type(param_obj).__name__
        device_class: SensorDeviceClass | None = None
        unit: str | None = None
        state_class: SensorStateClass | None = None
        if data_type == "Celsius":
            device_class = SensorDeviceClass.TEMPERATURE
            unit = "°C"
            state_class = SensorStateClass.MEASUREMENT

        param_name = getattr(param_obj, "name", f"Parameter {idx}")

        descs.append(
            LuxtronikSensorEntityDescription(
                key=f"param_{idx}",
                name=f"Luxtronik {param_name}",  # D-11: derived from library name
                device_class=device_class,
                native_unit_of_measurement=unit,
                state_class=state_class,
                entity_registry_enabled_default=False,  # D-08
                entity_category=EntityCategory.DIAGNOSTIC,
                data_source="parameters",
                lux_index=idx,
                value_fn=param_obj.from_heatpump,
            )
        )
    return tuple(descs)


# Build at module load time. Cost is acceptable — pure Python, no I/O. (Pitfall 6)
ALL_EXTRA_CALC_DESCRIPTIONS: tuple[LuxtronikSensorEntityDescription, ...] = (
    _build_extra_calc_descriptions()
)
ALL_PARAM_DESCRIPTIONS: tuple[LuxtronikSensorEntityDescription, ...] = (
    _build_param_descriptions()
)


# ---------------------------------------------------------------------------
# LuxtronikSensorEntity
# ---------------------------------------------------------------------------


class LuxtronikSensorEntity(CoordinatorEntity[LuxtronikCoordinator], SensorEntity):
    """A single Luxtronik sensor entity backed by the DataUpdateCoordinator.

    Reads raw integer values from coordinator.data and converts them to HA
    display values via the luxtronik library's from_heatpump() method, pre-captured
    in the entity description's value_fn. (D-12, D-13)
    """

    entity_description: LuxtronikSensorEntityDescription

    def __init__(
        self,
        coordinator: LuxtronikCoordinator,
        entry: ConfigEntry,
        description: LuxtronikSensorEntityDescription,
    ) -> None:
        """Initialize the sensor entity.

        Args:
            coordinator: The LuxtronikCoordinator providing poll data.
            entry: The config entry this entity belongs to.
            description: Metadata and conversion function for this sensor.
        """
        super().__init__(coordinator)
        self.entity_description = description

        # D-07 deviation: Original spec says `{config_entry_id}_{lux_index}`.
        # However, calculations and parameters share overlapping index spaces
        # (both start at 0), so index alone is not unique. This implementation
        # adds the data_source discriminator to guarantee stable unique IDs:
        # `{entry_id}_{data_source}_{lux_index}`.
        # Example: "abc123_calculations_15" vs "abc123_parameters_15" — distinct.
        self._attr_unique_id = (
            f"{entry.entry_id}_{description.data_source}_{description.lux_index}"
        )

    @property
    def device_info(self) -> DeviceInfo:
        """Return device info for grouping all entities under one device. (D-14, D-15)

        All entities share a single device per config entry, identified by the
        combination of DOMAIN and entry_id so that multiple config entries (if
        ever supported) produce separate devices.
        """
        return DeviceInfo(
            identifiers={(DOMAIN, self.coordinator.config_entry.entry_id)},
            name=MODEL,
            manufacturer=MANUFACTURER,
            model=MODEL,
        )

    @property
    def native_value(self) -> Any:
        """Return the sensor's display value.

        Reads the raw integer from coordinator.data[data_source][lux_index], then
        passes it through the description's value_fn (wrapping from_heatpump()) to
        produce the HA display value.

        Returns None if the index is absent from coordinator.data (e.g., controller
        did not provide that data point in the current poll cycle). The CoordinatorEntity
        base class marks the entity as unavailable if coordinator.last_update_success
        is False, so None here means the data point is genuinely absent this poll.
        """
        desc = self.entity_description
        data_dict: dict[int, int] = self.coordinator.data.get(desc.data_source, {})
        raw_val = data_dict.get(desc.lux_index)
        if raw_val is None:
            return None
        if desc.value_fn is not None:
            return desc.value_fn(raw_val)
        return raw_val


# ---------------------------------------------------------------------------
# LuxtronikLastBackupSensor
# ---------------------------------------------------------------------------


class LuxtronikLastBackupSensor(SensorEntity):
    """Sensor entity that shows the timestamp of the last parameter backup.

    This sensor is NOT a CoordinatorEntity — it does not depend on Luxtronik poll
    data. Instead it reads backup metadata stored in hass.data by LuxtronikBackupButton
    (button.py) after each successful backup.

    Displays as a TIMESTAMP device class sensor (datetime object as native_value)
    so HA automatically formats the time relative to "now". The filename of the
    backup file is exposed as an extra state attribute.

    Updates via dispatcher signal (DOMAIN_backup_complete) fired by button.py
    immediately after each backup completes — no coordinator poll required.
    """

    _attr_name = "Luxtronik Last Backup"
    _attr_icon = "mdi:backup-restore"
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_device_class = SensorDeviceClass.TIMESTAMP
    _attr_has_entity_name = False

    def __init__(
        self,
        hass: HomeAssistant,
        entry: ConfigEntry,
    ) -> None:
        """Initialize the last-backup sensor.

        Args:
            hass: The Home Assistant instance.
            entry: The config entry this entity belongs to.
        """
        self.hass = hass
        self._entry = entry
        self._entry_id = entry.entry_id
        self._attr_unique_id = f"{entry.entry_id}_last_backup"

    @property
    def device_info(self) -> DeviceInfo:
        """Return device info so this sensor groups under the heat pump device."""
        return DeviceInfo(
            identifiers={(DOMAIN, self._entry_id)},
            name=MODEL,
            manufacturer=MANUFACTURER,
            model=MODEL,
        )

    @property
    def native_value(self) -> datetime.datetime | None:
        """Return the timestamp of the last successful backup.

        Reads hass.data[DOMAIN][f"{entry_id}_last_backup"] set by button.py.
        Parses the stored ISO 8601 string into a datetime object as required
        by SensorDeviceClass.TIMESTAMP.

        Returns:
            datetime.datetime with timezone info, or None if no backup has run yet.
        """
        metadata: dict | None = self.hass.data.get(DOMAIN, {}).get(
            f"{self._entry_id}_last_backup"
        )
        if metadata is None:
            return None
        try:
            return datetime.datetime.fromisoformat(metadata["timestamp"])
        except (KeyError, ValueError, TypeError):
            return None

    @property
    def extra_state_attributes(self) -> dict:
        """Return extra state attributes including the backup filename.

        Returns:
            Dict with "filename" key if a backup exists, else empty dict.
        """
        metadata: dict | None = self.hass.data.get(DOMAIN, {}).get(
            f"{self._entry_id}_last_backup"
        )
        if metadata is None:
            return {}
        return {"filename": metadata.get("filename")}

    async def async_added_to_hass(self) -> None:
        """Subscribe to backup_complete dispatcher signal when entity is added to HA.

        Stores the unsubscribe callback via self.async_on_remove() so it is
        automatically cleaned up when the entity is removed from HA.
        """
        self.async_on_remove(
            async_dispatcher_connect(
                self.hass,
                f"{DOMAIN}_backup_complete",
                self._handle_backup_complete,
            )
        )

    def _handle_backup_complete(self, metadata: dict) -> None:
        """Handle the backup_complete dispatcher signal.

        Called by button.py after a successful backup. Triggers a state refresh
        so the sensor immediately reflects the new backup timestamp and filename.

        Args:
            metadata: Dict with "timestamp" (ISO string) and "filename" keys.
        """
        self.async_write_ha_state()


# ---------------------------------------------------------------------------
# LuxtronikLastUpdateSensor
# ---------------------------------------------------------------------------


class LuxtronikLastUpdateSensor(
    CoordinatorEntity[LuxtronikCoordinator], SensorEntity
):
    """Diagnostic sensor: timestamp of the last successful controller read.

    ha-005: when the integration stalled for 35 h, every data entity kept its
    last value and stayed "available", so the outage was invisible. This sensor
    exposes ``coordinator.last_successful_update`` and — unlike the data
    entities — stays AVAILABLE during an outage so the stale timestamp (and a
    growing gap to "now") makes the stall obvious at a glance and in automations.
    """

    _attr_name = "Luxtronik Last Successful Update"
    _attr_icon = "mdi:clock-check-outline"
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_device_class = SensorDeviceClass.TIMESTAMP
    _attr_has_entity_name = False

    def __init__(
        self,
        coordinator: LuxtronikCoordinator,
        entry: ConfigEntry,
    ) -> None:
        """Initialize the last-successful-update sensor."""
        super().__init__(coordinator)
        self._attr_unique_id = f"{entry.entry_id}_last_successful_update"

    @property
    def available(self) -> bool:
        """Always available — its whole purpose is to report during an outage."""
        return True

    @property
    def device_info(self) -> DeviceInfo:
        """Return device info for grouping under the heat pump device."""
        return DeviceInfo(
            identifiers={(DOMAIN, self.coordinator.config_entry.entry_id)},
            name=MODEL,
            manufacturer=MANUFACTURER,
            model=MODEL,
        )

    @property
    def native_value(self) -> datetime.datetime | None:
        """Return the timestamp of the last fully successful read (UTC, tz-aware)."""
        return self.coordinator.last_successful_update


# ---------------------------------------------------------------------------
# LuxtronikBathBoostSensor
# ---------------------------------------------------------------------------


class LuxtronikBathBoostSensor(
    CoordinatorEntity[LuxtronikCoordinator], SensorEntity
):
    """Sensor showing Bath Boost status, progress, and time estimate.

    Displays "Active" or "Idle" as the main state. Extra state attributes
    provide detailed progress information: current temperature, target
    temperature, progress percentage, and estimated remaining minutes.

    Updates on every coordinator data refresh (typically every 30 seconds).
    """

    _attr_icon = "mdi:water-boiler"
    _attr_has_entity_name = True
    _attr_translation_key = "bath_boost_status"

    def __init__(
        self,
        coordinator: LuxtronikCoordinator,
        entry: ConfigEntry,
        bath_boost_manager: BathBoostManager,
    ) -> None:
        """Initialize the bath boost status sensor.

        Args:
            coordinator: The LuxtronikCoordinator providing poll data.
            entry: The config entry this entity belongs to.
            bath_boost_manager: The BathBoostManager providing boost state.
        """
        super().__init__(coordinator)
        self._manager = bath_boost_manager
        self._attr_unique_id = f"{entry.entry_id}_bath_boost_status"

    @property
    def device_info(self) -> DeviceInfo:
        """Return device info for grouping under the heat pump device."""
        return DeviceInfo(
            identifiers={(DOMAIN, self.coordinator.config_entry.entry_id)},
            name=MODEL,
            manufacturer=MANUFACTURER,
            model=MODEL,
        )

    @property
    def native_value(self) -> str:
        """Return the boost status: Active or Idle."""
        return "Active" if self._manager.boost_active else "Idle"

    @property
    def extra_state_attributes(self) -> dict:
        """Return detailed boost progress attributes."""
        activated_at = self._manager.boost_activated_at
        return {
            "boost_active": self._manager.boost_active,
            "current_temperature": self._manager.current_temp,
            "target_temperature": self._manager.target_temp,
            "normal_temperature": self._manager.normal_temp,
            "progress_percent": self._manager.progress_percent,
            "estimated_remaining_minutes": self._manager.estimated_remaining_minutes,
            "activated_at": activated_at.isoformat() if activated_at else None,
        }


# ---------------------------------------------------------------------------
# Platform setup
# ---------------------------------------------------------------------------


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Luxtronik sensor entities from a config entry. (D-19, D-20)

    Retrieves the coordinator from hass.data (stored by __init__.py async_setup_entry),
    creates entity objects for core sensors and all disabled-by-default sensors,
    and registers them with HA via async_add_entities.

    Args:
        hass: The Home Assistant instance.
        entry: The config entry to set up.
        async_add_entities: Callback to register entity objects with HA.
    """
    coordinator: LuxtronikCoordinator = hass.data[DOMAIN][entry.entry_id]

    entities: list[LuxtronikSensorEntity] = []

    # SENS-01 to SENS-03: Core sensors — always enabled, conditionally include power.
    for desc in CORE_SENSOR_DESCRIPTIONS:
        # SENS-03, D-04: Power sensor (index 257) is conditional.
        # Only add if the controller provided index 257 in the first poll.
        # See Pitfall 2 in RESEARCH.md. If coordinator data is empty (first refresh
        # failed), async_config_entry_first_refresh() would have raised before reaching
        # here — so coordinator.data is guaranteed non-None at this point.
        if desc.lux_index == 257 and 257 not in coordinator.data.get("calculations", {}):
            _LOGGER.debug(
                "Skipping heat_pump_power sensor: calculation index 257 not present "
                "in coordinator data (controller may not support Heat_Output)"
            )
            continue
        entities.append(LuxtronikSensorEntity(coordinator, entry, desc))

    # SENS-04: All remaining calculations — disabled by default.
    entities.extend(
        LuxtronikSensorEntity(coordinator, entry, desc)
        for desc in ALL_EXTRA_CALC_DESCRIPTIONS
    )

    # SENS-04: All parameters — disabled by default.
    entities.extend(
        LuxtronikSensorEntity(coordinator, entry, desc)
        for desc in ALL_PARAM_DESCRIPTIONS
    )

    # Add the last-backup sensor — reads hass.data set by button.py, not coordinator.
    entities_all: list[SensorEntity] = list(entities)
    entities_all.append(LuxtronikLastBackupSensor(hass, entry))

    # ha-005: diagnostic sensor making a coordinator stall visible.
    entities_all.append(LuxtronikLastUpdateSensor(coordinator, entry))

    # Add bath boost status sensor if manager is available
    bath_boost_mgr: BathBoostManager | None = hass.data[DOMAIN].get(
        f"{entry.entry_id}_bath_boost"
    )
    if bath_boost_mgr:
        entities_all.append(
            LuxtronikBathBoostSensor(coordinator, entry, bath_boost_mgr)
        )

    _LOGGER.debug(
        "Registered %d sensor entities (%d core, %d extra calcs, %d params)",
        len(entities_all),
        len(CORE_SENSOR_DESCRIPTIONS),
        len(ALL_EXTRA_CALC_DESCRIPTIONS),
        len(ALL_PARAM_DESCRIPTIONS),
    )

    async_add_entities(entities_all)
