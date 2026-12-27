"""Tests for waiting until a radiator valve had time to open."""

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry
from homeassistant.components.climate import HVACAction, HVACMode

from custom_components.sat.config_flow import SatOptionsFlowHandler
from custom_components.sat.const import CONF_HEATING_SYSTEM, CONF_RADIATORS, CONF_VALVE_OPENING_DELAY_SECONDS, OPTIONS_DEFAULTS
from custom_components.sat.types import HeatingSystem

FIRST = "climate.first"
SECOND = "climate.second"
DELAY = OPTIONS_DEFAULTS[CONF_VALVE_OPENING_DELAY_SECONDS]

WITH_RADIATORS = pytest.mark.parametrize(
    ("domains", "data", "options", "config"),
    [([], {CONF_HEATING_SYSTEM: HeatingSystem.RADIATORS, CONF_RADIATORS: [FIRST, SECOND]}, {}, {})],
)


def _set(hass, entity_id, action):
    hass.states.async_set(entity_id, HVACMode.HEAT, {"temperature": 21.0, "current_temperature": 19.0, "hvac_action": action})


@WITH_RADIATORS
async def test_waits_for_the_valve_and_starts_over_after_it_closed(hass, climate, demand_control, domains, data, options, config):
    _set(hass, FIRST, HVACAction.HEATING)
    _set(hass, SECOND, HVACAction.IDLE)

    assert demand_control.valves_open is True
    assert demand_control._flow_available(1000.0) is False
    assert demand_control._flow_available(1000.0 + DELAY - 1) is False
    assert demand_control._flow_available(1000.0 + DELAY) is True

    _set(hass, FIRST, HVACAction.IDLE)
    assert demand_control._flow_available(1300.0) is False

    _set(hass, FIRST, HVACAction.HEATING)
    assert demand_control._flow_available(1305.0) is False


@WITH_RADIATORS
async def test_a_new_valve_does_not_inherit_the_time_of_a_closed_one(hass, climate, demand_control, domains, data, options, config):
    _set(hass, FIRST, HVACAction.HEATING)
    _set(hass, SECOND, HVACAction.IDLE)
    demand_control._flow_available(1000.0)
    assert demand_control._flow_available(2000.0) is True

    _set(hass, FIRST, HVACAction.IDLE)
    _set(hass, SECOND, HVACAction.HEATING)
    assert demand_control._flow_available(2005.0) is False
    assert demand_control._flow_available(2005.0 + DELAY) is True


@WITH_RADIATORS
async def test_demand_keeps_the_heater_off_while_waiting(hass, climate, demand_control, domains, data, options, config):
    _set(hass, FIRST, HVACAction.HEATING)
    _set(hass, SECOND, HVACAction.IDLE)
    demand_control._hvac_mode = HVACMode.HEAT

    assert demand_control._build_demand(5000.0).valves_open is False
    assert demand_control._build_demand(5000.0 + DELAY).valves_open is True


@pytest.mark.parametrize(
    ("domains", "data", "options", "config"),
    [([], {CONF_HEATING_SYSTEM: HeatingSystem.RADIATORS, CONF_RADIATORS: [FIRST]}, {CONF_VALVE_OPENING_DELAY_SECONDS: seconds}, {}) for seconds in (0, 60)],
)
async def test_follows_the_configured_delay(hass, climate, demand_control, domains, data, options, config):
    _set(hass, FIRST, HVACAction.HEATING)
    seconds = options[CONF_VALVE_OPENING_DELAY_SECONDS]

    assert demand_control._flow_available(1000.0) is (seconds == 0)
    assert demand_control._flow_available(1000.0 + seconds) is True


@pytest.mark.parametrize("radiators", [[], [FIRST]])
async def test_slider_is_offered_with_radiators_and_saves(hass, radiators):
    entry = MockConfigEntry(domain="sat", data={"name": "SAT", CONF_RADIATORS: radiators}, options={})
    flow = SatOptionsFlowHandler(entry)
    flow.hass = hass

    form = await flow.async_step_system_configuration()
    assert (CONF_VALVE_OPENING_DELAY_SECONDS in form["data_schema"].schema) is bool(radiators)

    values = form["data_schema"]({CONF_VALVE_OPENING_DELAY_SECONDS: 240} if radiators else {})
    result = await flow.async_step_system_configuration(values)
    assert result["data"].get(CONF_VALVE_OPENING_DELAY_SECONDS) == (240 if radiators else None)
