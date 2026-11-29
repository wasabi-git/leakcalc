"""Command line: every subcommand gives the same numbers as calling the method module directly.

Run:  python -m unittest discover -s tests -v
"""

import contextlib
import io
import json
import math
import os
import subprocess
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "..", "src")
sys.path.insert(0, HERE)
sys.path.insert(0, SRC)

from cases import CASES, INVALID, PRINTED  # noqa: E402

from leakcalc import cli, interface  # noqa: E402


def argv_for(method, inputs, as_json=True):
    argv = [method]
    for k, v in inputs.items():
        argv += ["--" + k.replace("_", "-"), str(v)]
    return argv + (["--json"] if as_json else [])


def run_cli(argv):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = cli.main(argv)
    return code, out.getvalue(), err.getvalue()


class CommandLine(unittest.TestCase):
    def test_every_method_has_a_subcommand_and_a_case(self):
        sub = next(a for a in cli.build_parser()._actions if a.dest == "method")
        self.assertEqual(set(sub.choices), {m.name for m in interface.METHODS})
        self.assertEqual({c[0] for c in CASES}, {m.name for m in interface.METHODS})

    def test_every_optional_input_is_tested_with_a_non_default_value(self):
        # A subcommand or tool that silently drops an optional input must fail a test.
        for m in interface.METHODS:
            for prm in m.params:
                if prm.required:
                    continue
                with self.subTest(method=m.name, param=prm.name):
                    used = [c[1][prm.name] for c in CASES if c[0] == m.name and prm.name in c[1]]
                    self.assertTrue([v for v in used if v != prm.default],
                                    f"no case gives {m.name} --{prm.name} a non-default value")

    def test_json_matches_direct_calls(self):
        for i, (method, inputs, expected) in enumerate(CASES):
            with self.subTest(case=i, method=method):
                code, out, err = run_cli(argv_for(method, inputs))
                self.assertEqual(code, 0, err)
                result = json.loads(out)
                self.assertEqual(result["method"], method)
                for key, value in expected.items():
                    self.assertEqual(result["results"][key], value, key)

    def test_printed_values(self):
        for method, i, key, printed, rtol in PRINTED:
            with self.subTest(method=method):
                self.assertEqual(CASES[i][0], method)
                _, out, _ = run_cli(argv_for(method, CASES[i][1]))
                self.assertTrue(math.isclose(json.loads(out)["results"][key], printed, rel_tol=rtol))

    def test_text_output_names_source_and_results(self):
        for method, inputs, expected in CASES:
            with self.subTest(method=method):
                code, out, _ = run_cli(argv_for(method, inputs, as_json=False))
                self.assertEqual(code, 0)
                self.assertIn("Source: " + interface.BY_NAME[method].source, out)
                if method not in ("compare", "tables"):
                    for key in expected:
                        self.assertIn(key, out)

    def test_help_gives_units_and_source(self):
        for m in interface.METHODS:
            with self.subTest(method=m.name):
                out = io.StringIO()
                with contextlib.redirect_stdout(out), self.assertRaises(SystemExit) as cm:
                    cli.build_parser().parse_args([m.name, "--help"])
                self.assertEqual(cm.exception.code, 0)
                text = " ".join(out.getvalue().split())
                self.assertIn("Source:", text)
                for prm in m.params:
                    self.assertIn("--" + prm.name.replace("_", "-"), text)

    def test_invalid_inputs_exit_with_error(self):
        for method, inputs in INVALID:
            with self.subTest(method=method, inputs=inputs):
                code, out, err = run_cli(argv_for(method, inputs))
                self.assertEqual(code, 2)
                self.assertEqual(out, "")
                self.assertIn("leakcalc: error:", err)

    def test_python_dash_m(self):
        r = subprocess.run([sys.executable, "-m", "leakcalc", "tipsheet", "--diameter-in", "1/8", "--psig", "100",
                            "--hours", "8760", "--json"], cwd=SRC, capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(json.loads(r.stdout)["results"]["energy_kwh_per_year"],
                         interface.run_tipsheet(1 / 8, 100, 8760)["results"]["energy_kwh_per_year"])


class WithoutMcp(unittest.TestCase):
    def test_package_and_cli_import_without_mcp(self):
        # Block the optional dependency in a fresh interpreter: everything except build_server must work.
        code = ("import sys; sys.modules['mcp'] = None\n"
                "import leakcalc, leakcalc.cli, leakcalc.mcp_server\n"
                "assert leakcalc.cli.main(['tables']) == 0\n"
                "try:\n    leakcalc.mcp_server.build_server()\nexcept ImportError as e:\n"
                "    assert 'leakcalc[mcp]' in str(e)\nelse:\n    raise SystemExit('build_server worked without mcp')\n")
        r = subprocess.run([sys.executable, "-c", code], cwd=SRC, capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)


if __name__ == "__main__":
    unittest.main()
