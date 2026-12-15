import json
from pathlib import Path
from sqlalchemy.orm import Session
from ..config import get_settings
from ..models import TaxConfiguration
from .engine import ConfigError


def load_config(db: Session | None, tax_year: str) -> dict:
    if db is not None:
        row = (db.query(TaxConfiguration).filter_by(tax_year=tax_year, verified=True)
               .order_by(TaxConfiguration.version.desc()).first())
        if row:
            return {**row.config, "tax_year": tax_year, "verified": True, "source_reference": row.source_reference}
    p = Path(get_settings().tax_config_dir) / f"{tax_year}.json"
    if p.exists():
        return json.loads(p.read_text(encoding="utf-8"))
    raise ConfigError(f"No tax configuration available for tax year {tax_year}")
