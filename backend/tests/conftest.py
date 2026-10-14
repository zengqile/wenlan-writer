from __future__ import annotations

import os
import tempfile
from pathlib import Path

_TEST_DATA = Path(tempfile.mkdtemp(prefix="wenlan-tests-"))
os.environ["WENLAN_DATA_DIR"] = str(_TEST_DATA)
os.environ["OFFLINE_MODE"] = "1"
os.environ.pop("LLM_API_KEY", None)

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402


@pytest.fixture(scope="session")
def client():
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture(scope="session")
def tenant_headers():
    return {"X-Tenant-Id": "beichen"}
