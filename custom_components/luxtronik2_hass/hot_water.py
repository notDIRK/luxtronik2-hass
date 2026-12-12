"""Firmware-dependent hot water setpoint parameter (issue #3).

Which parameter holds the hot water setpoint the controller regulates to
depends on the firmware:

- Alpha Innotec MSW 14 (older firmware): parameter 2 (``ID_Einst_BWS_akt``)
  is the setting; writes to parameter 105 are reverted by the controller
  (verified April 2026, commit fe472e7). Observed: p2=47.0, p105=64.0,
  calc18=47.0.
- Novelan Helox 16, firmware V3.92.3 (issue #3): parameter 105
  (``ID_Soll_BWS_akt``) is the setting shown in the menu; parameter 2 holds an
  unrelated 75.0. Observed: p2=75.0, p105=50.0, calc18=50.0.

Calculation 18 (``ID_WEB_Einst_BWS_akt``) is the setpoint the controller
itself reports as active, so it arbitrates: whichever of parameter 2 / 105
equals calculation 18 is the setting parameter. The result is sticky: a
transient mismatch (e.g. thermal disinfection, or the poll right after a
write) keeps the last unambiguous answer. Without any unambiguous answer the
result is ``None`` and callers must not write.

No Home Assistant imports: unit-testable standalone.
"""

from __future__ import annotations

from typing import Mapping

PARAM_SETPOINT_LEGACY = 2    # ID_Einst_BWS_akt
PARAM_SETPOINT_NEW = 105     # ID_Soll_BWS_akt
CALC_SETPOINT_ACTIVE = 18    # ID_WEB_Einst_BWS_akt


def resolve_setpoint_param(
    parameters: Mapping[int, int],
    calculations: Mapping[int, int],
    previous: int | None,
) -> int | None:
    """Return the parameter index that holds the hot water setpoint.

    Args:
        parameters: Raw parameter values from the last poll.
        calculations: Raw calculation values from the last poll.
        previous: The result of the previous poll (sticky fallback).
    """
    active = calculations.get(CALC_SETPOINT_ACTIVE)
    if active is None:
        # Controller does not report calc 18: keep the historic behaviour.
        return previous if previous is not None else PARAM_SETPOINT_LEGACY

    legacy_match = parameters.get(PARAM_SETPOINT_LEGACY) == active
    new_match = parameters.get(PARAM_SETPOINT_NEW) == active

    if legacy_match and not new_match:
        return PARAM_SETPOINT_LEGACY
    if new_match and not legacy_match:
        return PARAM_SETPOINT_NEW
    if legacy_match and new_match:
        # Both equal: cannot tell. Keep what we knew; default to the proven one.
        return previous if previous is not None else PARAM_SETPOINT_LEGACY
    # Neither matches (transient): keep the last unambiguous answer, if any.
    return previous


def active_setpoint_raw(
    parameters: Mapping[int, int],
    calculations: Mapping[int, int],
    param_index: int | None,
) -> int | None:
    """Raw value to display as the hot water setpoint.

    Prefers the value of the resolved setting parameter (what the user set and
    what a write changes); falls back to the controller-reported calc 18.
    """
    if param_index is not None and param_index in parameters:
        return parameters[param_index]
    return calculations.get(CALC_SETPOINT_ACTIVE)
