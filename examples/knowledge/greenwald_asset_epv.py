"""Calculate illustrative Greenwald asset value and earnings power."""

from datetime import datetime, timezone
from decimal import Decimal

from quantmind.knowledge._base import SourceRef
from quantmind.knowledge.greenwald import (
    AssetValuation,
    AssetValueLine,
    EarningsAdjustment,
    EarningsPowerValuation,
)


def main() -> None:
    """Build two independent, assumption-explicit valuation views."""
    provenance = {
        "as_of": datetime.now(timezone.utc),
        "source": SourceRef(
            kind="manual", uri="research://illustrative-example"
        ),
    }
    assets = AssetValuation(
        **provenance,
        company="Illustrative Manufacturing Co",
        valuation_basis="reproduction",
        business_viability="viable",
        unit="USD millions",
        diluted_shares_unit="million shares",
        assets=[
            AssetValueLine(
                name="Working capital",
                reported_value=Decimal("80"),
                adjusted_value=Decimal("80"),
            ),
            AssetValueLine(
                name="Property and equipment",
                reported_value=Decimal("120"),
                adjusted_value=Decimal("155"),
                adjustment_rationale=(
                    "Illustrative analyst replacement-cost estimate."
                ),
            ),
        ],
        total_liabilities=Decimal("90"),
        preferred_claims=Decimal("0"),
        diluted_shares=Decimal("20"),
    )
    epv = EarningsPowerValuation(
        **provenance,
        company="Illustrative Manufacturing Co",
        reported_operating_earnings=Decimal("30"),
        adjustments=[
            EarningsAdjustment(
                description="Remove one-time restructuring cost",
                amount=Decimal("4"),
                rationale="Illustrative non-recurring item.",
            )
        ],
        normalized_tax_rate=Decimal("0.25"),
        maintenance_capex_after_tax=Decimal("8"),
        capitalization_rate=Decimal("0.10"),
        net_debt=Decimal("25"),
        diluted_shares=Decimal("20"),
    )
    print(f"Reproduction asset value/share: {assets.value_per_share}")
    print(f"No-growth EPV/share: {epv.value_per_share}")


if __name__ == "__main__":
    main()
