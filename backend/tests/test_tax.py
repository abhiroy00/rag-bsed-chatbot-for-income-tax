"""SYNTHETIC test configuration: numbers are round fixtures for exercising the engine, NOT real tax rates."""
from decimal import Decimal as D
import pytest
from app.tax.engine import ConfigError, NeedsInput, TaxInput, compare_regimes, compute, slab_tax

CFG = {
    "tax_year": "2099-00", "verified": True, "source_reference": "SYNTHETIC TEST FIXTURE", "cess_rate": 4,
    "categories": ["individual"],
    "advance_tax_schedule": [{"due": "15 Jun", "cumulative_percent": 15}, {"due": "15 Mar", "cumulative_percent": 100}],
    "capital_gains": {"ltcg_x": {"rate": 10, "exempt_limit": 100000}},
    "regimes": {
        "flat": {"standard_deduction_salary": 50000, "allows_deductions": False,
                 "house_property_loss_setoff_cap": 200000,
                 "slabs": [{"upto": 300000, "rate": 0}, {"upto": 700000, "rate": 10}, {"upto": None, "rate": 20}],
                 "rebate": {"income_limit": 700000, "max_rebate": 40000, "marginal_relief": True},
                 "surcharge": [{"above": 5000000, "rate": 10}]},
        "ded": {"standard_deduction_salary": 0, "allows_deductions": True, "deduction_limits": {"X": 100000},
                "house_property_loss_setoff_cap": 200000,
                "slabs": [{"upto": 250000, "rate": 0}, {"upto": None, "rate": 30}]},
    },
}


def inp(**kw):
    return TaxInput(regime=kw.pop("regime", "flat"), **{k: D(str(v)) if not isinstance(v, (list, dict)) else v for k, v in kw.items()})


def test_slab_tax_boundaries():
    slabs = CFG["regimes"]["flat"]["slabs"]
    assert slab_tax(D(300000), slabs)[0] == 0
    assert slab_tax(D(300001), slabs)[0] == D("0.1")
    assert slab_tax(D(700000), slabs)[0] == 40000
    assert slab_tax(D(800000), slabs)[0] == 60000


def test_rebate_zeroes_tax_at_limit():
    r = compute(inp(salary_gross=750000), CFG)  # taxable 700000 after std deduction
    assert r.total_income == 700000 and r.total_tax == 0


def test_marginal_relief_just_above_limit():
    r = compute(inp(other_income=700500), CFG)
    # tax before relief = 40000+100; payable limited to income above limit (500) before cess
    assert r.total_tax == D("520")  # 500 * 1.04


def test_cess_applied():
    r = compute(inp(other_income=1000000), CFG)
    base = D(40000) + D(300000) * D("0.2")
    assert r.total_tax == (base * D("1.04")).quantize(D("1"))


def test_surcharge_with_marginal_relief():
    above = compute(inp(other_income=5000001), CFG)
    at = compute(inp(other_income=5000000), CFG)
    assert above.total_tax - at.total_tax <= D("1") * D("1.04") + 1  # relief caps the jump


def test_deduction_limit_enforced_and_unknown_rejected():
    r = compute(inp(regime="ded", other_income=1000000, deductions={"X": 150000}), CFG)
    assert any(s.label == "Deduction X" and s.amount == 100000 for s in r.steps)
    with pytest.raises(NeedsInput):
        compute(inp(regime="ded", other_income=1000000, deductions={"Y": 1}), CFG)


def test_deductions_ignored_when_regime_disallows():
    r = compute(inp(other_income=1000000, deductions={"X": 100000}), CFG)
    assert any("ignored" in a for a in r.assumptions)


def test_capital_gain_special_rate_with_exemption():
    r = compute(inp(capital_gains=[{"type": "ltcg_x", "amount": 300000}]), CFG)
    assert r.total_tax == (D(20000) * D("1.04")).quantize(D("1"))


def test_unknown_capital_gain_type_asks():
    with pytest.raises(NeedsInput):
        compute(inp(capital_gains=[{"type": "nope", "amount": 1}]), CFG)


def test_house_property_loss_capped():
    r = compute(inp(salary_gross=0, other_income=500000, house_property_income=-900000), CFG)
    assert r.total_income == 300000


def test_tds_and_refund():
    r = compute(inp(other_income=1000000, tds_tcs_paid=200000), CFG)
    assert r.tax_payable < 0


def test_unverified_config_refused():
    with pytest.raises(ConfigError):
        compute(inp(other_income=1), {**CFG, "verified": False})


def test_missing_source_refused():
    with pytest.raises(ConfigError):
        compute(inp(other_income=1), {**CFG, "source_reference": ""})


def test_regime_comparison_and_schedule():
    cmp = compare_regimes(inp(other_income=1000000), CFG)
    assert set(cmp["results"]) == {"flat", "ded"} and cmp["lower_tax_regime"] in CFG["regimes"]
    assert compute(inp(other_income=1000000), CFG).advance_tax_schedule[-1]["cumulative_percent"] == 100


def test_zero_income():
    assert compute(inp(), CFG).total_tax == 0
