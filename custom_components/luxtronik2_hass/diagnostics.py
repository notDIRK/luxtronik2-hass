"""Diagnostics support for the Luxtronik 2.0 integration.

Adds the standard Home Assistant "Download diagnostics" action
(Settings -> Devices & Services -> Luxtronik 2.0 -> ⋮ -> Download diagnostics).
The resulting JSON contains every raw parameter and calculation value the
controller delivered in the last poll — including indices the ``luxtronik``
library does not know by name (``Unknown_Calculation_N``). Users attach this
file to a GitHub issue so new sensors (e.g. electrical power input on newer
firmware) and model-specific mappings can be identified from real data.

The host address is redacted; no credentials are stored by this integration.

The pure helper ``build_diagnostics`` has no Home Assistant imports so it can
be unit-tested without HA installed (same constraint as the other tests).
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Mapping

if TYPE_CHECKING:  # pragma: no cover
    from homeassistant.config_entries import ConfigEntry
    from homeassistant.core import HomeAssistant

REDACTED = "**REDACTED**"
_REDACT_KEYS = {"host"}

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
    raw_values: Mapping[int, int], names: Mapping[int, str]
) -> dict[str, dict[str, Any]]:
    return {
        str(idx): {"name": names.get(idx, f"Unknown_{idx}"), "raw": raw_values[idx]}
        for idx in sorted(raw_values)
    }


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
) -> dict[str, Any]:
    """Assemble the diagnostics payload from raw coordinator data."""
    data = data or {}
    calcs = dict(data.get("calculations") or {})
    params = dict(data.get("parameters") or {})

    unknown_calcs = {
        str(idx): calcs[idx]
        for idx in sorted(calcs)
        if idx not in calculation_names
        or str(calculation_names[idx]).startswith("Unknown")
    }

    return {
        "integration_version": integration_version,
        "luxtronik_library_version": library_version,
        "config_entry": {
            "data": _redact(entry_data),
            "options": _redact(entry_options),
        },
        "controller": {
            "firmware": decode_firmware(calcs),
            "calculation_count": len(calcs),
            "parameter_count": len(params),
            "highest_calculation_index": max(calcs) if calcs else None,
        },
        "coordinator": {
            "last_update_success": last_update_success,
            "last_successful_update": last_successful_update,
        },
        # Indices the library has no name for — prime candidates for new
        # sensors (e.g. electrical power input on newer firmware).
        "unknown_calculations": unknown_calcs,
        "calculations": _table(calcs, calculation_names),
        "parameters": _table(params, parameter_names),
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
    )
