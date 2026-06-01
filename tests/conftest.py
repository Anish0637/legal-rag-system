"""Configuration for pytest."""
import os
import shutil
import sys
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent.parent))

# Use isolated document storage for tests so seeded local data does not affect assertions.
_test_storage_dir = Path(__file__).parent.parent / ".test_documents"
if _test_storage_dir.exists():
    shutil.rmtree(_test_storage_dir)
_test_storage_dir.mkdir(parents=True, exist_ok=True)
os.environ["DOCUMENT_STORAGE_PATH"] = str(_test_storage_dir)

import pytest


@pytest.fixture
def app():
    """Create test FastAPI app."""
    from app.main import app as fastapi_app

    return fastapi_app


@pytest.fixture
def client(app):
    """Create test client."""
    from fastapi.testclient import TestClient

    return TestClient(app)
