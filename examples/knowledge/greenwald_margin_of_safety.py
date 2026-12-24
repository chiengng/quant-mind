"""Compare a historical illustrative valuation with a later market quote."""

from datetime import datetime, timezone
from decimal import Decimal

from quantmind.knowledge._base import SourceRef
from quantmind.knowledge.greenwald import GreenwaldAnalystAssumption
from quantmind.knowledge.greenwald_franchise_value import (
    GreenwaldFranchiseValueAnalysis,
)
from quantmind.knowledge.greenwald_margin_of_safety import (
    GreenwaldMarketPriceObservation,
    build_greenwald_margin_of_safety_analysis,
)


def main() -> None:
    """Keep the valuation cutoff separate from a subsequent price date."""
    valuation_cutoff = datetime(2026, 9, 30, tzinfo=timezone.utc)
    price_date = datetime(2026, 12, 24, tzinfo=timezone.utc)
    valuation = GreenwaldFranchiseValueAnalysis(
        company="Illustrative Co",
        as_of=valuation_cutoff,
        period="FY2025",
        unit="USD millions",
        diluted_shares_unit="million shares",
        diluted_shares=Decimal("10"),
        preferred_claims=Decimal("0"),
        reproduction_net_asset_value=Decimal("100"),
        reproduction_value_per_share=Decimal("10"),
        earnings_power_equity_value=Decimal("200"),
        earnings_power_value_per_share=Decimal("20"),
        franchise_value=Decimal("100"),
        franchise_value_per_share=Decimal("10"),
        evidence_ids=["example:valuation"],
        assumption_names=["illustrative_inputs"],
        unresolved_comparison_ids=[],
    )
    market_price = GreenwaldMarketPriceObservation(
        company="Illustrative Co",
        as_of=price_date,
        price_per_share=Decimal("12"),
        currency="USD",
        source=SourceRef(kind="manual", uri="research://illustrative-price"),
        evidence_id="example:market-price",
    )
    margin_assumption = GreenwaldAnalystAssumption(
        name="required_discount",
        value="0.25",
        unit="ratio",
        rationale="Illustrative margin-of-safety policy.",
        as_of=valuation_cutoff,
        source=SourceRef(kind="manual", uri="research://illustrative-policy"),
    )
    result = build_greenwald_margin_of_safety_analysis(
        valuation,
        market_price,
        reference_basis="earnings_power",
        margin_of_safety_assumption=margin_assumption,
        allow_subsequent_market_price=True,
    )
    print(f"Valuation information cutoff: {result.as_of.isoformat()}")
    print(
        f"Market-price observation date: {result.market_price_as_of.isoformat()}"
    )
    print(f"Implied discount to EPV: {result.implied_discount_to_reference}")


if __name__ == "__main__":
    main()
