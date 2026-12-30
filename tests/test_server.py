import json
import subprocess
import sys
import unittest

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

import engine as e


class Server(unittest.IsolatedAsyncioTestCase):
    async def test_stdio(self):
        server = StdioServerParameters(command=sys.executable, args=[str(e.BASE / "reels.py"), "serve"])
        async with stdio_client(server) as streams, ClientSession(*streams) as client:
            info = await client.initialize()
            self.assertEqual(info.serverInfo.name, "CueToCut")
            names = {t.name for t in (await client.list_tools()).tools}
            self.assertEqual(names, {"create_project", "add_asset", "set_timeline",
                                    "validate_project", "start_render", "get_render_status",
                                    "cancel_render"})
            bad = await client.call_tool("validate_project", {"project": "../escape"})
            self.assertTrue(bad.isError)

    def test_cli_identity(self):
        result = subprocess.run([sys.executable, "reels.py", "--help"],
                                capture_output=True, text=True)
        self.assertEqual(result.returncode, 0)
        self.assertIn("CueToCut", result.stdout)
        self.assertEqual(result.stderr, "")

    def test_cli(self):
        result = subprocess.run([sys.executable, "reels.py", "validate_project"],
                                input='{"project":"../escape"}', capture_output=True, text=True)
        self.assertEqual(result.returncode, 1)
        self.assertIn("Invalid ID", json.loads(result.stderr)["error"])
