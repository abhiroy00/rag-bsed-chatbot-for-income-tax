"""Deterministic tax calculation. No LLM involved. All rates/limits come from a tax-year configuration
that must be marked verified (with an official source reference) before it can be used for real calculations.
All arithmetic uses Decimal; amounts are rounded to whole rupees at the end of each tax step per config."""
from dataclasses import dataclass, field
from decimal import Decimal, ROUND_HALF_UP
from typing import Any

D = Decimal


def d(x: Any) -> Decimal:
    return D(str(x or 0))


def rupees(x: Decimal) -> Decimal:
    return x.quantize(D("1"), rounding=ROUND_HALF_UP)


class ConfigError(Exception):
    pass


class NeedsInput(Exception):
    """Raised when the calculation is ambiguous / requires missing user information."""


@dataclass
class TaxInput:
    regime: str                              # key in config["regimes"]
    salary_gross: Decimal = D(0)
    exemptions_salary: Decimal = D(0)        # e.g. verified HRA exemption computed elsewhere
    house_property_income: Decimal = D(0)    # net, may be negative (loss) -> set-off cap per config
    business_income: Decimal = D(0)
    other_income: Decimal = D(0)
    capital_gains: list[dict] = field(default_factory=list)  # [{"type": "<config key>", "amount": 123}]
    deductions: dict[str, Decimal] = field(default_factory=dict)  # {"80C": 150000}
    tds_tcs_paid: Decimal = D(0)
    advance_tax_paid: Decimal = D(0)
    taxpayer_category: str = "individual"
    age_group: str = "below_60"              # below_60 | senior | super_senior


@dataclass
class Step:
    label: str
    amount: Decimal
    note: str = ""


@dataclass
class TaxResult:
    regime: str
    tax_year: str
    steps: list[Step]
    total_income: Decimal
    tax_payable: Decimal                     # after TDS/advance tax; negative => refund
    total_tax: Decimal
    assumptions: list[str]
    source_reference: str
    advance_tax_schedule: list[dict]


def validate_config(cfg: dict, *, allow_unverified: bool = False) -> None:
    if not cfg.get("verified") and not allow_unverified:
        raise ConfigError(f"Tax configuration for {cfg.get('tax_year')} is not marked verified. "
                          "An administrator must verify it against official sources first.")
    if not cfg.get("source_reference"):
        raise ConfigError("Tax configuration has no official source reference")
    for k in ("tax_year", "regimes", "cess_rate"):
        if k not in cfg:
            raise ConfigError(f"Missing '{k}' in tax configuration")


def slab_tax(income: Decimal, slabs: list[dict]) -> tuple[Decimal, list[Step]]:
    """slabs: [{"upto": 300000|null, "rate": 0}, ...] ascending; last has upto null. rate is a percent."""
    tax, lower, steps = D(0), D(0), []
    for s in slabs:
        upper = None if s.get("upto") is None else d(s["upto"])
        if income <= lower:
            break
        top = income if upper is None else min(income, upper)
        portion = top - lower
        part = portion * d(s["rate"]) / 100
        tax += part
        steps.append(Step(f"Slab {lower}–{upper if upper is not None else 'above'} @ {s['rate']}%", rupees(part),
                          f"on ₹{rupees(portion)}"))
        if upper is None or income <= upper:
            break
        lower = upper
    return tax, steps


def _surcharge(income: Decimal, tax: Decimal, cfg_reg: dict, cfg: dict) -> tuple[Decimal, str]:
    tiers = cfg_reg.get("surcharge", [])  # [{"above": 5000000, "rate": 10}] ascending
    applicable = None
    for t in tiers:
        if income > d(t["above"]):
            applicable = t
    if not applicable:
        return D(0), "no surcharge"
    sc = tax * d(applicable["rate"]) / 100
    # marginal relief: tax+surcharge must not exceed tax at threshold + income above threshold
    thr = d(applicable["above"])
    prev_rate = D(0)
    for t in tiers:
        if d(t["above"]) < thr:
            prev_rate = d(t["rate"])
    tax_at_thr, _ = slab_tax(thr, cfg_reg["slabs"])
    tax_at_thr += tax_at_thr * prev_rate / 100
    cap = tax_at_thr + (income - thr)
    if tax + sc > cap:
        sc = max(D(0), cap - tax)
        return sc, f"surcharge {applicable['rate']}% restricted by marginal relief"
    return sc, f"surcharge {applicable['rate']}%"


def compute(inp: TaxInput, cfg: dict, *, allow_unverified: bool = False) -> TaxResult:
    validate_config(cfg, allow_unverified=allow_unverified)
    if inp.regime not in cfg["regimes"]:
        raise NeedsInput(f"Unknown regime '{inp.regime}'. Available: {', '.join(cfg['regimes'])}")
    if inp.taxpayer_category not in cfg.get("categories", ["individual"]):
        raise NeedsInput(f"Configuration does not cover taxpayer category '{inp.taxpayer_category}'")
    reg = cfg["regimes"][inp.regime]
    steps: list[Step] = []
    assumptions = list(cfg.get("assumptions", []))

    # --- salary
    std = d(reg.get("standard_deduction_salary", 0)) if inp.salary_gross > 0 else D(0)
    salary_net = max(D(0), inp.salary_gross - inp.exemptions_salary - std)
    steps.append(Step("Income from salary", rupees(salary_net),
                      f"gross {rupees(inp.salary_gross)} − exemptions {rupees(inp.exemptions_salary)} − standard deduction {rupees(std)}"))

    # --- house property (loss set-off cap)
    hp = inp.house_property_income
    cap = d(reg.get("house_property_loss_setoff_cap", 0))
    if hp < 0:
        hp = max(hp, -cap)
        steps.append(Step("House property loss set-off", rupees(hp), f"capped at ₹{rupees(cap)} per config"))
    else:
        steps.append(Step("Income from house property", rupees(hp)))

    steps.append(Step("Income from business/profession", rupees(inp.business_income)))
    steps.append(Step("Income from other sources", rupees(inp.other_income)))
    gross_total = salary_net + hp + inp.business_income + inp.other_income

    # --- special-rate capital gains
    special_tax, special_total = D(0), D(0)
    cg_cfg = cfg.get("capital_gains", {})
    for item in inp.capital_gains:
        key = item["type"]
        if key not in cg_cfg:
            raise NeedsInput(f"Capital gain type '{key}' is not defined in the configuration")
        c = cg_cfg[key]
        amt = d(item["amount"])
        taxable = max(D(0), amt - d(c.get("exempt_limit", 0)))
        t = taxable * d(c["rate"]) / 100
        special_tax += t
        special_total += taxable
        steps.append(Step(f"Capital gains: {key}", rupees(t), f"₹{rupees(taxable)} @ {c['rate']}%"))

    # --- Chapter VI-A style deductions
    ded_total = D(0)
    if reg.get("allows_deductions", False):
        limits = reg.get("deduction_limits", {})
        for sec, amt in inp.deductions.items():
            if sec not in limits:
                raise NeedsInput(f"Deduction '{sec}' has no verified limit in the configuration")
            allowed = min(d(amt), d(limits[sec]))
            ded_total += allowed
            steps.append(Step(f"Deduction {sec}", rupees(allowed), f"claimed {rupees(d(amt))}, limit {rupees(d(limits[sec]))}"))
        ded_total = min(ded_total, max(D(0), gross_total))
    elif inp.deductions:
        assumptions.append(f"Deductions ignored: regime '{inp.regime}' does not allow them per configuration")

    total_income = max(D(0), gross_total - ded_total)
    steps.append(Step("Total income (normal-rate)", rupees(total_income)))

    # --- slab tax; senior-citizen slab overrides if configured
    slabs = reg.get("slabs_by_age", {}).get(inp.age_group, reg["slabs"])
    tax, slab_steps = slab_tax(total_income, slabs)
    steps += slab_steps
    tax_normal = tax

    # --- rebate (with marginal relief)
    rb = reg.get("rebate")
    rebate = D(0)
    if rb:
        lim = d(rb["income_limit"])
        if total_income + special_total <= lim:
            rebate = min(tax_normal, d(rb["max_rebate"]))
        elif rb.get("marginal_relief", True):
            excess = total_income - lim
            if tax_normal > excess:
                rebate = tax_normal - excess
        if rebate:
            steps.append(Step("Rebate", -rupees(rebate)))
    tax_after_rebate = tax_normal - rebate + special_tax

    # --- surcharge, cess
    income_for_sc = total_income + special_total
    sc, sc_note = _surcharge(income_for_sc, tax_after_rebate, reg, cfg)
    steps.append(Step("Surcharge", rupees(sc), sc_note))
    cess = (tax_after_rebate + sc) * d(cfg["cess_rate"]) / 100
    steps.append(Step("Health & education cess", rupees(cess), f"{cfg['cess_rate']}%"))
    total_tax = rupees(tax_after_rebate + sc + cess)
    steps.append(Step("Total tax liability", total_tax))

    paid = inp.tds_tcs_paid + inp.advance_tax_paid
    payable = total_tax - rupees(paid)
    steps.append(Step("Less: TDS/TCS and advance tax paid", -rupees(paid)))
    steps.append(Step("Net tax payable (negative = refund)", payable))

    sched = []
    for row in cfg.get("advance_tax_schedule", []):
        sched.append({"due": row["due"], "cumulative_percent": row["cumulative_percent"],
                      "cumulative_amount": str(rupees(total_tax * d(row["cumulative_percent"]) / 100))})
    return TaxResult(inp.regime, cfg["tax_year"], steps, rupees(total_income), payable, total_tax, assumptions,
                     cfg["source_reference"], sched)


def compare_regimes(inp: TaxInput, cfg: dict, **kw) -> dict:
    results = {}
    for name in cfg["regimes"]:
        i = TaxInput(**{**inp.__dict__, "regime": name})
        results[name] = compute(i, cfg, **kw)
    best = min(results, key=lambda k: results[k].total_tax)
    return {"results": results, "lower_tax_regime": best}
