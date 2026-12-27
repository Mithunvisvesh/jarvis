"""The tests must never touch real data, the network or a billed Google service."""
import os
import socket
import subprocess
import sys

import pytest

from app import memory_store, reminder_store, trace_store

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def test_stores_use_the_temporary_folder():
    for path in (memory_store.FACTS_FILE, memory_store.MISSIONS_FILE,
                 reminder_store.REMINDERS_FILE, trace_store.TRACES_FILE):
        assert not os.path.abspath(path).startswith(ROOT)


def test_network_is_blocked(blocked_calls):
    with pytest.raises(OSError):
        socket.create_connection(("example.com", 443), timeout=1)
    assert blocked_calls == ["example.com"]
    blocked_calls.clear()


@pytest.mark.parametrize("switch", ["GOOGLE_GENAI_USE_VERTEXAI", "GOOGLE_GENAI_USE_ENTERPRISE"])
def test_google_cloud_login_never_turns_vertex_on(tmp_path, switch):
    """Loads the app with a working fake Google login and Vertex set in the environment."""
    code = (
        "import google.auth, os\n"
        "google.auth.default = lambda *a, **k: (object(), 'billed-project')\n"
        "import app.agent\n"
        "assert os.environ['GOOGLE_CLOUD_PROJECT'] != 'billed-project'\n"
        "from google.genai import Client\n"
        "assert Client(api_key='test').vertexai is False\n"
    )
    env = {**os.environ, switch: "True", "PYTHONPATH": ROOT}
    env.pop("GOOGLE_CLOUD_PROJECT", None)
    result = subprocess.run([sys.executable, "-c", code], cwd=tmp_path, env=env,
                            capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
