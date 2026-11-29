"""One description of each published method, shared by the command line (:mod:`leakcalc.cli`)
and the MCP server (:mod:`leakcalc.mcp_server`).

Each ``run_*`` function below calls the calculation functions of one method module
unchanged and returns a plain dict::

    {"method": ..., "title": ..., "source": ..., "scope": ..., "leakcalc_version": ...,
     "inputs": {...resolved inputs...}, "results": {...}, "notes": [...]}

Result keys carry their unit in the name (for example ``energy_kwh_per_year``). Defaults are
the constants printed in each source, taken from the method modules. Nothing here reads
files, writes files or uses the network.

:data:`METHODS` lists every method with the unit and meaning of each input; the command line
and the MCP server are both built from it, so the two always expose the same inputs.
"""

import inspect
from dataclasses import dataclass, field
from fractions import Fraction

from . import __version__, compare, essentials, schmidt, tipsheet, ump, workbook
from .units import PSIA_STD_ATM

_NO_DEFAULT = inspect.Parameter.empty


def _length(x):
    """Inches from a number or a string such as "1/8" or "0.125"."""
    if isinstance(x, str):
        return float(Fraction(x.strip()))
    return float(x)


def _fp0(fp0, control):
    if (fp0 is None) == (control is None):
        raise ValueError("give exactly one of fp0 (a number) or control (a key of the Figure 2 table)")
    if control is not None:
        if control not in schmidt.FP0_FIGURE2:
            raise ValueError(f"unknown control {control!r}; choose from {sorted(schmidt.FP0_FIGURE2)}")
        return schmidt.FP0_FIGURE2[control], f"Figure 2 of Schmidt & Kissock (2005), {control} (read by eye, approximate)"
    return float(fp0), "given"


def _out(method, inputs, results, notes=()):
    m = BY_NAME[method]
    return {"method": m.name, "title": m.title, "source": m.source, "scope": m.scope,
            "leakcalc_version": __version__, "inputs": inputs, "results": results, "notes": list(notes)}


# ----------------------------------------------------------------------------- run functions

def run_essentials(diameter_in, line_psig, hours, inlet_temp_f, line_temp_f, motor_eff, compressor=None,
                   adiabatic_eff=None, discharge_psig=None, stages=1, n_leaks=1, atm_psia=PSIA_STD_ATM,
                   cd=essentials.CD_SQUARE_EDGED):
    if (compressor is None) == (adiabatic_eff is None):
        raise ValueError("give exactly one of compressor (a type from the manual's list) or adiabatic_eff (a number)")
    if compressor is not None:
        if compressor not in essentials.ADIABATIC_EFFICIENCY:
            raise ValueError(f"unknown compressor {compressor!r}; choose from {sorted(essentials.ADIABATIC_EFFICIENCY)}")
        ea = essentials.ADIABATIC_EFFICIENCY[compressor]
    else:
        ea = float(adiabatic_eff)
    d = _length(diameter_in)
    r = essentials.leak_savings(d, line_psig, hours, inlet_temp_f, line_temp_f, ea, motor_eff,
                                discharge_psig=discharge_psig, stages=stages, n_leaks=n_leaks, atm_psia=atm_psia, cd=cd)
    inputs = {"diameter_in": d, "line_psig": line_psig, "hours": hours, "inlet_temp_f": inlet_temp_f,
              "line_temp_f": line_temp_f, "motor_eff": motor_eff, "compressor": compressor, "adiabatic_eff": ea,
              "discharge_psig": line_psig if discharge_psig is None else discharge_psig, "stages": stages,
              "n_leaks": n_leaks, "atm_psia": atm_psia, "cd": cd}
    results = {"flow_cfm": r["flow_cfm"], "power_hp": r["power_hp"],
               "energy_mmbtu_per_year": r["energy_mmbtu"], "energy_kwh_per_year": r["energy_kwh"]}
    return _out("essentials", inputs, results,
                ["kWh/yr uses 0.745700 kW/hp; the manual's MMBtu value uses C8 = 0.002545 MMBtu/hp-h (about 0.02 % apart)."])


def run_essentials_nbs(diameter_in, hours):
    d = _length(diameter_in)
    ft3_yr, kwh_h = essentials.NBS_TABLE_100PSI.get(d, (None, None))
    kwh = essentials.nbs_table_kwh(d, hours)
    return _out("essentials-nbs", {"diameter_in": d, "hours": hours},
                {"table_free_air_ft3_per_year": ft3_yr, "table_kwh_per_hour_per_leak": kwh_h, "energy_kwh_per_year": kwh},
                ["Table 6.3 is for 100 psi only; energy is for one leak."])


def run_workbook(diameter_in, line_psig, hours, line_temp_f, inlet_temp_f, discharge_psig=None,
                 k=workbook.NOZZLE_COEFF, eff=workbook.COMPRESSOR_EFF, load_factor=workbook.PARTIAL_LOAD_FACTOR,
                 atm_psia=PSIA_STD_ATM):
    d = _length(diameter_in)
    r = workbook.leak_savings(d, line_psig, hours, line_temp_f, inlet_temp_f, discharge_psig=discharge_psig,
                              k=k, eff=eff, load_factor=load_factor, atm_psia=atm_psia)
    inputs = {"diameter_in": d, "line_psig": line_psig, "hours": hours, "line_temp_f": line_temp_f,
              "inlet_temp_f": inlet_temp_f, "discharge_psig": line_psig if discharge_psig is None else discharge_psig,
              "k": k, "eff": eff, "load_factor": load_factor, "atm_psia": atm_psia}
    results = {"mass_flow_lbm_per_hr": r["mass_flow_lbm_hr"], "kwh_per_lbm": r["kwh_per_lbm"],
               "energy_kwh_per_year": r["energy_kwh"]}
    return _out("workbook", inputs, results)


def run_tipsheet(diameter_in, psig, hours, orifice="sharp", kw_per_cfm=tipsheet.KW_PER_CFM, n_leaks=1, usd_per_kwh=None):
    d = _length(diameter_in)
    cfm = tipsheet.leakage_cfm(d, psig, orifice)
    results = {"leak_cfm_per_leak": cfm, "orifice_factor": tipsheet.ORIFICE_FACTOR[orifice],
               "energy_kwh_per_year": tipsheet.annual_energy_kwh(cfm, hours, kw_per_cfm, n_leaks)}
    if usd_per_kwh is not None:
        results["cost_usd_per_year"] = tipsheet.annual_cost(n_leaks, tipsheet.leakage_cfm(d, psig, "table"),
                                                            tipsheet.ORIFICE_FACTOR[orifice], kw_per_cfm, hours, usd_per_kwh)
    notes = ["Only the tabulated pressures and diameters are allowed; the source gives no interpolation."]
    if orifice == "table":
        notes.append("The Tip Sheet says table values should be multiplied by 0.97 (rounded) or 0.61 (sharp); "
                     "'table' (factor 1.0) is shown for reference only.")
    return _out("tipsheet", {"diameter_in": d, "psig": psig, "hours": hours, "orifice": orifice,
                             "kw_per_cfm": kw_per_cfm, "n_leaks": n_leaks, "usd_per_kwh": usd_per_kwh}, results, notes)


def run_ump_leakdown(volume_ft3, pressure_drop_psi, minutes, p_alt_psia=14.7):
    q = ump.leakdown_scfm(volume_ft3, pressure_drop_psi, minutes, p_alt_psia)
    return _out("ump-leakdown", {"volume_ft3": volume_ft3, "pressure_drop_psi": pressure_drop_psi, "minutes": minutes,
                                 "p_alt_psia": p_alt_psia}, {"leak_scfm": q},
                ["The 1.25 multiplier assumes the test runs down to about half the starting pressure (UMP p. 17)."])


def run_ump_savings(kw_full_load, cfm_rated, hours, ccaf, leak_scfm=None, diameter_in=None, psig=None, orifice="sharp"):
    by_table = diameter_in is not None or psig is not None
    if (leak_scfm is None) == (not by_table):
        raise ValueError("give either leak_scfm, or diameter_in and psig (UMP Table 6), not both")
    if by_table:
        if diameter_in is None or psig is None:
            raise ValueError("Table 6 needs both diameter_in and psig")
        d = _length(diameter_in)
        q = ump.table6_cfm(d, psig, orifice)
    else:
        d = None
        q = float(leak_scfm)
    if isinstance(ccaf, str):
        try:
            ccaf = float(ccaf)
        except ValueError:
            if ccaf not in ump.CCAF:
                raise ValueError(f"unknown CCAF key {ccaf!r}; choose from {sorted(ump.CCAF)} or give a number") from None
    ccaf_value = ump.CCAF[ccaf] if isinstance(ccaf, str) else float(ccaf)
    kwh = ump.annual_energy_kwh(q, kw_full_load, cfm_rated, hours, ccaf)
    inputs = {"kw_full_load": kw_full_load, "cfm_rated": cfm_rated, "hours": hours, "ccaf": ccaf,
              "leak_scfm": leak_scfm, "diameter_in": d, "psig": psig, "orifice": orifice if by_table else None}
    return _out("ump-savings", inputs, {"leak_scfm": q, "ccaf_value": ccaf_value, "energy_kwh_per_year": kwh},
                ["Equation 12 applies only to a single trim compressor in a system that is well controlled and "
                 "operates predictably (UMP p. 18); otherwise UMP requires the CFM-bin method, not implemented here."])


def run_schmidt_moss(diameter_in, line_psig, c=schmidt.C_ROUGH_LEAK, atm_psia=PSIA_STD_ATM):
    d = _length(diameter_in)
    psia = line_psig + atm_psia
    return _out("schmidt-moss", {"diameter_in": d, "line_psig": line_psig, "c": c, "atm_psia": atm_psia},
                {"line_psia": psia, "flow_scfm": schmidt.moss_scfm(d, psia, c)},
                ["The Moss equation fixes the air temperature at 530 R (70 F)."])


def run_schmidt_savings(leak_cfm, hours=None, fp0=None, control=None, cfm_per_bhp=schmidt.CFM_PER_BHP,
                        kw_per_hp=schmidt.KW_PER_HP_AS_PRINTED, motor_eff=schmidt.MOTOR_EFF):
    rot = schmidt.rule_of_thumb_kw(leak_cfm, cfm_per_bhp, kw_per_hp, motor_eff)
    results = {"rule_of_thumb_kw": rot}
    notes = ["The papers present the rule of thumb as the method that overestimates savings because it ignores control mode."]
    fp0_value, fp0_from = (None, None)
    if fp0 is not None or control is not None:
        fp0_value, fp0_from = _fp0(fp0, control)
        results["fp0"] = fp0_value
        results["control_corrected_kw"] = schmidt.control_corrected_kw(leak_cfm, fp0_value, cfm_per_bhp, kw_per_hp, motor_eff)
        notes.append(f"FP0 source: {fp0_from}.")
    if hours is not None:
        results["rule_of_thumb_kwh_per_year"] = rot * hours
        if "control_corrected_kw" in results:
            results["control_corrected_kwh_per_year"] = results["control_corrected_kw"] * hours
    inputs = {"leak_cfm": leak_cfm, "hours": hours, "fp0": fp0, "control": control, "cfm_per_bhp": cfm_per_bhp,
              "kw_per_hp": kw_per_hp, "motor_eff": motor_eff}
    return _out("schmidt-savings", inputs, results, notes)


def run_schmidt_demand(flp_kw, flc_cfm, fc_before, delta_cfm, fp0=None, control=None, hours=None):
    fp0_value, fp0_from = _fp0(fp0, control)
    r = schmidt.demand_reduction_kw(flp_kw, flc_cfm, fp0_value, fc_before, delta_cfm)
    results = {"fp0": fp0_value, "fc_after": r["fc_after"], "p_before_kw": r["p_before_kw"],
               "p_after_kw": r["p_after_kw"], "savings_kw": r["savings_kw"]}
    if hours is not None:
        results["savings_kwh_per_year"] = r["savings_kw"] * hours
    inputs = {"flp_kw": flp_kw, "flc_cfm": flc_cfm, "fc_before": fc_before, "delta_cfm": delta_cfm, "fp0": fp0,
              "control": control, "hours": hours}
    return _out("schmidt-demand", inputs, results,
                [f"FP0 source: {fp0_from}.", "Single-compressor linear model; FC before and after must stay within [0, 1]."])


def run_compare(diameter_in=compare.REFERENCE["diameter_in"], line_psig=compare.REFERENCE["line_psig"],
                hours=compare.REFERENCE["hours"], air_temp_f=compare.REFERENCE["air_temp_f"],
                motor_eff=compare.REFERENCE["motor_eff"], compressor=compare.REFERENCE["compressor"],
                kw_per_cfm=compare.REFERENCE["kw_per_cfm"]):
    ref = {"diameter_in": _length(diameter_in), "line_psig": line_psig, "hours": hours, "air_temp_f": air_temp_f,
           "motor_eff": motor_eff, "compressor": compressor, "kw_per_cfm": kw_per_cfm}
    rows = compare.run(ref)
    ratio, lo, hi = compare.spread(rows, "core")
    results = {"rows": rows, "core_spread": {"max_over_min": ratio, "min_kwh_per_year": lo, "max_kwh_per_year": hi}}
    return _out("compare", ref, results,
                ["A scenario comparison of published assumptions, not a controlled test of the equations alone.",
                 "Tip Sheet #3 and UMP rows appear only for tabulated pressures and diameters; the NBS row only at 100 psig."])


def run_tables():
    return _out("tables", {}, {
        "essentials_adiabatic_efficiency": dict(essentials.ADIABATIC_EFFICIENCY),
        "essentials_nbs_table_100psi": {str(Fraction(d).limit_denominator(64)): {"free_air_ft3_per_year": v[0],
                                                                                 "kwh_per_hour_per_leak": v[1]}
                                        for d, v in essentials.NBS_TABLE_100PSI.items()},
        "tipsheet_leakage_cfm": {str(p): {str(d): v for d, v in row.items()} for p, row in tipsheet.LEAKAGE_CFM.items()},
        "tipsheet_orifice_factor": dict(tipsheet.ORIFICE_FACTOR),
        "ump_ccaf": dict(ump.CCAF),
        "schmidt_fp0_figure2": dict(schmidt.FP0_FIGURE2),
        "schmidt_fp0_text_ranges": {k: list(v) for k, v in schmidt.FP0_TEXT_RANGES.items()},
    }, ["Constants exactly as stored in the method modules; see each module's docstring for page references."])


# ----------------------------------------------------------------------------- method catalogue

@dataclass(frozen=True)
class Param:
    """One input. ``kind``: 'float', 'int', 'str', 'length' (inches: number or "1/8"),
    'number_or_key' (a number or a key of a named table)."""
    name: str
    kind: str
    help: str
    choices: tuple = ()
    default: object = _NO_DEFAULT      # filled from the run function's signature

    @property
    def required(self):
        return self.default is _NO_DEFAULT


@dataclass(frozen=True)
class Method:
    name: str          # command-line subcommand
    tool: str          # MCP tool name
    title: str
    source: str
    scope: str
    func: object
    params: tuple = field(default_factory=tuple)

    def description(self):
        return f"{self.title}\n\nSource: {self.source}\n\nScope: {self.scope}"


_ESS_COMPRESSORS = tuple(essentials.ADIABATIC_EFFICIENCY)
_FP0_KEYS = tuple(schmidt.FP0_FIGURE2)
_D = "leak (hole) diameter, inches; a number or a fraction such as 1/8"

_SPECS = [
    ("essentials", "essentials_leak_savings",
     "Essentials of Industrial Assessments v3.0: choked orifice flow + adiabatic compression power",
     "Muller, Simek, Mak & Mitrovic (2015), Essentials of Industrial Assessments v3.0, Rutgers CAES, "
     "printed pp. 195-198 (flow p. 195, power pp. 196-197, annual energy p. 198)",
     "Choked (sonic) flow only: atmospheric / line absolute pressure below 0.5283 (about 13.1 psig and above at 14.7 psia). "
     "Square-edged orifice (Cd 0.8) unless cd is given. Energy is the electrical input of the compressor that supplies the leak.",
     run_essentials,
     [Param("diameter_in", "length", _D),
      Param("line_psig", "float", "line pressure at the leak, psig"),
      Param("hours", "float", "hours per year the leak is pressurised, h/yr"),
      Param("inlet_temp_f", "float", "compressor inlet air temperature, degrees F"),
      Param("line_temp_f", "float", "air temperature in the line at the leak, degrees F"),
      Param("motor_eff", "float", "motor efficiency, fraction (for example 0.90)"),
      Param("compressor", "str", "compressor type; sets the adiabatic efficiency from the manual's list (pp. 196-197). "
            "Give this or adiabatic_eff", _ESS_COMPRESSORS),
      Param("adiabatic_eff", "float", "adiabatic (isentropic) compressor efficiency, fraction. Give this or compressor"),
      Param("discharge_psig", "float", "compressor discharge pressure, psig; defaults to line_psig"),
      Param("stages", "int", "number of compression stages"),
      Param("n_leaks", "int", "number of identical leaks"),
      Param("atm_psia", "float", "atmospheric pressure, psia"),
      Param("cd", "float", "coefficient of discharge (0.8 = square-edged orifice, p. 196)")]),
    ("essentials-nbs", "essentials_nbs_table",
     "Essentials v3.0 Table 6.3 (National Bureau of Standards): energy wasted per leak at 100 psi",
     "Muller et al. (2015), Essentials of Industrial Assessments v3.0, Table 6.3, printed p. 189",
     "100 psi only; diameters 1/32, 1/16, 1/8, 1/4 and 3/8 in only; one leak.",
     run_essentials_nbs,
     [Param("diameter_in", "length", "leak diameter, inches: one of 1/32, 1/16, 1/8, 1/4, 3/8"),
      Param("hours", "float", "hours per year the leak is pressurised, h/yr")]),
    ("workbook", "workbook_leak_savings",
     "Self-Assessment Workbook v2.0: Fliegner's formula + isothermal compression energy",
     "Muller & Papadaratsakis (2003), Self-Assessment Workbook for Small Manufacturers v2.0, Rutgers CAES, "
     "Section 4.15, printed pp. 77-79",
     "Choked flow through a hole (Fliegner's formula). Isothermal compression with an overall efficiency; "
     "the partial-load factor 0.6 is the workbook's estimate, not a measured value.",
     run_workbook,
     [Param("diameter_in", "length", _D),
      Param("line_psig", "float", "line pressure at the leak, psig"),
      Param("hours", "float", "hours per year the leak is pressurised, h/yr"),
      Param("line_temp_f", "float", "air temperature in the line, degrees F (used in Fliegner's formula)"),
      Param("inlet_temp_f", "float", "compressor inlet air temperature, degrees F (used in the compression energy)"),
      Param("discharge_psig", "float", "compressor discharge pressure, psig; defaults to line_psig"),
      Param("k", "float", "nozzle coefficient (p. 78: usually 0.6 to 0.7)"),
      Param("eff", "float", "compressor efficiency, fraction (p. 78)"),
      Param("load_factor", "float", "average partial-load factor, fraction (p. 79)"),
      Param("atm_psia", "float", "atmospheric pressure, psia")]),
    ("tipsheet", "tipsheet_leak_savings",
     "DOE Compressed Air Tip Sheet #3: leakage-rate table x orifice factor x 0.18 kW per cfm",
     "U.S. DOE (2004), Compressed Air Tip Sheet #3: Minimize Compressed Air Leaks, DOE/GO-102004-1964, pp. 1-2",
     "Tabulated cells only: 70, 80, 90, 100, 125 psig and 1/64, 1/32, 1/16, 1/8, 1/4, 3/8 in; no interpolation.",
     run_tipsheet,
     [Param("diameter_in", "length", "leak diameter, inches: one of 1/64, 1/32, 1/16, 1/8, 1/4, 3/8"),
      Param("psig", "int", "line pressure, psig: one of the table rows", tuple(tipsheet.LEAKAGE_CFM)),
      Param("hours", "float", "hours per year the leak is pressurised, h/yr"),
      Param("orifice", "str", "orifice correction: sharp (x 0.61), rounded (x 0.97) or table (x 1.0, reference only)",
            tuple(tipsheet.ORIFICE_FACTOR)),
      Param("kw_per_cfm", "float", "compressor specific power, kW per cfm (Tip Sheet: about 18 kW/100 cfm)"),
      Param("n_leaks", "int", "number of identical leaks"),
      Param("usd_per_kwh", "float", "electricity price, $/kWh; if given, annual cost is also reported")]),
    ("ump-leakdown", "ump_leakdown_test",
     "UMP Chapter 22 Equation 11: leak flow from a leak-down test",
     "Benton, Burns & Zahlan (2021), UMP Chapter 22: Compressed Air Evaluation Protocol, NREL/SR-7A40-77820, "
     "Equation 11, printed p. 17",
     "Needs a measured pressure decay with the compressors off; the 1.25 factor assumes the test runs to about half "
     "the starting pressure.",
     run_ump_leakdown,
     [Param("volume_ft3", "float", "system volume (receivers and piping), ft3"),
      Param("pressure_drop_psi", "float", "pressure drop during the test, psi"),
      Param("minutes", "float", "test duration, minutes"),
      Param("p_alt_psia", "float", "atmospheric pressure at the site's altitude, psia")]),
    ("ump-savings", "ump_leak_savings",
     "UMP Chapter 22 Equation 12: simplified leak savings with the control adjustment factor CCAF",
     "Benton, Burns & Zahlan (2021), UMP Chapter 22, NREL/SR-7A40-77820, Equation 12 p. 18, Table 5 (CCAF) p. 19, "
     "Table 6 (leak rates) p. 20",
     "One trim compressor carries the variable load, the number of running compressors does not change, and the "
     "system is well controlled and operates predictably (p. 18). Otherwise UMP requires the CFM-bin method (not implemented).",
     run_ump_savings,
     [Param("kw_full_load", "float", "trim compressor full-load power, kW"),
      Param("cfm_rated", "float", "trim compressor rated capacity, cfm"),
      Param("hours", "float", "hours per year, h/yr"),
      Param("ccaf", "number_or_key", "control adjustment factor: a number, or a Table 5 key: " + ", ".join(ump.CCAF)),
      Param("leak_scfm", "float", "repaired leak flow, scfm. Give this, or diameter_in and psig"),
      Param("diameter_in", "length", "leak diameter for Table 6, inches (with psig)"),
      Param("psig", "int", "line pressure for Table 6, psig (with diameter_in)", tuple(tipsheet.LEAKAGE_CFM)),
      Param("orifice", "str", "Table 6 orifice correction (UMP requires one): sharp (x 0.61) or rounded (x 0.97)",
            ("sharp", "rounded"))]),
    ("schmidt-moss", "schmidt_moss_flow",
     "Schmidt & Kissock (2004) Moss equation: leak flow in scfm",
     "Schmidt & Kissock (2004), Estimating Energy Savings in Compressed Air Systems, Univ. of Dayton, Eq. 16, PDF p. 8",
     "Choked flow; air temperature fixed at 530 R (70 F). C 0.61 for leaks, 0.9 for smooth tubes (PDF p. 9).",
     run_schmidt_moss,
     [Param("diameter_in", "length", _D),
      Param("line_psig", "float", "line pressure, psig (converted to psia with atm_psia)"),
      Param("c", "float", "discharge coefficient (0.61 for leaks; 0.9 smooth tube)"),
      Param("atm_psia", "float", "atmospheric pressure, psia")]),
    ("schmidt-savings", "schmidt_leak_savings",
     "Schmidt & Kissock: rule-of-thumb leak savings and the control-mode correction (1 - FP0)",
     "Schmidt & Kissock (2004) PDF pp. 8-9; Schmidt & Kissock (2005) ACEEE Summer Study, Eq. 1 p. 1-134, "
     "Figure 2 p. 1-133, p. 1-136",
     "Single compressor sized by 4.2 cfm/bhp; linear part-load model FP = FP0 + (1 - FP0) FC. "
     "FP0 values from Figure 2 were read by eye and are approximate.",
     run_schmidt_savings,
     [Param("leak_cfm", "float", "leak flow removed, cfm"),
      Param("hours", "float", "hours per year, h/yr; if given, kWh/yr is also reported"),
      Param("fp0", "float", "fraction of full-load power at zero output (FP0); give this or control for the corrected value"),
      Param("control", "str", "control type; FP0 read from Figure 2 (2005)", _FP0_KEYS),
      Param("cfm_per_bhp", "float", "compressor specific capacity, cfm per brake horsepower"),
      Param("kw_per_hp", "float", "kW per hp as printed in the papers"),
      Param("motor_eff", "float", "motor efficiency, fraction")]),
    ("schmidt-demand", "schmidt_demand_reduction",
     "Schmidt & Kissock linear part-load model: average-power reduction when demand falls",
     "Schmidt & Kissock (2004) PDF pp. 8-9; Schmidt & Kissock (2005) Eq. 1-4 p. 1-134, p. 1-136",
     "Single compressor; FC before and after the change must be within [0, 1].",
     run_schmidt_demand,
     [Param("flp_kw", "float", "full-load power, kW"),
      Param("flc_cfm", "float", "full-load capacity, cfm"),
      Param("fc_before", "float", "fraction of full-load capacity before the change"),
      Param("delta_cfm", "float", "demand reduction (for example the repaired leak flow), cfm"),
      Param("fp0", "float", "fraction of full-load power at zero output (FP0); give this or control"),
      Param("control", "str", "control type; FP0 read from Figure 2 (2005)", _FP0_KEYS),
      Param("hours", "float", "hours per year, h/yr; if given, kWh/yr is also reported")]),
    ("compare", "compare_methods",
     "The same leak evaluated by a selection of the methods, each with its own published defaults",
     "leakcalc.compare (see docs/algorithm_comparison.md); each row names its own source and pages",
     "A scenario comparison of published assumptions, not a controlled test of the equations alone. "
     "The leak-down test is not included.",
     run_compare,
     [Param("diameter_in", "length", _D),
      Param("line_psig", "float", "line pressure, psig"),
      Param("hours", "float", "hours per year, h/yr"),
      Param("air_temp_f", "float", "inlet and line air temperature, degrees F"),
      Param("motor_eff", "float", "motor efficiency, fraction"),
      Param("compressor", "str", "compressor type for the Essentials adiabatic efficiency", _ESS_COMPRESSORS),
      Param("kw_per_cfm", "float", "specific power for Tip Sheet #3 and UMP rows, kW per cfm")]),
    ("tables", "list_tables",
     "The published tables and constants used by the methods (CCAF, efficiencies, FP0, leak-rate tables)",
     "See each module's docstring for page references",
     "Reference data only; no calculation.",
     run_tables, []),
]


def _build():
    methods = []
    for name, tool, title, source, scope, func, params in _SPECS:
        sig = inspect.signature(func)
        if [p.name for p in params] != list(sig.parameters):
            raise RuntimeError(f"parameter list of {name} does not match {func.__name__}")
        filled = tuple(Param(p.name, p.kind, p.help, p.choices, sig.parameters[p.name].default) for p in params)
        methods.append(Method(name, tool, title, source, scope, func, filled))
    return tuple(methods)


METHODS = _build()
BY_NAME = {m.name: m for m in METHODS}
