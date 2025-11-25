import io
import os
import textwrap
from pathlib import Path
import sys
from typing import Final

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker


def ensure_backend_root_importable() -> None:
    """
    Make sure the backend root directory is present in `sys.path`.

    This keeps `import app` working whether pytest is run from the backend
    directory or from the repository root.
    """
    backend_root: Final[Path] = Path(__file__).resolve().parents[1]
    backend_root_str: Final[str] = str(backend_root)

    if backend_root_str not in sys.path:
        sys.path.insert(0, backend_root_str)


TEST_DATABASE_URL_ENV = "TEST_DATABASE_URL"


@pytest.fixture(scope="session")
def db_engine():
    """
    Create a dedicated SQLAlchemy engine for tests.

    For a realistic setup, these tests expect a PostgreSQL database URL to be
    provided via TEST_DATABASE_URL. Example:

    TEST_DATABASE_URL=postgresql+psycopg2://user:pass@localhost:5432/contacts_test
    """
    test_db_url = os.getenv(TEST_DATABASE_URL_ENV)
    if not test_db_url:
        pytest.skip(
            f"{TEST_DATABASE_URL_ENV} is not set; skipping API tests that require PostgreSQL."
        )

    engine = create_engine(
        test_db_url,
        future=True,
        pool_pre_ping=True,
    )
    return engine


@pytest.fixture
def client(db_engine, monkeypatch):
    """
    Provide a TestClient wired to a dedicated test database.

    Each test function runs against a clean schema; the underlying database
    can be a throwaway Postgres database or a test schema.
    """
    ensure_backend_root_importable()
    import app as app_module

    # Rebind the application's engine/session to the test engine.
    app_module.engine = db_engine
    app_module.SessionLocal = sessionmaker(
        autocommit=False, autoflush=False, bind=db_engine
    )

    # Re-create schema for a clean state.
    app_module.Base.metadata.drop_all(bind=db_engine)
    app_module.Base.metadata.create_all(bind=db_engine)

    with TestClient(app_module.app) as c:
        yield c


def _make_csv(content: str) -> bytes:
    cleaned = textwrap.dedent(content).lstrip("\n")
    return cleaned.encode("utf-8")


def test_healthcheck(client: TestClient):
    resp = client.get("/health")
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "ok"


def test_upload_creates_and_updates_contacts(client: TestClient):
    csv_content = _make_csv(
        """
        email,name
        alice@example.com,Alice
        bob@example.com,Bob
        """
    )

    files = {"file": ("contacts.csv", io.BytesIO(csv_content), "text/csv")}
    resp = client.post("/upload", files=files)
    assert resp.status_code == 200
    data = resp.json()
    assert data["created"] == 2
    assert data["updated"] == 0
    assert data["errors"] == []

    csv_content_update = _make_csv(
        """
        email,name
        alice@example.com,Alice Updated
        bob@example.com,Bob
        """
    )
    files = {"file": ("contacts.csv", io.BytesIO(csv_content_update), "text/csv")}
    resp2 = client.post("/upload", files=files)
    assert resp2.status_code == 200
    data2 = resp2.json()
    assert data2["created"] == 0
    # Only Alice should be counted as updated.
    assert data2["updated"] == 1
    assert data2["errors"] == []

    # Verify list endpoint and search.
    resp_list = client.get("/contacts", params={"page": 1, "page_size": 10})
    assert resp_list.status_code == 200
    list_data = resp_list.json()
    assert list_data["total"] == 2
    assert len(list_data["items"]) == 2

    emails = {item["email"] for item in list_data["items"]}
    assert emails == {"alice@example.com", "bob@example.com"}

    # Check that Alice's name was updated.
    alice = next(i for i in list_data["items"] if i["email"] == "alice@example.com")
    assert alice["name"] == "Alice Updated"

    # Search by partial name.
    resp_search = client.get(
        "/contacts", params={"q": "Alice", "page": 1, "page_size": 10}
    )
    assert resp_search.status_code == 200
    search_data = resp_search.json()
    assert search_data["total"] == 1
    assert search_data["items"][0]["email"] == "alice@example.com"


def test_upload_rejects_invalid_csv(client: TestClient):
    # Missing required columns should raise a 400 error.
    bad_csv = _make_csv(
        """
        wrong_col,also_wrong
        value1,value2
        """
    )
    files = {"file": ("bad.csv", io.BytesIO(bad_csv), "text/csv")}
    resp = client.post("/upload", files=files)
    assert resp.status_code == 400
    data = resp.json()
    assert "CSV must contain 'email' and 'name' columns." in data["detail"]


def test_upload_validates_email_and_name(client: TestClient):
    # One valid row and one invalid row; invalid row should appear in errors.
    csv_content = _make_csv(
        """
        email,name
        valid@example.com,Valid Name
        not-an-email,Invalid Email
        """
    )
    files = {"file": ("contacts.csv", io.BytesIO(csv_content), "text/csv")}
    resp = client.post("/upload", files=files)
    assert resp.status_code == 200
    data = resp.json()

    # One row created, one row rejected by validation.
    assert data["created"] == 1
    assert data["updated"] == 0
    assert len(data["errors"]) == 1
    assert "Line 3" in data["errors"][0]

    # Ensure only the valid contact is stored.
    resp_list = client.get("/contacts", params={"page": 1, "page_size": 10})
    assert resp_list.status_code == 200
    list_data = resp_list.json()
    assert list_data["total"] == 1
    assert list_data["items"][0]["email"] == "valid@example.com"
