"""Evidence-linked Coca-Cola Greenwald case using shared valuation contracts."""

from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal

from quantmind.knowledge._base import SourceRef
from quantmind.knowledge.greenwald import (
    GreenwaldAccountingAdjustment,
    GreenwaldAccountingNormalization,
    GreenwaldAnalystAssumption,
    GreenwaldEvidenceReference,
    GreenwaldNormalizedMetric,
)
from quantmind.knowledge.greenwald_asset_valuation import (
    GreenwaldAssetValueBridge,
    GreenwaldAssetValueInput,
    build_greenwald_asset_value_bridge,
)
from quantmind.knowledge.greenwald_valuation import (
    GreenwaldEarningsPowerBridge,
    build_greenwald_earnings_power_bridge,
)

D = Decimal
AS_OF = datetime(2026, 12, 24, tzinfo=timezone.utc)
PERIOD = "LTM to 2026-10-02"
SEC_FILINGS_URL = "https://www.sec.gov/edgar/browse/?CIK=21344&owner=exclude"
FY2025_10K_URL = (
    "https://www.sec.gov/Archives/edgar/data/21344/"
    "000162828026010047/ko-20251231.htm"
)
Q3_2026_10Q_URL = (
    "https://www.sec.gov/Archives/edgar/data/21344/"
    "000162828026067844/ko-20261002.htm"
)


@dataclass(frozen=True, slots=True)
class KoGreenwaldCase:
    """Shared-contract outputs for the reproducible KO case."""

    normalization: GreenwaldAccountingNormalization
    earnings_power: GreenwaldEarningsPowerBridge
    partial_reproduction: GreenwaldAssetValueBridge
    source_register: tuple[tuple[str, str], ...]


def _evidence() -> list[GreenwaldEvidenceReference]:
    """Return filing-linked evidence labels used by the case inputs."""
    descriptions = {
        "sec:fy2025-operating-income": (
            "FY2025 Form 10-K (accession 0001628280-26-010047) operating income: USD 13.762 billion."
        ),
        "sec:9m2026-operating-income": (
            "Q3 2026 Form 10-Q (accession 0001628280-26-067844) nine-month operating income: USD 13.496 billion."
        ),
        "sec:9m2025-operating-income": (
            "Q3 2026 Form 10-Q comparative nine-month 2025 operating income: USD 11.921 billion."
        ),
        "sec:cash-and-short-term": (
            "Q3 2026 cash and short-term investments: USD 13.685 billion."
        ),
        "sec:marketable-securities": (
            "Q3 2026 marketable securities: USD 2.910 billion."
        ),
        "sec:equity-method-investments": (
            "Q3 2026 equity-method investments: USD 20.710 billion."
        ),
        "sec:debt": "Q3 2026 debt and loans/notes payable: USD 41.619 billion.",
        "sec:property-and-equipment": (
            "Q3 2026 net PP&E plus accumulated depreciation: USD 18.504 billion."
        ),
        "sec:receivables": "Q3 2026 receivables: USD 3.571 billion.",
        "sec:inventory": "Q3 2026 inventory: USD 4.410 billion.",
        "sec:prepaid-current": "Q3 2026 prepaid current assets: USD 2.475 billion.",
        "sec:advertising-spend-9m-2026": (
            "Nine-month 2026 advertising expense: USD 4.719 billion."
        ),
        "sec:depreciation-9m-2026": (
            "Nine-month 2026 depreciation and amortization: USD 0.783 billion."
        ),
        "sec:total-assets-and-equity": (
            "Q3 2026 total assets USD 107.950 billion and total equity USD "
            "39.533 billion."
        ),
        "derived:total-liabilities": (
            "Derived total liabilities: total assets less total equity, "
            "USD 68.417 billion."
        ),
        "sec:capital-structure": (
            "Q3 2026 balance-sheet capital structure used for the zero "
            "preferred-claims input."
        ),
        "sec:diluted-average-shares-9m-2026": (
            "Nine-month 2026 diluted weighted-average shares: 4.313 billion."
        ),
    }
    return [
        GreenwaldEvidenceReference(
            evidence_id=evidence_id,
            relationship="supports",
            interpretation=description,
        )
        for evidence_id, description in descriptions.items()
    ]


def _assumption(
    name: str,
    value: str,
    unit: str,
    rationale: str,
) -> GreenwaldAnalystAssumption:
    """Create one dated, explicitly sourced analyst assumption."""
    return GreenwaldAnalystAssumption(
        name=name,
        value=value,
        unit=unit,
        rationale=rationale,
        as_of=AS_OF,
        source=SourceRef(
            kind="manual",
            uri="research://ko-greenwald-case-assumptions",
        ),
    )


def build_ko_greenwald_case() -> KoGreenwaldCase:
    """Build KO normalization, EPV and partial reproduction bridges.

    The earnings metric is rolled forward from FY2025 EBIT by replacing the
    prior-year nine-month period with the latest nine-month period. This is a
    transparent LTM construction, not a reported FY2026 result.

    The asset bridge is deliberately partial. It includes selected tangible
    and financial assets plus a simple advertising-investment proxy, while
    deducting total liabilities. It omits unappraised trademarks, goodwill and
    other asset categories, so it must not be presented as complete
    reproduction NAV or used to assert a franchise value.
    """
    evidence = _evidence()
    evidence_ids = {item.evidence_id for item in evidence}
    source = SourceRef(kind="http", uri=SEC_FILINGS_URL)

    assumptions = [
        _assumption(
            "normalized-tax-rate",
            "0.197",
            "dimensionless",
            "Underlying tax-rate assumption; excludes unusual discrete tax effects.",
        ),
        _assumption(
            "maintenance-capex-after-tax",
            "0.838332",
            "USD billions",
            "Annualized nine-month D&A of USD 1.044B is used as a maintenance "
            "capex proxy, multiplied by one minus the normalized tax rate.",
        ),
        _assumption(
            "capitalization-rate",
            "0.09",
            "dimensionless",
            "Analyst-selected no-growth capitalization rate.",
        ),
        _assumption(
            "net-debt",
            "4.314",
            "USD billions",
            "Debt of USD 41.619B less cash/short-term investments, marketable "
            "securities and equity-method investments totaling USD 37.305B.",
        ),
        _assumption(
            "diluted-shares",
            "4.313",
            "billion shares",
            "Nine-month 2026 diluted weighted-average shares.",
        ),
        _assumption(
            "ppe-replacement-uplift",
            "2.7756",
            "USD billions",
            "A 15% analyst uplift to gross PP&E of USD 18.504B.",
        ),
        _assumption(
            "brand-investment-proxy",
            "12.584",
            "USD billions",
            "Four-year half-life proxy applied to annualized advertising "
            "expense of USD 6.292B; not an independent brand appraisal.",
        ),
    ]
    assumptions_by_name = {item.name: item for item in assumptions}

    normalization = GreenwaldAccountingNormalization(
        as_of=AS_OF,
        source=source,
        company="The Coca-Cola Company",
        evidence=evidence,
        assumptions=assumptions,
        metrics=[
            GreenwaldNormalizedMetric(
                name="Operating earnings",
                reported_value=D("13.762"),
                unit="USD billions",
                period=PERIOD,
                evidence_ids=["sec:fy2025-operating-income"],
                selection_rationale=(
                    "FY2025 filed operating income is the base. Roll forward "
                    "to the latest LTM by replacing nine-month 2025 operating "
                    "income with nine-month 2026 operating income."
                ),
                adjustments=[
                    GreenwaldAccountingAdjustment(
                        description="LTM roll-forward",
                        amount=D("1.575"),
                        unit="USD billions",
                        period=PERIOD,
                        rationale=(
                            "USD 13.496B nine-month 2026 operating income "
                            "less USD 11.921B nine-month 2025 operating income."
                        ),
                        evidence_ids=[
                            "sec:9m2026-operating-income",
                            "sec:9m2025-operating-income",
                        ],
                    )
                ],
            )
        ],
    )

    earnings_power = build_greenwald_earnings_power_bridge(
        normalization,
        metric_name="Operating earnings",
        period=PERIOD,
        normalized_tax_rate=D("0.197"),
        maintenance_capex_after_tax=D("0.838332"),
        capitalization_rate=D("0.09"),
        net_debt=D("4.314"),
        diluted_shares=D("4.313"),
        assumption_bindings={
            "normalized_tax_rate": "normalized-tax-rate",
            "maintenance_capex_after_tax": "maintenance-capex-after-tax",
            "capitalization_rate": "capitalization-rate",
            "net_debt": "net-debt",
            "diluted_shares": "diluted-shares",
        },
    )

    assets = [
        GreenwaldAssetValueInput(
            name="Property and equipment",
            reported_value=D("18.504"),
            adjusted_value=D("21.2796"),
            adjustment_rationale="15% analyst replacement-cost uplift.",
            evidence_ids=["sec:property-and-equipment"],
            adjustment_assumption_name="ppe-replacement-uplift",
        ),
        GreenwaldAssetValueInput(
            name="Advertising investment proxy",
            reported_value=D("0"),
            adjusted_value=D("12.584"),
            adjustment_rationale=(
                "Crude four-year advertising investment proxy; not a brand appraisal."
            ),
            evidence_ids=["sec:advertising-spend-9m-2026"],
            adjustment_assumption_name="brand-investment-proxy",
        ),
        GreenwaldAssetValueInput(
            name="Receivables",
            reported_value=D("3.571"),
            adjusted_value=D("3.571"),
            evidence_ids=["sec:receivables"],
        ),
        GreenwaldAssetValueInput(
            name="Inventory",
            reported_value=D("4.410"),
            adjusted_value=D("4.410"),
            evidence_ids=["sec:inventory"],
        ),
        GreenwaldAssetValueInput(
            name="Prepaid current assets",
            reported_value=D("2.475"),
            adjusted_value=D("2.475"),
            evidence_ids=["sec:prepaid-current"],
        ),
        GreenwaldAssetValueInput(
            name="Cash and short-term investments",
            reported_value=D("13.685"),
            adjusted_value=D("13.685"),
            evidence_ids=["sec:cash-and-short-term"],
        ),
        GreenwaldAssetValueInput(
            name="Marketable securities",
            reported_value=D("2.910"),
            adjusted_value=D("2.910"),
            evidence_ids=["sec:marketable-securities"],
        ),
        GreenwaldAssetValueInput(
            name="Equity-method investments",
            reported_value=D("20.710"),
            adjusted_value=D("20.710"),
            evidence_ids=["sec:equity-method-investments"],
        ),
    ]
    partial_reproduction = build_greenwald_asset_value_bridge(
        as_of=AS_OF,
        source=source,
        company="The Coca-Cola Company",
        valuation_basis="reproduction",
        business_viability="viable",
        unit="USD billions",
        period=PERIOD,
        assets=assets,
        total_liabilities=D("68.417"),
        total_liabilities_evidence_ids=["derived:total-liabilities"],
        preferred_claims=D("0"),
        preferred_claims_evidence_ids=["sec:capital-structure"],
        diluted_shares=D("4.313"),
        diluted_shares_unit="billion shares",
        diluted_shares_evidence_ids=["sec:diluted-average-shares-9m-2026"],
        evidence=evidence,
        assumptions=assumptions,
    )

    source_register = (
        ("sec:fy2025-operating-income", FY2025_10K_URL),
        ("sec:9m2026-operating-income", Q3_2026_10Q_URL),
        ("sec:9m2025-operating-income", Q3_2026_10Q_URL),
        *(
            (item.evidence_id, Q3_2026_10Q_URL)
            for item in evidence
            if item.evidence_id.startswith("sec:")
            and item.evidence_id != "sec:fy2025-operating-income"
        ),
    )
    # Keep this explicit: the case has a partial asset bridge, not a complete
    # reproduction appraisal. No franchise residual is constructed here.
    assert evidence_ids.issuperset(partial_reproduction.evidence_ids)
    assert assumptions_by_name.keys().issuperset(
        partial_reproduction.assumption_names
    )
    return KoGreenwaldCase(
        normalization=normalization,
        earnings_power=earnings_power,
        partial_reproduction=partial_reproduction,
        source_register=source_register,
    )


if __name__ == "__main__":
    case = build_ko_greenwald_case()
    print(
        "Normalized LTM operating earnings (USD bn):",
        case.earnings_power.valuation.normalized_operating_earnings,
    )
    print(
        "EPV per share (USD):",
        case.earnings_power.valuation.value_per_share,
    )
    print(
        "Partial reproduction NAV (USD bn):",
        case.partial_reproduction.valuation.net_asset_value,
    )
