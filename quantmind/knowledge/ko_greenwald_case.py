"""Reproducible, assumption-explicit Greenwald case study for Coca-Cola.

All monetary inputs are USD billions unless otherwise stated. This is a
research model, not an investment recommendation. Inputs are point-in-time
observations/estimates and carry explicit provenance/status labels.
"""

from dataclasses import dataclass
from decimal import Decimal
from typing import Dict, Iterable

D = Decimal


@dataclass(frozen=True)
class Inputs:
    """KO filing facts and explicit analyst assumptions for the case."""

    # Period-end / filing facts (KO Q3 2026 Form 10-Q, quarter ended 2026-10-02)
    cash_and_short_term: Decimal = D("13.685")
    marketable_securities: Decimal = D("2.910")
    equity_method_investments: Decimal = D("20.710")
    current_maturities_debt: Decimal = D("4.923")
    long_term_debt: Decimal = D("36.623")
    loans_notes_payable: Decimal = D("0.073")
    shares_outstanding_bn: Decimal = D("4.302")
    gross_ppe: Decimal = D(
        "18.504"
    )  # net PP&E 9.485 + accumulated depreciation 9.019
    receivables: Decimal = D("3.571")
    inventory: Decimal = D("4.410")
    prepaid_current: Decimal = D("2.475")
    payables_and_accruals: Decimal = D("15.633")
    advertising_9m: Decimal = D("4.719")
    depreciation_9m: Decimal = D("0.783")
    reported_9m_2026_ebit: Decimal = D("13.496")
    reported_9m_2025_ebit: Decimal = D("11.921")
    reported_fy2025_ebit: Decimal = D("13.762")
    favorable_fx_impact_9m: Decimal = D(
        "0.04"
    )  # management-reported approximate impact

    # Analyst assumptions; not company-reported facts.
    normalized_fy_ebit: Decimal = D("15.0")
    normalized_tax_rate: Decimal = D("0.197")
    capitalization_rate: Decimal = D("0.09")
    maintenance_capex_to_da: Decimal = D("1.0")
    ppe_replacement_uplift: Decimal = D("0.15")
    advertising_life_years: Decimal = D("4")
    market_price: Decimal = D("93.59")
    adverse_tax_scenario: Decimal = D("15.4")


def net_debt_adjustment(i: Inputs) -> Decimal:
    debt = i.current_maturities_debt + i.long_term_debt + i.loans_notes_payable
    non_operating_assets = (
        i.cash_and_short_term
        + i.marketable_securities
        + i.equity_method_investments
    )
    return non_operating_assets - debt


def normalized_nopat(i: Inputs) -> Decimal:
    return i.normalized_fy_ebit * (D("1") - i.normalized_tax_rate)


def maintenance_capex(i: Inputs) -> Decimal:
    annualized_da = i.depreciation_9m * D("4") / D("3")
    return annualized_da * i.maintenance_capex_to_da


def earnings_power_value(i: Inputs) -> Dict[str, Decimal]:
    """Zero-growth EPV, deducting after-tax maintenance capex explicitly."""
    nopat = normalized_nopat(i)
    after_tax_maintenance = maintenance_capex(i) * (
        D("1") - i.normalized_tax_rate
    )
    operating_epv = (nopat - after_tax_maintenance) / i.capitalization_rate
    equity_epv = operating_epv + net_debt_adjustment(i)
    return {
        "normalized_nopat_bn": nopat,
        "annualized_da_bn": i.depreciation_9m * D("4") / D("3"),
        "maintenance_capex_bn": maintenance_capex(i),
        "after_tax_maintenance_capex_bn": after_tax_maintenance,
        "operating_epv_bn": operating_epv,
        "net_non_operating_adjustment_bn": net_debt_adjustment(i),
        "equity_epv_bn": equity_epv,
        "epv_per_share": equity_epv / i.shares_outstanding_bn,
    }


def reproduction_cost(i: Inputs) -> Dict[str, Decimal]:
    """Transparent partial reproduction proxy; excludes unpriced bottler intangibles."""
    advertising_annualized = i.advertising_9m * D("4") / D("3")
    # Straight-line remaining investment proxy: annual spend x useful life / 2.
    brand_investment_proxy = (
        advertising_annualized * i.advertising_life_years / D("2")
    )
    ppe_replacement = i.gross_ppe * (D("1") + i.ppe_replacement_uplift)
    net_working_capital_proxy = (
        i.receivables
        + i.inventory
        + i.prepaid_current
        - i.payables_and_accruals
    )
    operating_reproduction_cost = (
        ppe_replacement + brand_investment_proxy + net_working_capital_proxy
    )
    equity_reproduction_value = (
        operating_reproduction_cost + net_debt_adjustment(i)
    )
    return {
        "annualized_advertising_bn": advertising_annualized,
        "brand_investment_proxy_bn": brand_investment_proxy,
        "ppe_replacement_cost_bn": ppe_replacement,
        "net_working_capital_proxy_bn": net_working_capital_proxy,
        "operating_reproduction_cost_bn": operating_reproduction_cost,
        "net_non_operating_adjustment_bn": net_debt_adjustment(i),
        "equity_reproduction_value_bn": equity_reproduction_value,
        "reproduction_value_per_share": equity_reproduction_value
        / i.shares_outstanding_bn,
    }


def valuation(i: Inputs) -> Dict[str, Decimal]:
    epv = earnings_power_value(i)
    reproduction = reproduction_cost(i)
    return {
        **{f"epv_{k}": v for k, v in epv.items()},
        **{f"reproduction_{k}": v for k, v in reproduction.items()},
        "franchise_residual_per_share": epv["epv_per_share"]
        - reproduction["reproduction_value_per_share"],
        "market_price": i.market_price,
        "price_to_epv": i.market_price / epv["epv_per_share"],
        "adverse_tax_epv_per_share": (
            epv["equity_epv_bn"] - i.adverse_tax_scenario
        )
        / i.shares_outstanding_bn,
    }


def sensitivity(
    i: Inputs,
    rates: Iterable[Decimal] = (D("0.08"), D("0.09"), D("0.10")),
    maintenance_multiples: Iterable[Decimal] = (D("0.8"), D("1.0"), D("1.2")),
):
    rows = []
    for rate in rates:
        for multiple in maintenance_multiples:
            scenario = Inputs(
                **{
                    **i.__dict__,
                    "capitalization_rate": rate,
                    "maintenance_capex_to_da": multiple,
                }
            )
            result = earnings_power_value(scenario)
            rows.append(
                {
                    "capitalization_rate": rate,
                    "maintenance_capex_to_da": multiple,
                    "epv_per_share": result["epv_per_share"],
                }
            )
    return rows


if __name__ == "__main__":
    inputs = Inputs()
    for key, value in valuation(inputs).items():
        print(f"{key}: {value.quantize(D('0.01'))}")
    print("Sensitivity:")
    for row in sensitivity(inputs):
        print(
            "  "
            + ", ".join(f"{k}={v.quantize(D('0.01'))}" for k, v in row.items())
        )
