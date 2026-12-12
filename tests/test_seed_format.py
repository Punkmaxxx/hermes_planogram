"""Seed integration tests for catalogue metadata persistence."""

from pathlib import Path

from _pytest.monkeypatch import MonkeyPatch
from sqlmodel import Session, create_engine, select

from planogram import seed
from planogram.config import Settings
from planogram.models import Product


def test_seed_persists_catalogue_format(tmp_path: Path, monkeypatch: MonkeyPatch) -> None:
    formats = tmp_path / "formats.csv"
    formats.write_text(
        "code,width_mm,height_mm,depth_mm,weight_g,stack_max\n"
        "can15,75,110,75,400,2\n",
        encoding="utf-8",
    )
    catalogue = tmp_path / "catalogue.csv"
    catalogue.write_text(
        "code,upc,brand,description,category,format,velocity,margin\n"
        "T001,,Test Brand,Test can,Canned,can15,1,0.2\n",
        encoding="utf-8",
    )
    configured = Settings(
        db=f"sqlite:///{tmp_path / 'seed.db'}",
        seed=str(catalogue),
        formats=str(formats),
    )
    monkeypatch.setattr(seed, "settings", lambda: configured)

    added, skipped, problems, _notes = seed.run()

    assert (added, skipped, problems) == (1, 0, [])
    with Session(create_engine(configured.db)) as db:
        product = db.exec(select(Product).where(Product.code == "T001")).one()
    assert product.format == "can15"