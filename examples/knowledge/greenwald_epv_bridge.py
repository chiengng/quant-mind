"""Build an evidence-linked EPV bridge with explicit input bindings."""

from datetime import datetime, timezone
from decimal import Decimal

from quantmind.knowledge._base import SourceRef
from quantmind.knowledge.greenwald import (
    GreenwaldAccountingNormalization,
    GreenwaldAnalystAssumption,
    GreenwaldEvidenceReference,
    GreenwaldNormalizedMetric,
)
from quantmind.knowledge.greenwald_valuation import (
    build_greenwald_earnings_power_bridge,
)


def main() -> None:
    """Build a reproducible bridge from illustrative, non-issuer inputs."""
    as_of = datetime(2026, 12, 20, tzinfo=timezone.utc)
    source = SourceRef(kind="manual", uri="research://illustrative-epv")
    assumptions = [
        GreenwaldAnalystAssumption(
            name=name,
            value=value,
            unit=unit,
            rationale="Explicit illustrative analyst input; not an SEC fact.",
            as_of=as_of,
            source=source,
        )
        for name, value, unit in [
            ("tax", "0.25", "ratio"),
            ("maintenance", "15", "USD millions"),
            ("cap_rate", "0.10", "dimensionless"),
            ("debt", "50", "USD millions"),
            ("shares", "10", "million shares"),
        ]
    ]
    normalization = GreenwaldAccountingNormalization(
        as_of=as_of,
        source=source,
        company="Illustrative Co",
        evidence=[
            GreenwaldEvidenceReference(
                evidence_id="example:operating-earnings",
                relationship="supports",
                interpretation="Illustrative reported operating earnings.",
            )
        ],
        assumptions=assumptions,
        metrics=[
            GreenwaldNormalizedMetric(
                name="Operating earnings",
                reported_value=Decimal("100"),
                unit="USD millions",
                period="FY2025",
                evidence_ids=["example:operating-earnings"],
                selection_rationale="Illustrative selected reported metric.",
            )
        ],
    )
    bridge = build_greenwald_earnings_power_bridge(
        normalization,
        metric_name="Operating earnings",
        period="FY2025",
        normalized_tax_rate=Decimal("0.25"),
        maintenance_capex_after_tax=Decimal("15"),
        capitalization_rate=Decimal("0.10"),
        net_debt=Decimal("50"),
        diluted_shares=Decimal("10"),
        assumption_bindings={
            "normalized_tax_rate": "tax",
            "maintenance_capex_after_tax": "maintenance",
            "capitalization_rate": "cap_rate",
            "net_debt": "debt",
            "diluted_shares": "shares",
        },
    )
    print(f"Illustrative EPV per share: {bridge.valuation.value_per_share}")
    print(f"EPV input-to-assumption lineage: {bridge.assumption_bindings}")


if __name__ == "__main__":
    main()
