"""MCP (Model Context Protocol) server for leakcalc: each published method as a read-only tool.

Install the optional dependency and start the server over stdio::

    pip install "leakcalc[mcp]"
    leakcalc-mcp

Built with the official MCP Python SDK (package ``mcp``, version 2; its high-level server
class ``MCPServer`` was called ``FastMCP`` in version 1). The tools are generated from
:data:`leakcalc.interface.METHODS`, the same catalogue as the command line, so each tool has
the inputs, units, source and scope of one method. The tools only calculate: they do not
read or write files and do not use the network.

Importing this module does not need ``mcp``; :func:`build_server` and :func:`main` do.
"""

import inspect
import sys
from typing import Annotated, Any, Literal, Optional

from . import __version__
from .interface import METHODS

INSTRUCTIONS = (
    "leakcalc implements published methods for estimating the energy saved by repairing compressed-air "
    "leaks (IAC Essentials v3.0, Self-Assessment Workbook v2.0, DOE Tip Sheet #3, UMP Chapter 22, "
    "Schmidt & Kissock 2004/2005). Each tool runs one method with that source's own constants and "
    "returns inputs, results (units in the key names), the source with page numbers, the method's scope "
    "and notes. The methods can differ by a factor of about three for the same leak; leakcalc does not "
    "pick a best method and does not claim any method is accurate for a particular plant. Report the "
    "method and source with any number you quote. Use list_tables to see the allowed table keys."
)

_BASE_TYPE = {"float": float, "int": int, "str": str, "length": float | str, "number_or_key": float | str}


def _annotation(prm, Field):
    t = Literal[prm.choices] if prm.choices else _BASE_TYPE[prm.kind]
    if not prm.required and prm.default is None:
        t = Optional[t]
    return Annotated[t, Field(description=prm.help)]


def _make_tool(method, Field, ToolError):
    func = method.func

    def tool(**kwargs):
        try:
            return func(**kwargs)
        except (ValueError, KeyError) as e:
            # invalid input (outside a table, unchoked flow, ...): report the method's own message
            raise ToolError(e.args[0] if e.args else str(e)) from e

    params = [inspect.Parameter(p.name, inspect.Parameter.KEYWORD_ONLY,
                                default=inspect.Parameter.empty if p.required else p.default,
                                annotation=_annotation(p, Field)) for p in method.params]
    tool.__signature__ = inspect.Signature(params, return_annotation=dict[str, Any])
    tool.__annotations__ = {p.name: p.annotation for p in params} | {"return": dict[str, Any]}
    tool.__name__ = tool.__qualname__ = method.tool
    tool.__doc__ = method.description()
    return tool


def build_server():
    """Return an ``mcp.server.MCPServer`` with one tool per method. Needs ``pip install "leakcalc[mcp]"``."""
    try:
        from mcp.server import MCPServer
        from mcp.server.mcpserver.exceptions import ToolError
        from mcp.types import ToolAnnotations
        from pydantic import Field
    except ImportError as e:   # pragma: no cover - exercised only without the extra
        raise ImportError('the MCP server needs the optional dependency: pip install "leakcalc[mcp]"') from e
    server = MCPServer("leakcalc", instructions=INSTRUCTIONS, version=__version__)
    hints = ToolAnnotations(read_only_hint=True, destructive_hint=False, idempotent_hint=True, open_world_hint=False)
    for m in METHODS:
        server.add_tool(_make_tool(m, Field, ToolError), name=m.tool, title=m.title, description=m.description(),
                        annotations=hints)
    return server


def main():
    """Entry point ``leakcalc-mcp``: serve the tools over stdio."""
    try:
        server = build_server()
    except ImportError as e:
        print(f"leakcalc-mcp: {e}", file=sys.stderr)
        return 1
    server.run()   # stdio transport by default
    return 0


if __name__ == "__main__":
    sys.exit(main())
