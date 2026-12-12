"""Tests for diagnostics.py (HA "Download diagnostics").

Loaded by file path: Home Assistant is not importable in the test env, and
diagnostics.py only imports HA inside the async entry point.
"""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest

_PATH = (
    Path(__file__).resolve().parents[2]
    / "custom_components"
    / "luxtronik2_hass"
    / "diagnostics.py"
)
_spec = importlib.util.spec_from_file_location("lux_diagnostics", _PATH)
diag = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(diag)


def _firmware_calcs(text: str) -> dict[int, int]:
    calcs = {81 + i: 0 for i in range(10)}
    for i, ch in enumerate(text):
        calcs[81 + i] = ord(ch)
    return calcs


def _build(**overrides):
    calcs = {10: 352, 17: 481, 257: 4200, 268: 1350, **_firmware_calcs("V3.89.1")}
    kwargs = dict(
        data={"calculations": calcs, "parameters": {2: 500, 1: 0}},
        entry_data={"host": "192.168.1.50", "port": 8889},
        entry_options={"grid_sensor": "sensor.grid"},
        integration_version="1.2.8",
        library_version="0.3.14",
        calculation_names={10: "ID_WEB_Temperatur_TVL", 17: "ID_WEB_Temperatur_TBW",
                           257: "Heat_Output"},
        parameter_names={1: "ID_Einst_WK_akt", 2: "ID_Einst_BWS_akt"},
        last_update_success=True,
        last_successful_update="2026-12-12T10:00:00+00:00",
    )
    kwargs.update(overrides)
    return diag.build_diagnostics(**kwargs)


def test_host_is_redacted_port_kept():
    out = _build()
    assert out["config_entry"]["data"]["host"] == diag.REDACTED
    assert out["config_entry"]["data"]["port"] == 8889
    assert "192.168.1.50" not in json.dumps(out)


def test_all_raw_values_with_names():
    out = _build()
    assert out["parameters"]["2"] == {"name": "ID_Einst_BWS_akt", "raw": 500}
    assert out["calculations"]["257"] == {"name": "Heat_Output", "raw": 4200}
    assert out["calculations"]["268"]["raw"] == 1350


def test_unknown_calculations_listed_known_not():
    out = _build()
    assert out["unknown_calculations"]["268"] == 1350
    assert "257" not in out["unknown_calculations"]
    assert "17" not in out["unknown_calculations"]


def test_library_unknown_name_counts_as_unknown():
    out = _build(calculation_names={268: "Unknown_Calculation_268"})
    assert "268" in out["unknown_calculations"]


def test_firmware_decoded():
    out = _build()
    assert out["controller"]["firmware"] == "V3.89.1"
    assert out["controller"]["highest_calculation_index"] == 268


def test_no_data_does_not_crash():
    out = _build(data=None)
    assert out["calculations"] == {}
    assert out["controller"]["firmware"] is None
    assert out["controller"]["highest_calculation_index"] is None


def test_output_is_json_serialisable():
    json.dumps(_build())


def test_library_names_against_real_library():
    pytest.importorskip("luxtronik")
    calcs, params, _ = diag._library_names()
    assert calcs[17] == "ID_WEB_Temperatur_TBW"
    assert params[2] == "ID_Einst_BWS_akt"


_KEY_MAP = {"number_hot_water_setpoint": ("parameters", 2),
            "select_sg_ready": ("parameters", -1)}


@pytest.mark.parametrize(
    ("uid", "expected"),
    [
        ("E1_calculations_17", ("calculations", 17)),
        ("E1_parameters_2", ("parameters", 2)),
        ("E1_number_hot_water_setpoint", ("parameters", 2)),
        ("E1_select_sg_ready", (None, None)),  # virtual, lux_index -1
        ("E1_bath_boost", (None, None)),
        ("OTHER_calculations_17", (None, None)),
        (None, (None, None)),
    ],
)
def test_resolve_source(uid, expected):
    assert diag.resolve_source(uid, "E1", _KEY_MAP) == expected


def test_entity_rows_show_raw_value_behind_card():
    """Issue #3: a card shows 75 °C — the dump must reveal which raw value it is."""
    data = {"calculations": {17: 481}, "parameters": {2: 750}}
    rows = diag.build_entity_rows(
        [
            {"entity_id": "number.lux_ww_soll", "unique_id": "E1_number_hot_water_setpoint",
             "state": "75.0", "unit": "°C"},
            {"entity_id": "sensor.lux_ww_ist", "unique_id": "E1_calculations_17",
             "state": "48.1", "unit": "°C"},
            {"entity_id": "button.bath", "unique_id": "E1_bath_boost", "state": "unknown"},
        ],
        data, "E1", _KEY_MAP,
    )
    by_id = {r["entity_id"]: r for r in rows}
    assert by_id["number.lux_ww_soll"] == {
        "entity_id": "number.lux_ww_soll", "state": "75.0", "unit": "°C",
        "source": "parameters", "lux_index": 2, "raw": 750,
    }
    assert by_id["sensor.lux_ww_ist"]["raw"] == 481
    assert by_id["button.bath"]["source"] is None
    assert [r["entity_id"] for r in rows] == sorted(by_id)
    out = _build(entities=rows)
    assert out["entities"] == rows
    json.dumps(out)


def test_firmware_chars_not_listed_as_unknown():
    out = _build(calculation_names={81: "ID_WEB_SoftStand", 82: "Unknown_Calculation_82"})
    assert not any(81 <= int(k) <= 90 for k in out["unknown_calculations"])
    assert "268" in out["unknown_calculations"]
