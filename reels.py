"""Local reels via CLI and MCP. Both adapters share the same operations."""
import argparse
import json
import sys

from engine import Timeline, create_project, add_asset, set_timeline, validate_project
from render import start_render, get_render_status, cancel_render

TOOLS = {f.__name__: f for f in (create_project, add_asset, set_timeline, validate_project,
                                 start_render, get_render_status, cancel_render)}


def serve():
    from mcp.server.fastmcp import FastMCP
    app = FastMCP("Local Reels", instructions=(
        "Use only files the user names in the local inbox. Register each file, set a "
        "complete 15–60s timeline, preview, poll status and return the local path. "
        "Preserve project/job IDs. Use final after preview approval."))
    for method in TOOLS.values():
        app.add_tool(method)
    app.run(transport="stdio")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["serve", *TOOLS])
    parser.add_argument("params", nargs="?", help="JSON object; default: stdin (UTF-8)")
    args = parser.parse_args()
    if args.action == "serve":
        serve()
        return
    try:
        data = json.loads(args.params if args.params is not None else sys.stdin.buffer.read())
        if args.action == "set_timeline":
            data["timeline"] = Timeline.model_validate(data["timeline"])
        print(json.dumps(TOOLS[args.action](**data)), flush=True)
    except (KeyError, TypeError, ValueError, OSError, TimeoutError) as exc:
        print(json.dumps({"error": str(exc)}), file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
