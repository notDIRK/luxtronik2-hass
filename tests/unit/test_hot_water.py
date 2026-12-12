"""Issue #3: firmware-dependent hot water setpoint parameter (hot_water.py)."""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

_PATH = (Path(__file__).resolve().parents[2] / "custom_components"
         / "luxtronik2_hass" / "hot_water.py")
_spec = importlib.util.spec_from_file_location("lux_hot_water", _PATH)
hw = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(hw)

resolve = hw.resolve_setpoint_param


def test_real_dirk_msw14_resolves_to_parameter_2():
    # Real values from Dirk's MSW 14 (2026-12-12): p2=47.0, p105=64.0, calc18=47.0
    assert resolve({2: 470, 105: 640}, {18: 470}, None) == 2


def test_real_mobastel_novelan_v3923_resolves_to_parameter_105():
    # Real values from issue #3 (Novelan, V3.92.3): p2=75.0, p105=50.0, calc18=50.0
    assert resolve({2: 750, 105: 500}, {18: 500}, None) == 105


@pytest.mark.parametrize("previous", [None, 2, 105])
def test_unambiguous_match_overrides_previous(previous):
    assert resolve({2: 470, 105: 640}, {18: 470}, previous) == 2
    assert resolve({2: 750, 105: 500}, {18: 500}, previous) == 105


def test_both_equal_keeps_previous_else_legacy():
    assert resolve({2: 500, 105: 500}, {18: 500}, 105) == 105
    assert resolve({2: 500, 105: 500}, {18: 500}, None) == 2


def test_no_match_is_sticky_or_none():
    # e.g. thermal disinfection or the poll right after a write
    assert resolve({2: 470, 105: 640}, {18: 650}, 2) == 2
    assert resolve({2: 750, 105: 500}, {18: 650}, 105) == 105
    assert resolve({2: 470, 105: 640}, {18: 650}, None) is None


def test_missing_calc18_keeps_legacy_behaviour():
    assert resolve({2: 470}, {}, None) == 2
    assert resolve({2: 470}, {}, 105) == 105


def test_display_value_follows_resolved_parameter():
    assert hw.active_setpoint_raw({2: 750, 105: 500}, {18: 500}, 105) == 500
    assert hw.active_setpoint_raw({2: 470, 105: 640}, {18: 470}, 2) == 470
    assert hw.active_setpoint_raw({2: 750, 105: 500}, {18: 500}, None) == 500
