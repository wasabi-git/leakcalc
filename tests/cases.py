"""Inputs for the command-line and MCP tests, taken from the worked examples in examples.py,
with the value each must give when the method module is called directly.

Each case: (method name, keyword inputs, {result key: expected value from a direct call}).
The direct calls use the method modules, not leakcalc.interface, so the tests check that the
command line and the MCP tools pass every input through unchanged.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))

from leakcalc import compare, essentials, schmidt, tipsheet, ump, workbook  # noqa: E402

_ess = essentials.leak_savings(1 / 8, 115, 8520, 92, 72, 0.82, 0.915)       # ESS-1 to ESS-3 case study inputs
_wb = workbook.leak_savings(0.25, 110, 2080, 75, 90)                         # WB-1b / WB-3 inputs
_ts_cfm = tipsheet.leakage_cfm(1 / 32, 90, "sharp")                         # TS-1
_rule = schmidt.rule_of_thumb_kw(70)                                         # SK05-5
_dem = schmidt.demand_reduction_kw(52, 265, 0.55, 0.47, 70)                  # SK04-5

_ess_opt = essentials.leak_savings(0.125, 100, 6000, 85, 70, 0.75, 0.92, discharge_psig=125, stages=2, n_leaks=3,
                                   atm_psia=14.2, cd=0.65)
_wb_opt = workbook.leak_savings(0.25, 95, 3000, 80, 95, discharge_psig=125, k=0.7, eff=0.8, load_factor=0.5,
                                atm_psia=14.2)
_ts_cfm_opt = tipsheet.leakage_cfm(1 / 16, 70, "rounded")
_rule_opt = schmidt.rule_of_thumb_kw(70, 4.5, 0.746, 0.92)
_ccorr_opt = schmidt.control_corrected_kw(70, schmidt.FP0_FIGURE2["load_unload"], 4.5, 0.746, 0.92)
_dem_opt = schmidt.demand_reduction_kw(52, 265, schmidt.FP0_FIGURE2["load_unload"], 0.8, 70)

CASES = [
    ("essentials",
     dict(diameter_in="1/8", line_psig=115, hours=8520, inlet_temp_f=92, line_temp_f=72, motor_eff=0.915,
          compressor="rotary_screw"),
     {"flow_cfm": _ess["flow_cfm"], "power_hp": _ess["power_hp"], "energy_mmbtu_per_year": _ess["energy_mmbtu"],
      "energy_kwh_per_year": _ess["energy_kwh"]}),
    ("essentials",
     dict(diameter_in=0.125, line_psig=115, hours=8520, inlet_temp_f=92, line_temp_f=72, motor_eff=0.915,
          adiabatic_eff=0.82),
     {"energy_kwh_per_year": _ess["energy_kwh"]}),
    ("essentials-nbs", dict(diameter_in="1/8", hours=8760),
     {"energy_kwh_per_year": essentials.nbs_table_kwh(1 / 8, 8760), "table_kwh_per_hour_per_leak": 3.4}),
    ("workbook", dict(diameter_in="1/4", line_psig=110, hours=2080, line_temp_f=75, inlet_temp_f=90),
     {"mass_flow_lbm_per_hr": _wb["mass_flow_lbm_hr"], "kwh_per_lbm": _wb["kwh_per_lbm"],
      "energy_kwh_per_year": _wb["energy_kwh"]}),
    ("tipsheet", dict(diameter_in="1/32", psig=90, hours=7000, n_leaks=100, usd_per_kwh=0.05),
     {"leak_cfm_per_leak": _ts_cfm, "energy_kwh_per_year": tipsheet.annual_energy_kwh(_ts_cfm, 7000, 0.18, 100),
      "cost_usd_per_year": tipsheet.annual_cost(100, tipsheet.LEAKAGE_CFM[90][tipsheet.DIAMETERS[1]], 0.61, 0.18, 7000, 0.05)}),
    ("ump-leakdown", dict(volume_ft3=100, pressure_drop_psi=50, minutes=2),
     {"leak_scfm": ump.leakdown_scfm(100, 50, 2)}),
    ("ump-savings", dict(kw_full_load=67.5, cfm_rated=360, hours=4160, ccaf="screw_variable_speed", leak_scfm=58),
     {"energy_kwh_per_year": ump.annual_energy_kwh(58, 67.5, 360, 4160, "screw_variable_speed"), "ccaf_value": 0.97}),
    ("ump-savings", dict(kw_full_load=67.5, cfm_rated=360, hours=4160, ccaf=0.97, leak_scfm=58),
     {"energy_kwh_per_year": ump.annual_energy_kwh(58, 67.5, 360, 4160, 0.97)}),
    ("ump-savings", dict(kw_full_load=0.18, cfm_rated=1, hours=8760, ccaf="screw_load_unload_1gal_per_cfm",
                         diameter_in="1/8", psig=100),
     {"leak_scfm": ump.table6_cfm(1 / 8, 100, "sharp"),
      "energy_kwh_per_year": ump.annual_energy_kwh(ump.table6_cfm(1 / 8, 100, "sharp"), 0.18, 1, 8760,
                                                   "screw_load_unload_1gal_per_cfm")}),
    ("schmidt-moss", dict(diameter_in="1/16", line_psig=100),
     {"flow_scfm": schmidt.moss_scfm(1 / 16, 100 + 14.7, 0.61)}),
    ("schmidt-moss", dict(diameter_in="1/4", line_psig=110, c=0.9),
     {"flow_scfm": schmidt.moss_scfm(1 / 4, 110 + 14.7, 0.9)}),
    ("schmidt-savings", dict(leak_cfm=70, hours=4000, control="load_unload"),
     {"rule_of_thumb_kw": _rule, "rule_of_thumb_kwh_per_year": _rule * 4000,
      "control_corrected_kw": schmidt.control_corrected_kw(70, schmidt.FP0_FIGURE2["load_unload"])}),
    ("schmidt-demand", dict(flp_kw=52, flc_cfm=265, fc_before=0.47, delta_cfm=70, fp0=0.55),
     {"savings_kw": _dem["savings_kw"], "fc_after": _dem["fc_after"], "p_before_kw": _dem["p_before_kw"]}),
    ("compare", {}, {"rows": compare.run()}),
    ("tables", {}, {"ump_ccaf": dict(ump.CCAF), "essentials_adiabatic_efficiency": dict(essentials.ADIABATIC_EFFICIENCY)}),

    # ---- non-default optional inputs (added after the independent review of 2026-11-29) ----
    # Every optional input is set to a value that is not its default, so a command line or MCP tool that
    # drops it, renames it or converts its unit wrongly gives a different number and the test fails.
    # Expected values come from direct calls of the method modules, with different values per input.
    ("essentials",
     dict(diameter_in="1/8", line_psig=100, hours=6000, inlet_temp_f=85, line_temp_f=70, motor_eff=0.92,
          adiabatic_eff=0.75, discharge_psig=125, stages=2, n_leaks=3, atm_psia=14.2, cd=0.65),
     {"flow_cfm": _ess_opt["flow_cfm"], "power_hp": _ess_opt["power_hp"],
      "energy_mmbtu_per_year": _ess_opt["energy_mmbtu"], "energy_kwh_per_year": _ess_opt["energy_kwh"]}),
    ("essentials-nbs", dict(diameter_in=0.25, hours=4000),
     {"energy_kwh_per_year": essentials.nbs_table_kwh(1 / 4, 4000)}),
    ("workbook",
     dict(diameter_in="1/4", line_psig=95, hours=3000, line_temp_f=80, inlet_temp_f=95, discharge_psig=125,
          k=0.7, eff=0.8, load_factor=0.5, atm_psia=14.2),
     {"mass_flow_lbm_per_hr": _wb_opt["mass_flow_lbm_hr"], "kwh_per_lbm": _wb_opt["kwh_per_lbm"],
      "energy_kwh_per_year": _wb_opt["energy_kwh"]}),
    ("tipsheet",
     dict(diameter_in="1/16", psig=70, hours=5000, orifice="rounded", kw_per_cfm=0.2, n_leaks=5, usd_per_kwh=0.08),
     {"leak_cfm_per_leak": _ts_cfm_opt,
      "energy_kwh_per_year": tipsheet.annual_energy_kwh(_ts_cfm_opt, 5000, 0.2, 5),
      "cost_usd_per_year": tipsheet.annual_cost(5, tipsheet.leakage_cfm(1 / 16, 70, "table"),
                                                tipsheet.ORIFICE_FACTOR["rounded"], 0.2, 5000, 0.08)}),
    ("ump-leakdown", dict(volume_ft3=100, pressure_drop_psi=50, minutes=2, p_alt_psia=13.5),
     {"leak_scfm": ump.leakdown_scfm(100, 50, 2, 13.5)}),
    ("ump-savings",
     dict(kw_full_load=67.5, cfm_rated=360, hours=4160, ccaf="screw_variable_speed", diameter_in="1/8", psig=90,
          orifice="rounded"),
     {"leak_scfm": ump.table6_cfm(1 / 8, 90, "rounded"),
      "energy_kwh_per_year": ump.annual_energy_kwh(ump.table6_cfm(1 / 8, 90, "rounded"), 67.5, 360, 4160,
                                                   "screw_variable_speed")}),
    ("schmidt-moss", dict(diameter_in="1/4", line_psig=110, c=0.9, atm_psia=14.2),
     {"flow_scfm": schmidt.moss_scfm(1 / 4, 110 + 14.2, 0.9), "line_psia": 110 + 14.2}),
    ("schmidt-savings",
     dict(leak_cfm=70, hours=4000, control="load_unload", cfm_per_bhp=4.5, kw_per_hp=0.746, motor_eff=0.92),
     {"rule_of_thumb_kw": _rule_opt, "rule_of_thumb_kwh_per_year": _rule_opt * 4000,
      "control_corrected_kw": _ccorr_opt, "control_corrected_kwh_per_year": _ccorr_opt * 4000}),
    ("schmidt-savings", dict(leak_cfm=70, hours=3000, fp0=0.4),
     {"fp0": 0.4, "control_corrected_kw": schmidt.control_corrected_kw(70, 0.4),
      "control_corrected_kwh_per_year": schmidt.control_corrected_kw(70, 0.4) * 3000}),
    ("schmidt-demand",
     dict(flp_kw=52, flc_cfm=265, fc_before=0.8, delta_cfm=70, control="load_unload", hours=6000),
     {"fp0": schmidt.FP0_FIGURE2["load_unload"], "savings_kw": _dem_opt["savings_kw"],
      "savings_kwh_per_year": _dem_opt["savings_kw"] * 6000}),
    ("compare",
     dict(diameter_in=0.25, line_psig=90, hours=4000, air_temp_f=80, motor_eff=0.92,
          compressor="reciprocating_single_stage", kw_per_cfm=0.2),
     {"rows": compare.run(dict(compare.REFERENCE, diameter_in=0.25, line_psig=90, hours=4000, air_temp_f=80,
                               motor_eff=0.92, compressor="reciprocating_single_stage", kw_per_cfm=0.2))}),
]

# printed values the same inputs must reproduce (examples.py ids)
PRINTED = [
    ("tipsheet", 4, "cost_usd_per_year", 5611, 0.0005),       # TS-1
    ("ump-savings", 6, "energy_kwh_per_year", 43883, 0.0001),  # UMP-1
    ("schmidt-moss", 9, "flow_scfm", 3.96, 0.002),            # SK04-1
    ("schmidt-savings", 11, "rule_of_thumb_kwh_per_year", 55555, 0.0001),  # SK05-5
    ("schmidt-demand", 12, "savings_kw", 6.2, 0.01),          # SK04-5
]

# inputs the methods must reject (the error must reach the user, not a wrong number)
INVALID = [
    ("tipsheet", dict(diameter_in=0.124, psig=100, hours=8760)),              # not a table column
    ("essentials", dict(diameter_in="1/8", line_psig=10, hours=1, inlet_temp_f=70, line_temp_f=70, motor_eff=0.9,
                        compressor="rotary_screw")),                          # not choked
    ("essentials", dict(diameter_in="1/8", line_psig=100, hours=1, inlet_temp_f=70, line_temp_f=70, motor_eff=0.9)),
    ("ump-savings", dict(kw_full_load=67.5, cfm_rated=360, hours=1, ccaf="no_such_key", leak_scfm=58)),
    ("schmidt-demand", dict(flp_kw=52, flc_cfm=265, fc_before=0.2, delta_cfm=70, fp0=0.55)),  # FC after < 0
    ("ump-savings", dict(kw_full_load=67.5, cfm_rated=360, hours=4160, ccaf=97, leak_scfm=58)),  # percent, not fraction
    ("essentials", dict(diameter_in="1/8", line_psig=115, hours=8520, inlet_temp_f=92, line_temp_f=72, motor_eff=91.5,
                        compressor="rotary_screw")),                          # percent, not fraction
]
