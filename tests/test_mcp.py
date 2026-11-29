"""MCP server: every tool gives the same numbers as calling the method module directly.

Uses the official SDK's in-process client (``mcp.Client(server)``) and one end-to-end run over
stdio. Skipped when the optional dependency is not installed (pip install "leakcalc[mcp]").
"""

import asyncio
import json
import math
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "..", "src")
sys.path.insert(0, HERE)
sys.path.insert(0, SRC)

from cases import CASES, INVALID, PRINTED  # noqa: E402

from leakcalc import interface  # noqa: E402

try:
    from mcp import Client, StdioServerParameters

    from leakcalc.mcp_server import build_server
    HAVE_MCP = True
except ImportError:
    HAVE_MCP = False


def _json_args(inputs):
    return dict(inputs)   # numbers and strings ("1/8", table keys) are sent as JSON values


@unittest.skipUnless(HAVE_MCP, 'optional dependency not installed: pip install "leakcalc[mcp]"')
class McpTools(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = build_server()

    def call_all(self, calls):
        async def go():
            async with Client(self.server, raise_exceptions=True) as c:
                tools = await c.list_tools()
                results = [await c.call_tool(name, args) for name, args in calls]
                return tools, results
        return asyncio.run(go())

    def test_tools_listed_with_units_source_and_read_only_hints(self):
        tools, _ = self.call_all([])
        by_name = {t.name: t for t in tools.tools}
        self.assertEqual(set(by_name), {m.tool for m in interface.METHODS})
        for m in interface.METHODS:
            with self.subTest(tool=m.tool):
                t = by_name[m.tool]
                self.assertIn("Source: " + m.source, t.description)
                self.assertIn("Scope: ", t.description)
                self.assertTrue(t.annotations.read_only_hint)
                self.assertFalse(t.annotations.destructive_hint)
                self.assertFalse(t.annotations.open_world_hint)
                props = t.input_schema.get("properties", {})
                self.assertEqual(list(props), [p.name for p in m.params])
                for p in m.params:
                    self.assertEqual(props[p.name]["description"], p.help)
                self.assertEqual(sorted(t.input_schema.get("required", [])), sorted(p.name for p in m.params if p.required))

    def test_results_match_direct_calls(self):
        calls = [(interface.BY_NAME[method].tool, _json_args(inputs)) for method, inputs, _ in CASES]
        _, results = self.call_all(calls)
        for i, ((method, _, expected), r) in enumerate(zip(CASES, results)):
            with self.subTest(case=i, method=method):
                self.assertFalse(r.is_error, r.content)
                sc = r.structured_content
                self.assertEqual(sc["method"], method)
                for key, value in expected.items():
                    self.assertEqual(sc["results"][key], value, key)
                # the text content is the same result as JSON
                self.assertEqual(json.loads(r.content[0].text), sc)

    def test_printed_values(self):
        calls = [(interface.BY_NAME[method].tool, _json_args(CASES[i][1])) for method, i, *_ in PRINTED]
        _, results = self.call_all(calls)
        for (method, i, key, printed, rtol), r in zip(PRINTED, results):
            with self.subTest(method=method):
                self.assertTrue(math.isclose(r.structured_content["results"][key], printed, rel_tol=rtol))

    def test_invalid_inputs_are_tool_errors(self):
        calls = [(interface.BY_NAME[method].tool, _json_args(inputs)) for method, inputs in INVALID]
        _, results = self.call_all(calls)
        for (method, inputs), r in zip(INVALID, results):
            with self.subTest(method=method, inputs=inputs):
                self.assertTrue(r.is_error)
                self.assertIsNone(r.structured_content)

    def test_stdio_end_to_end(self):
        env = dict(os.environ, PYTHONPATH=os.path.abspath(SRC))
        params = StdioServerParameters(command=sys.executable, args=["-m", "leakcalc.mcp_server"], env=env,
                                       cwd=os.path.abspath(SRC))

        async def go():
            async with Client(params) as c:
                return await c.call_tool("tipsheet_leak_savings", {"diameter_in": "1/8", "psig": 100, "hours": 8760})
        r = asyncio.run(go())
        self.assertFalse(r.is_error, r.content)
        self.assertEqual(r.structured_content["results"]["energy_kwh_per_year"],
                         interface.run_tipsheet(1 / 8, 100, 8760)["results"]["energy_kwh_per_year"])


if __name__ == "__main__":
    unittest.main()
