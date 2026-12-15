from decimal import Decimal
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from ..db import get_db
from ..models import User
from ..security import current_user, rate_limit
from ..tax.engine import ConfigError, NeedsInput, TaxInput, compare_regimes, compute
from ..tax.loader import load_config

router = APIRouter(prefix="/api/tax", tags=["tax"], dependencies=[Depends(rate_limit)])


class CalcIn(BaseModel):
    tax_year: str = Field(pattern=r"^20\d{2}-\d{2}$")
    regime: str | None = None            # None => compare all regimes in the configuration
    taxpayer_category: str = "individual"
    age_group: str = "below_60"
    salary_gross: Decimal = Field(default=Decimal(0), ge=0)
    exemptions_salary: Decimal = Field(default=Decimal(0), ge=0)
    house_property_income: Decimal = Decimal(0)
    business_income: Decimal = Decimal(0)
    other_income: Decimal = Field(default=Decimal(0), ge=0)
    capital_gains: list[dict] = []
    deductions: dict[str, Decimal] = {}
    tds_tcs_paid: Decimal = Field(default=Decimal(0), ge=0)
    advance_tax_paid: Decimal = Field(default=Decimal(0), ge=0)


def _ser(r):
    return {"regime": r.regime, "tax_year": r.tax_year, "total_income": str(r.total_income),
            "total_tax": str(r.total_tax), "net_payable": str(r.tax_payable), "assumptions": r.assumptions,
            "source_reference": r.source_reference, "advance_tax_schedule": r.advance_tax_schedule,
            "breakdown": [{"label": s.label, "amount": str(s.amount), "note": s.note} for s in r.steps]}


@router.post("/calculate")
def calculate(body: CalcIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    try:
        cfg = load_config(db, body.tax_year)
        data = body.model_dump(exclude={"tax_year"})
        data["regime"] = body.regime or ""
        inp = TaxInput(**data)
        if body.regime:
            return _ser(compute(inp, cfg))
        cmp = compare_regimes(inp, cfg)
        return {"lower_tax_regime": cmp["lower_tax_regime"], "results": {k: _ser(v) for k, v in cmp["results"].items()}}
    except ConfigError as e:
        raise HTTPException(409, str(e))   # e.g. unverified/missing configuration
    except NeedsInput as e:
        raise HTTPException(422, str(e))
