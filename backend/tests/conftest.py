"""Shared pytest fixtures."""

from __future__ import annotations

import os
from collections.abc import Iterator

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine


def _docker_available() -> bool:
    try:
        import docker

        client = docker.from_env()
        client.ping()
        return True
    except Exception:
        return False


@pytest.fixture(scope="session")
def postgres_url() -> Iterator[str]:
    if not _docker_available():
        pytest.skip("Docker is required for PostgreSQL integration tests")

    os.environ.setdefault("TESTCONTAINERS_RYUK_DISABLED", "true")

    # Prefer a dedicated docker run for Rancher Desktop compatibility
    import subprocess
    import time
    import uuid

    name = f"reiki-test-{uuid.uuid4().hex[:8]}"
    subprocess.run(
        [
            "docker",
            "run",
            "-d",
            "--name",
            name,
            "-e",
            "POSTGRES_PASSWORD=reiki",
            "-e",
            "POSTGRES_USER=reiki",
            "-e",
            "POSTGRES_DB=reiki",
            "-p",
            "127.0.0.1::5432",
            "postgres:16-alpine",
        ],
        check=True,
        capture_output=True,
    )
    try:
        port = (
            subprocess.check_output(
                ["docker", "port", name, "5432"],
                text=True,
            )
            .strip()
            .split(":")[-1]
        )
        url = f"postgresql+psycopg://reiki:reiki@127.0.0.1:{port}/reiki"
        engine = create_engine(url)
        for _ in range(40):
            try:
                with engine.connect() as conn:
                    conn.execute(text("SELECT 1"))
                break
            except Exception:
                time.sleep(0.5)
        else:
            raise RuntimeError("PostgreSQL container failed to become ready")
        engine.dispose()
        yield url
    finally:
        subprocess.run(["docker", "rm", "-f", name], check=False, capture_output=True)


@pytest.fixture(scope="session")
def migrated_engine(postgres_url: str) -> Iterator[Engine]:
    from alembic.config import Config

    from alembic import command

    os.environ["DATABASE_URL"] = postgres_url
    cfg = Config("alembic.ini")
    cfg.set_main_option("sqlalchemy.url", postgres_url)
    command.upgrade(cfg, "head")

    engine = create_engine(postgres_url)
    yield engine
    engine.dispose()
