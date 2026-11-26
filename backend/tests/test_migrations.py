import os
import subprocess
import sys

from sqlalchemy import create_engine, inspect


def test_alembic_initializes_fresh_database(tmp_path):
    database_path = tmp_path / "migration_test.db"
    env = os.environ.copy()
    env["DATABASE_URL"] = f"sqlite:///{database_path.as_posix()}"

    subprocess.run(
        [sys.executable, "-m", "alembic", "-c", "alembic.ini", "upgrade", "head"],
        check=True,
        env=env,
        capture_output=True,
        text=True,
    )

    engine = create_engine(env["DATABASE_URL"])
    tables = set(inspect(engine).get_table_names())
    engine.dispose()

    assert {
        "users",
        "audit_logs",
        "biomass_harvests",
        "inventory_items",
        "inventory_movements",
        "production_batches",
        "batch_status_events",
        "lab_results",
        "alembic_version",
    }.issubset(tables)
