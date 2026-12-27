"""Shared test safety: a temporary data folder, no .env, no keys and no network."""
import os
import shutil
import socket
import tempfile

import pytest

# This must run before any app module is imported.
_TMP = tempfile.mkdtemp(prefix="jarvis-tests-")
os.environ["JARVIS_DATA_DIR"] = os.path.join(_TMP, "data")
os.environ["JARVIS_LOGS_DIR"] = os.path.join(_TMP, "logs")
os.environ["PYTHON_DOTENV_DISABLED"] = "1"
os.environ["JARVIS_ALLOWED_HOSTS"] = "testserver"  # the name FastAPI's TestClient uses
for _name in list(os.environ):
    if _name.endswith("_API_KEY") or _name.startswith(("GOOGLE_", "CLOUDFLARE_", "GROQ_")):
        del os.environ[_name]
# Any code that looks for a Google Cloud login finds nothing here.
os.environ["CLOUDSDK_CONFIG"] = os.path.join(_TMP, "no-gcloud")
os.environ["NO_GCE_CHECK"] = "True"

_LOCAL_HOSTS = {"127.0.0.1", "::1", "localhost", "", None}
_blocked = []


def _check(host):
    if isinstance(host, bytes):
        host = host.decode()
    if host not in _LOCAL_HOSTS:
        _blocked.append(host)
        raise OSError(f"Network is blocked in tests: {host}")


_connect = socket.socket.connect
_connect_ex = socket.socket.connect_ex
_getaddrinfo = socket.getaddrinfo


def _guard_connect(self, address):
    if isinstance(address, tuple):
        _check(address[0])
    return _connect(self, address)


def _guard_connect_ex(self, address):
    if isinstance(address, tuple):
        _check(address[0])
    return _connect_ex(self, address)


def _guard_getaddrinfo(host, *args, **kwargs):
    _check(host)
    return _getaddrinfo(host, *args, **kwargs)


socket.socket.connect = _guard_connect
socket.socket.connect_ex = _guard_connect_ex
socket.getaddrinfo = _guard_getaddrinfo


@pytest.fixture(autouse=True)
def clean_stores():
    """Every test starts with empty stores and must not try to use the network."""
    for name in ("JARVIS_DATA_DIR", "JARVIS_LOGS_DIR"):
        shutil.rmtree(os.environ[name], ignore_errors=True)
    _blocked.clear()
    environment = dict(os.environ)
    yield
    os.environ.clear()
    os.environ.update(environment)
    assert not _blocked, f"A test tried to reach the network: {_blocked}"


@pytest.fixture
def blocked_calls():
    """The hosts that code under test tried to reach. Clear it when that is expected."""
    return _blocked


def pytest_sessionfinish(session, exitstatus):
    shutil.rmtree(_TMP, ignore_errors=True)
