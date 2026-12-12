"""Diagnostics support for the Luxtronik 2.0 integration.

Adds the standard Home Assistant "Download diagnostics" action
(Settings -> Devices & Services -> Luxtronik 2.0 -> ⋮ -> Download diagnostics).
The resulting JSON contains every raw parameter and calculation value the
controller delivered in the last poll — including indices the ``luxtronik``
library does not know by name (``Unknown_Calculation_N``). Users attach this
file to a GitHub issue so new sensors (e.g. electrical power input on newer
firmware) and model-specific mappings can be identified from real data.

Redacted: the configured host, and every controller value that holds network
addresses, the web-server/timer password or the serial number (see
``SENSITIVE_*``). Users are asked to attach this file to *public* issues, so
anything identifying or secret must never leave unredacted.

The pure helper ``build_diagnostics`` has no Home Assistant imports so it can
be unit-tested without HA installed (same constraint as the other tests).
"""

from __future__ import annotations

import re
from typing import TYPE_CHECKING, Any, Mapping

if TYPE_CHECKING:  # pragma: no cover
    from homeassistant.config_entries import ConfigEntry
    from homeassistant.core import HomeAssistant

REDACTED = "**REDACTED**"
_REDACT_KEYS = {"host"}

# Controller fields that must never appear in a diagnostics file. Matched by
# library name (robust across library versions) AND by fixed index (fallback if
# names are missing/unknown). Found on a real MSW 14 (V3.x) on 2026-12-12:
# calc 91-94 IP/mask/broadcast/gateway, param 750-753 same, 755-760 web-server
# password digit by digit, 861 remote-service server IP (public address).
SENSITIVE_NAME_RE = re.compile(
    r"passw|password|adresseip|ipserv|subnetmask|broadcast|stdgateway|"
    r"ip_pb_slave|seriennummer|fernwartung",
    re.IGNORECASE,
)
SENSITIVE_CALCULATIONS = frozenset({91, 92, 93, 94})
SENSITIVE_PARAMETERS = frozenset(
    {106, 750, 751, 752, 753, *range(755, 761), *range(766, 772), 860, 861,
     865, 866, 874, 875, 876}
)


def sensitive_indices(
    names: Mapping[int, str], fixed: frozenset[int]
) -> set[int]:
    """Indices to redact: fixed set plus any whose library name looks sensitive."""
    out = set(fixed)
    out.update(idx for idx, name in names.items() if SENSITIVE_NAME_RE.search(str(name)))
    return out


def _is_private_ipv4(raw: Any) -> bool:
    """True if a raw int (signed or unsigned 32 bit) encodes a private IPv4."""
    if not isinstance(raw, int) or isinstance(raw, bool):
        return False
    if raw < -(2**31) or raw >= 2**32:
        return False
    u = raw & 0xFFFFFFFF
    a, b = u >> 24, (u >> 16) & 0xFF
    return a == 10 or (a == 192 and b == 168) or (a == 172 and 16 <= b <= 31)


def ip_like_unknown(values: Mapping[int, Any], names: Mapping[int, str]) -> set[int]:
    """Unnamed indices whose value looks like a private IPv4 address.

    Newer firmware has fields the library cannot name (issue #3: unnamed
    parameter 1127 held 192.168.69.1). Their meaning is unknown, so an
    IP-looking value is redacted rather than published.
    """
    return {
        idx
        for idx, raw in values.items()
        if (idx not in names or str(names[idx]).startswith("Unknown"))
        and _is_private_ipv4(raw)
    }


# Calculations 81..90 hold the firmware version as one ASCII char per index.
_FIRMWARE_RANGE = range(81, 91)


def _redact(data: Mapping[str, Any]) -> dict[str, Any]:
    return {k: (REDACTED if k in _REDACT_KEYS else v) for k, v in data.items()}


def decode_firmware(calculations: Mapping[int, int]) -> str | None:
    """Decode the firmware string (e.g. ``V3.89.1``) from calcs 81..90."""
    chars = []
    for idx in _FIRMWARE_RANGE:
        raw = calculations.get(idx)
        if not raw:
            continue
        try:
            chars.append(chr(int(raw)))
        except (ValueError, OverflowError):
            continue
    text = "".join(chars).strip()
    return text or None


def _table(
    raw_values: Mapping[int, int], names: Mapping[int, str], redact: set[int]
) -> dict[str, dict[str, Any]]:
    return {
        str(idx): {
            "name": names.get(idx, f"Unknown_{idx}"),
            "raw": REDACTED if idx in redact else raw_values[idx],
        }
        for idx in sorted(raw_values)
    }


def resolve_source(
    unique_id: str | None,
    entry_id: str,
    key_map: Mapping[str, tuple[str, int]],
) -> tuple[str | None, int | None]:
    """Map an entity unique_id to its (data_source, lux_index).

    Sensors use ``{entry}_{calculations|parameters}_{index}``; number/select
    entities use ``{entry}_{platform}_{key}`` and are looked up in ``key_map``.
    Virtual entities (bath boost, backup, ...) return ``(None, None)``.
    """
    if not unique_id or not unique_id.startswith(f"{entry_id}_"):
        return None, None
    rest = unique_id[len(entry_id) + 1 :]
    for source in ("calculations", "parameters"):
        prefix = f"{source}_"
        if rest.startswith(prefix) and rest[len(prefix) :].isdigit():
            return source, int(rest[len(prefix) :])
    if rest in key_map:
        source, idx = key_map[rest]
        if idx is not None and idx >= 0:
            return source, idx
    return None, None


def build_entity_rows(
    entities: list[Mapping[str, Any]],
    data: Mapping[str, Mapping[int, int]] | None,
    entry_id: str,
    key_map: Mapping[str, tuple[str, int]],
    redact: Mapping[str, set[int]] | None = None,
) -> list[dict[str, Any]]:
    """Attach data source, index and raw controller value to each entity.

    Entities backed by a sensitive controller field get state and raw redacted.
    """
    data = data or {}
    redact = redact or {}
    rows = []
    for ent in entities:
        source, idx = resolve_source(ent.get("unique_id"), entry_id, key_map)
        raw = (data.get(source) or {}).get(idx) if source else None
        row = {k: v for k, v in ent.items() if k != "unique_id"}
        row.update({"source": source, "lux_index": idx, "raw": raw})
        if source and idx in redact.get(source, set()):
            row["state"] = REDACTED
            row["raw"] = REDACTED
        rows.append(row)
    return sorted(rows, key=lambda r: r.get("entity_id") or "")


def build_diagnostics(
    *,
    data: Mapping[str, Mapping[int, int]] | None,
    entry_data: Mapping[str, Any],
    entry_options: Mapping[str, Any],
    integration_version: str | None,
    library_version: str | None,
    calculation_names: Mapping[int, str],
    parameter_names: Mapping[int, str],
    last_update_success: bool | None,
    last_successful_update: str | None,
    hot_water_setpoint_param: int | None = None,
    entities: list[dict[str, Any]] | None = None,
    firmware: str | None = None,
) -> dict[str, Any]:
    """Assemble the diagnostics payload from raw coordinator data."""
    data = data or {}
    calcs = dict(data.get("calculations") or {})
    params = dict(data.get("parameters") or {})
    redact_calcs = sensitive_indices(calculation_names, SENSITIVE_CALCULATIONS)
    redact_calcs |= ip_like_unknown(calcs, calculation_names)
    redact_params = sensitive_indices(parameter_names, SENSITIVE_PARAMETERS)
    redact_params |= ip_like_unknown(params, parameter_names)

    unknown_calcs = {
        str(idx): calcs[idx]
        for idx in sorted(calcs)
        if idx not in _FIRMWARE_RANGE  # firmware chars, decoded above
        and idx not in redact_calcs
        and (
            idx not in calculation_names
            or str(calculation_names[idx]).startswith("Unknown")
        )
    }

    return {
        "integration_version": integration_version,
        "luxtronik_library_version": library_version,
        "config_entry": {
            "data": _redact(entry_data),
            "options": _redact(entry_options),
        },
        "controller": {
            "firmware": firmware or decode_firmware(calcs),
            "calculation_count": len(calcs),
            "parameter_count": len(params),
            "highest_calculation_index": max(calcs) if calcs else None,
        },
        "coordinator": {
            "last_update_success": last_update_success,
            "last_successful_update": last_successful_update,
            "hot_water_setpoint_param": hot_water_setpoint_param,
        },
        # Indices the library has no name for — prime candidates for new
        # sensors (e.g. electrical power input on newer firmware).
        "unknown_calculations": unknown_calcs,
        # What Home Assistant shows per entity, next to the raw controller
        # value behind it — answers "which value does this card display?".
        "entities": entities or [],
        "calculations": _table(calcs, calculation_names, redact_calcs),
        "parameters": _table(params, parameter_names, redact_params),
    }


def _library_names() -> tuple[dict[int, str], dict[int, str], str | None]:
    """Index->name maps from the installed ``luxtronik`` library."""
    from importlib.metadata import PackageNotFoundError, version

    import luxtronik

    calc_names = {
        idx: c.name
        for idx, c in luxtronik.Calculations().calculations.items()
        if c is not None and hasattr(c, "name")
    }
    param_names = {
        idx: p.name
        for idx, p in luxtronik.Parameters().parameters.items()
        if p is not None and hasattr(p, "name")
    }
    try:
        lib_version: str | None = version("luxtronik")
    except PackageNotFoundError:
        lib_version = None
    return calc_names, param_names, lib_version


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: ConfigEntry
) -> dict[str, Any]:
    """Return diagnostics for a config entry."""
    from homeassistant.loader import async_get_integration

    from .const import DOMAIN

    coordinator = hass.data[DOMAIN][entry.entry_id]
    calc_names, param_names, lib_version = await hass.async_add_executor_job(
        _library_names
    )
    integration = await async_get_integration(hass, DOMAIN)
    data = coordinator.data or {}
    redact = {
        "calculations": sensitive_indices(calc_names, SENSITIVE_CALCULATIONS)
        | ip_like_unknown(data.get("calculations") or {}, calc_names),
        "parameters": sensitive_indices(param_names, SENSITIVE_PARAMETERS)
        | ip_like_unknown(data.get("parameters") or {}, param_names),
    }
    entities = build_entity_rows(
        _collect_entities(hass, entry),
        coordinator.data,
        entry.entry_id,
        _key_map(getattr(coordinator, "hot_water_setpoint_param", None)),
        redact,
    )
    last_ok = getattr(coordinator, "last_successful_update", None)

    return build_diagnostics(
        data=coordinator.data,
        entry_data=dict(entry.data),
        entry_options=dict(entry.options),
        integration_version=str(integration.version) if integration.version else None,
        library_version=lib_version,
        calculation_names=calc_names,
        parameter_names=param_names,
        last_update_success=coordinator.last_update_success,
        last_successful_update=last_ok.isoformat() if last_ok else None,
        entities=entities,
        firmware=getattr(coordinator, "firmware", None),
        hot_water_setpoint_param=getattr(coordinator, "hot_water_setpoint_param", None),
    )


def _key_map(hot_water_param: int | None = None) -> dict[str, tuple[str, int]]:
    """unique_id suffix -> (data_source, lux_index) for number/select entities."""
    from .number import NUMBER_DESCRIPTIONS
    from .select import SELECT_DESCRIPTIONS

    out: dict[str, tuple[str, int]] = {}
    for desc in NUMBER_DESCRIPTIONS:
        idx = desc.lux_index
        if getattr(desc, "firmware_dependent_hot_water", False) and hot_water_param:
            idx = hot_water_param
        out[f"number_{desc.key}"] = ("parameters", idx)
    for desc in SELECT_DESCRIPTIONS:
        out[f"select_{desc.key}"] = ("parameters", desc.lux_index)
    return out


def _collect_entities(hass: HomeAssistant, entry: ConfigEntry) -> list[dict[str, Any]]:
    """Registry entries of this config entry with their current HA state."""
    from homeassistant.helpers import entity_registry as er

    registry = er.async_get(hass)
    rows = []
    for reg in er.async_entries_for_config_entry(registry, entry.entry_id):
        state = hass.states.get(reg.entity_id)
        rows.append(
            {
                "entity_id": reg.entity_id,
                "unique_id": reg.unique_id,
                "name": reg.name or reg.original_name,
                "translation_key": reg.translation_key,
                "disabled": reg.disabled_by is not None,
                "state": state.state if state else None,
                "unit": state.attributes.get("unit_of_measurement") if state else None,
            }
        )
    return rows
