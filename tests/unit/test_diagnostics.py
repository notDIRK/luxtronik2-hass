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


# ---------------------------------------------------------------------------
# Redaction of sensitive controller fields (finding on real MSW 14, 2026-12-12):
# IP/gateway/server address and the web-server password were in the dump.
# ---------------------------------------------------------------------------

_IP = 3232261306            # 192.168.100.186 unsigned
_IP_SIGNED = _IP - 2**32    # same IP as signed int32 (parameter encoding)
_SERVER_IP_SIGNED = -723538343
_PW_DIGITS = [7, 3, 9, 1, 5, 8]  # fake password, digit per parameter 755..760


def _sensitive_data():
    calcs = {91: _IP, 92: 4294967040, 93: 3232261375, 94: 3232261320, 17: 462}
    params = {2: 470, 750: _IP_SIGNED, 751: -256, 753: -1062705976,
              861: _SERVER_IP_SIGNED, 106: 4711, 874: 12345, 875: 0xBEEF, 876: 77}
    params.update({755 + i: d + 100 for i, d in enumerate(_PW_DIGITS)})
    return {"calculations": calcs, "parameters": params}


def _assert_no_leak(out):
    s = json.dumps(out)
    for needle in (_IP, _IP_SIGNED, _SERVER_IP_SIGNED, 3232261320, -1062705976,
                   4711, 12345, 0xBEEF, "192.168.100.186"):
        assert str(needle) not in s, needle
    for i, d in enumerate(_PW_DIGITS):
        assert out["parameters"][str(755 + i)]["raw"] == diag.REDACTED


@pytest.mark.parametrize("names", ["none", "library"])
def test_sensitive_fields_redacted(names):
    if names == "library":
        pytest.importorskip("luxtronik")
        calc_names, param_names, _ = diag._library_names()
    else:  # fallback: fixed index sets must suffice without any names
        calc_names, param_names = {}, {}
    out = _build(data=_sensitive_data(), calculation_names=calc_names,
                 parameter_names=param_names)
    _assert_no_leak(out)
    assert out["calculations"]["91"]["raw"] == diag.REDACTED
    assert out["parameters"]["861"]["raw"] == diag.REDACTED
    assert "91" not in out["unknown_calculations"]
    # non-sensitive values stay
    assert out["parameters"]["2"]["raw"] == 470
    assert out["calculations"]["17"]["raw"] == 462


def test_sensitive_name_pattern_catches_renamed_fields():
    names = {900: "ID_WebserverPasswort_7_akt", 901: "ID_AdresseIPServ_neu",
             902: "ID_Einst_BWS_akt"}
    got = diag.sensitive_indices(names, frozenset())
    assert got == {900, 901}


def test_entity_rows_for_sensitive_fields_redacted():
    data = _sensitive_data()
    redact = {"calculations": diag.sensitive_indices({}, diag.SENSITIVE_CALCULATIONS),
              "parameters": diag.sensitive_indices({}, diag.SENSITIVE_PARAMETERS)}
    rows = diag.build_entity_rows(
        [{"entity_id": "sensor.ip", "unique_id": "E1_calculations_91",
          "state": "192.168.100.186"},
         {"entity_id": "sensor.pw1", "unique_id": "E1_parameters_755", "state": "107"},
         {"entity_id": "number.ww", "unique_id": "E1_number_hot_water_setpoint",
          "state": "47.0"}],
        data, "E1", _KEY_MAP, redact,
    )
    by_id = {r["entity_id"]: r for r in rows}
    assert by_id["sensor.ip"]["state"] == diag.REDACTED
    assert by_id["sensor.ip"]["raw"] == diag.REDACTED
    assert by_id["sensor.pw1"]["state"] == diag.REDACTED
    assert by_id["number.ww"]["raw"] == 470
    out = _build(data=data, entities=rows, calculation_names={}, parameter_names={})
    _assert_no_leak(out)


def test_firmware_from_coordinator_preferred():
    out = _build(firmware="V3.85.3", data={"calculations": {17: 1}, "parameters": {}})
    assert out["controller"]["firmware"] == "V3.85.3"


# D-b1c: unnamed fields with IP-looking values (issue #3: param 1127 = 192.168.69.1)


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        (-1062714111, True),        # 192.168.69.1 signed (real, issue #3)
        (3232253185, True),         # same, unsigned
        (167772161, True),          # 10.0.0.1
        (2886729729, True),         # 172.16.0.1
        (2887778305, False),        # 172.32.0.1 — not private
        (2147483647, False),        # 0x7FFFFFFF filler (real calc 272)
        (95546, False), (0, False), (-1, False), (750, False), (True, False),
        ("192.168.1.1", False),
    ],
)
def test_private_ipv4_detection(raw, expected):
    assert diag._is_private_ipv4(raw) is expected


def test_unknown_ip_like_values_redacted_named_ones_kept():
    data = {"calculations": {17: 466, 300: 3232253185},
            "parameters": {2: 470, 1127: -1062714111, 1131: 90, 500: 167772161}}
    out = _build(data=data,
                 calculation_names={17: "ID_WEB_Temperatur_TBW"},
                 parameter_names={2: "ID_Einst_BWS_akt", 500: "ID_Some_Named_Counter",
                                  1127: "Unknown_Parameter_1127"})
    s = json.dumps(out)
    assert "-1062714111" not in s and "3232253185" not in s
    assert out["parameters"]["1127"]["raw"] == diag.REDACTED
    assert out["calculations"]["300"]["raw"] == diag.REDACTED
    assert "300" not in out["unknown_calculations"]
    assert out["parameters"]["1131"]["raw"] == 90
    # a *named* field is not touched by the heuristic
    assert out["parameters"]["500"]["raw"] == 167772161
