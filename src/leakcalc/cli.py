"""Command line for leakcalc: one subcommand per published method.

    leakcalc tipsheet --diameter-in 1/8 --psig 100 --hours 8760
    leakcalc essentials --diameter-in 1/8 --line-psig 115 --hours 8520 --inlet-temp-f 92 \\
        --line-temp-f 72 --motor-eff 0.915 --compressor rotary_screw --json
    leakcalc compare
    leakcalc <subcommand> --help      (units and source pages of every input)

Output is a readable table by default; ``--json`` prints the full-precision result as JSON.
The calculations are those of the method modules, unchanged (see :mod:`leakcalc.interface`).
"""

import argparse
import json
import math
import sys

from . import __version__
from .interface import METHODS, _length


def _number_or_key(text):
    try:
        return float(text)
    except ValueError:
        return text


_CLI_TYPE = {"float": float, "int": int, "str": str, "length": _length, "number_or_key": _number_or_key}


def build_parser():
    p = argparse.ArgumentParser(
        prog="leakcalc",
        description="Reference implementations of published methods for estimating compressed-air leak repair "
                    "savings. Each subcommand runs one method with that source's own constants as defaults.",
        epilog="Run 'leakcalc <subcommand> --help' for the units and source of every input.")
    p.add_argument("--version", action="version", version=f"leakcalc {__version__}")
    sub = p.add_subparsers(dest="method", metavar="<subcommand>", required=True)
    for m in METHODS:
        sp = sub.add_parser(m.name, help=m.title, description=m.description(),
                            formatter_class=argparse.RawDescriptionHelpFormatter)
        for prm in m.params:
            kw = {"type": _CLI_TYPE[prm.kind], "dest": prm.name}
            if prm.choices:
                kw["choices"] = prm.choices
            help_text = prm.help
            if prm.required:
                kw["required"] = True
                help_text += " (required)"
            else:
                kw["default"] = prm.default
                if prm.default is not None:
                    help_text += f" (default: {prm.default})"
            sp.add_argument("--" + prm.name.replace("_", "-"), help=help_text.replace("%", "%%"), **kw)
        sp.add_argument("--json", action="store_true", help="print the result as JSON (full precision)")
    return p


def _fmt(v):
    if isinstance(v, float):
        if math.isfinite(v) and v != 0 and (abs(v) >= 1e7 or abs(v) < 1e-3):
            return f"{v:.6g}"
        return f"{v:,.6g}" if abs(v) >= 1000 else f"{v:.6g}"
    if v is None:
        return "-"
    return str(v)


def _table(pairs, indent="  "):
    pairs = list(pairs)
    if not pairs:
        return []
    w = max(len(k) for k, _ in pairs)
    return [f"{indent}{k.ljust(w)}  {_fmt(v)}" for k, v in pairs]


def format_text(result):
    """Human-readable rendering of a result dict from :mod:`leakcalc.interface`."""
    lines = [result["title"], f"Source: {result['source']}", f"Scope:  {result['scope']}", ""]
    if result["inputs"]:
        lines += ["Inputs"] + _table(result["inputs"].items()) + [""]
    res = result["results"]
    if result["method"] == "compare":
        rows = res["rows"]
        w = max(len(r["method"]) for r in rows)
        lines += ["Results (kWh/yr for the same leak)", f"  {'method'.ljust(w)}  {'flow scfm':>10}  {'kWh/yr':>10}  group"]
        for r in rows:
            lines.append(f"  {r['method'].ljust(w)}  {_fmt(r['flow_scfm']):>10}  {_fmt(r['kwh_per_year']):>10}  {r['group']}")
        s = res["core_spread"]
        lines += ["", f"Core rows: max / min = {_fmt(s['max_over_min'])} "
                      f"({_fmt(s['min_kwh_per_year'])} to {_fmt(s['max_kwh_per_year'])} kWh/yr)"]
    elif result["method"] == "tables":
        for name, table in res.items():
            lines += [name] + [f"  {k}: {v}" for k, v in table.items()] + [""]
    else:
        lines += ["Results"] + _table(res.items())
    if result["notes"]:
        lines += ["", "Notes"] + [f"  - {n}" for n in result["notes"]]
    lines.append(f"\nleakcalc {result['leakcalc_version']}")
    return "\n".join(lines)


def run(argv=None):
    """Parse ``argv`` and return the result dict (raises on invalid input)."""
    args = vars(build_parser().parse_args(argv))
    name = args.pop("method")
    method = next(m for m in METHODS if m.name == name)
    as_json = args.pop("json")
    return method.func(**args), as_json


def main(argv=None):
    try:
        result, as_json = run(argv)
    except (ValueError, KeyError) as e:
        msg = e.args[0] if isinstance(e, KeyError) and e.args else e
        print(f"leakcalc: error: {msg}", file=sys.stderr)
        return 2
    if as_json:
        print(json.dumps(result, indent=2))
    else:
        print(format_text(result))
    return 0


if __name__ == "__main__":
    sys.exit(main())
