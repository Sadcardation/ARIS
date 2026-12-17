"""Expose the real MiniMax handler and its globals under the tests' patch target.

The server defers stdio setup to main(), so importing it is safe under pytest.
"""

import importlib.util
import sys
from pathlib import Path


path = Path(__file__).resolve().parents[1] / "mcp-servers" / "minimax-chat" / "server.py"
spec = importlib.util.spec_from_file_location(__name__, path)
server = importlib.util.module_from_spec(spec)
spec.loader.exec_module(server)
sys.modules[__name__] = server
