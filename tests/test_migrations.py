"""Database migrations must enforce catalogue integrity on fresh installs."""

from pathlib import Path

from _pytest.monkeypatch import MonkeyPatch
from sqlalchemy import create_engine

from planogram import main


def test_migrations_create_partial_unique_upc_index(
    tmp_path: Path, monkeypatch: MonkeyPatch
) -> None:
    engine = create_engine(f"sqlite:///{tmp_path / 'migrations.db'}")
    monkeypatch.setattr(main, "engine", engine)

    main.apply_migrations()

    with engine.connect() as connection:
        indexes = connection.exec_driver_sql("PRAGMA index_list('product')").all()
    assert any(row[1] == "idx_product_upc" and row[2] == 1 and row[4] == 1
               for row in indexes)