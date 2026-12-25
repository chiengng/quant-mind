"""Explicit, taxonomy-aware Greenwald metric mapping candidates.

Mappings are exact taxonomy/tag declarations. The output is a review queue,
not a canonical fact selector: competing tags, units, periods and accessions
remain separate observations.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Literal

from quantmind.preprocess.sec_edgar import SecFact, SecSource
from quantmind.preprocess.sec_taxonomy import TaxonomyData

MetricPeriodType = Literal["duration", "instant"]
MetricGroupStatus = Literal[
    "single_candidate",
    "multiple_tags",
    "multiple_accessions",
    "multiple_tags_and_accessions",
    "repeated_same_tag_same_accession",
]
MetricMappingStatus = Literal[
    "mapped",
    "unmapped",
    "taxonomy_not_supplied",
    "taxonomy_concept_not_found",
    "taxonomy_concept_ambiguous",
    "period_type_mismatch",
    "period_type_unavailable",
    "taxonomy_namespace_unverified",
    "taxonomy_concept_namespace_mismatch",
]


@dataclass(frozen=True, slots=True)
class SecGreenwaldMetricDefinition:
    """An explicit canonical metric mapping for one exact taxonomy/tag pair."""

    metric: str
    taxonomy: str
    tag: str
    period_type: MetricPeriodType
    description: str
    mapping_source: str
    namespace_uri: str | None = None


@dataclass(frozen=True, slots=True)
class SecGreenwaldMetricCandidate:
    """One fact offered as a candidate for an explicitly mapped metric."""

    fact: SecFact
    metric: str | None
    status: MetricMappingStatus
    mapping: SecGreenwaldMetricDefinition | None
    taxonomy_concept_qnames: tuple[str, ...]
    taxonomy_source_urls: tuple[str, ...]
    company_facts_source: SecSource | None
    warnings: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class SecGreenwaldMetricDiscoveryCandidate:
    """A taxonomy-label lead for analyst review, never an accepted mapping."""

    fact: SecFact
    proposed_metric: str
    taxonomy_concept_qname: str
    taxonomy_label: str
    taxonomy_label_source_url: str
    period_type: MetricPeriodType
    warning: str


@dataclass(frozen=True, slots=True)
class SecGreenwaldMetricCandidateGroup:
    """Candidates sharing an exact metric, unit and reported period context."""

    cik: str
    metric: str
    unit: str
    period_start: date | None
    period_end: date
    candidate_indices: tuple[int, ...]
    tags: tuple[str, ...]
    accessions: tuple[str, ...]
    missing_accession_count: int
    status: MetricGroupStatus
    distinct_values: tuple[str, ...] = ()
    same_tag_accession_value_conflict: bool = False


@dataclass(frozen=True, slots=True)
class SecGreenwaldMetricCandidateReview:
    """Source-preserving mapping review over supplied Company Facts."""

    candidates: tuple[SecGreenwaldMetricCandidate, ...]
    unmapped_facts: tuple[SecFact, ...]
    warnings: tuple[str, ...]
    groups: tuple[SecGreenwaldMetricCandidateGroup, ...] = ()
    discovery_candidates: tuple[SecGreenwaldMetricDiscoveryCandidate, ...] = ()


# This registry is intentionally conservative. A metric can have multiple
# exact standard tags; those remain competing candidates rather than a ranked
# preference list. Custom taxonomy tags are never inferred from their labels.
DEFAULT_METRIC_DEFINITIONS: tuple[SecGreenwaldMetricDefinition, ...] = (
    SecGreenwaldMetricDefinition(
        "revenue",
        "us-gaap",
        "RevenueFromContractWithCustomerExcludingAssessedTax",
        "duration",
        "Revenue from customer contracts, excluding assessed tax.",
        "US-GAAP exact concept mapping",
    ),
    SecGreenwaldMetricDefinition(
        "revenue",
        "us-gaap",
        "Revenues",
        "duration",
        "Revenue as reported under the legacy/general concept.",
        "US-GAAP exact concept mapping",
    ),
    SecGreenwaldMetricDefinition(
        "revenue",
        "us-gaap",
        "SalesRevenueNet",
        "duration",
        "Net sales revenue.",
        "US-GAAP exact concept mapping",
    ),
    SecGreenwaldMetricDefinition(
        "cost_of_revenue",
        "us-gaap",
        "CostOfRevenue",
        "duration",
        "Cost of revenue.",
        "US-GAAP exact concept mapping",
    ),
    SecGreenwaldMetricDefinition(
        "cost_of_revenue",
        "us-gaap",
        "CostOfGoodsAndServicesSold",
        "duration",
        "Cost of goods and services sold.",
        "US-GAAP exact concept mapping",
    ),
    SecGreenwaldMetricDefinition(
        "gross_profit",
        "us-gaap",
        "GrossProfit",
        "duration",
        "Gross profit.",
        "US-GAAP exact concept mapping",
    ),
    SecGreenwaldMetricDefinition(
        "operating_income",
        "us-gaap",
        "OperatingIncomeLoss",
        "duration",
        "Operating income or loss.",
        "US-GAAP exact concept mapping",
    ),
    SecGreenwaldMetricDefinition(
        "net_income",
        "us-gaap",
        "NetIncomeLoss",
        "duration",
        "Net income or loss.",
        "US-GAAP exact concept mapping",
    ),
    SecGreenwaldMetricDefinition(
        "net_income",
        "us-gaap",
        "ProfitLoss",
        "duration",
        "Profit or loss.",
        "US-GAAP exact concept mapping",
    ),
    SecGreenwaldMetricDefinition(
        "operating_cash_flow",
        "us-gaap",
        "NetCashProvidedByUsedInOperatingActivities",
        "duration",
        "Net cash provided by or used in operating activities.",
        "US-GAAP exact concept mapping",
    ),
    SecGreenwaldMetricDefinition(
        "capital_expenditures",
        "us-gaap",
        "PaymentsToAcquirePropertyPlantAndEquipment",
        "duration",
        "Payments to acquire property, plant and equipment.",
        "US-GAAP exact concept mapping",
    ),
    SecGreenwaldMetricDefinition(
        "cash_and_equivalents",
        "us-gaap",
        "CashAndCashEquivalentsAtCarryingValue",
        "instant",
        "Cash and cash equivalents at carrying value.",
        "US-GAAP exact concept mapping",
    ),
    SecGreenwaldMetricDefinition(
        "total_assets",
        "us-gaap",
        "Assets",
        "instant",
        "Total assets.",
        "US-GAAP exact concept mapping",
    ),
    SecGreenwaldMetricDefinition(
        "total_liabilities",
        "us-gaap",
        "Liabilities",
        "instant",
        "Total liabilities.",
        "US-GAAP exact concept mapping",
    ),
    SecGreenwaldMetricDefinition(
        "inventory",
        "us-gaap",
        "InventoryNet",
        "instant",
        "Inventory, net.",
        "US-GAAP exact concept mapping",
    ),
    SecGreenwaldMetricDefinition(
        "accounts_receivable",
        "us-gaap",
        "AccountsReceivableNetCurrent",
        "instant",
        "Current accounts receivable, net.",
        "US-GAAP exact concept mapping",
    ),
    SecGreenwaldMetricDefinition(
        "accounts_receivable",
        "us-gaap",
        "AccountsReceivableNet",
        "instant",
        "Accounts receivable, net.",
        "US-GAAP exact concept mapping",
    ),
    SecGreenwaldMetricDefinition(
        "property_plant_equipment_net",
        "us-gaap",
        "PropertyPlantAndEquipmentNet",
        "instant",
        "Property, plant and equipment, net.",
        "US-GAAP exact concept mapping",
    ),
    SecGreenwaldMetricDefinition(
        "goodwill",
        "us-gaap",
        "Goodwill",
        "instant",
        "Goodwill.",
        "US-GAAP exact concept mapping",
    ),
    SecGreenwaldMetricDefinition(
        "intangible_assets",
        "us-gaap",
        "FiniteLivedIntangibleAssetsNet",
        "instant",
        "Finite-lived intangible assets, net.",
        "US-GAAP exact concept mapping",
    ),
    SecGreenwaldMetricDefinition(
        "intangible_assets",
        "us-gaap",
        "IndefiniteLivedIntangibleAssetsExcludingGoodwill",
        "instant",
        "Indefinite-lived intangible assets, excluding goodwill.",
        "US-GAAP exact concept mapping",
    ),
    SecGreenwaldMetricDefinition(
        "operating_lease_assets",
        "us-gaap",
        "OperatingLeaseRightOfUseAsset",
        "instant",
        "Operating lease right-of-use asset.",
        "US-GAAP exact concept mapping",
    ),
    SecGreenwaldMetricDefinition(
        "accounts_payable",
        "us-gaap",
        "AccountsPayableCurrent",
        "instant",
        "Current accounts payable.",
        "US-GAAP exact concept mapping",
    ),
    SecGreenwaldMetricDefinition(
        "accrued_liabilities_current",
        "us-gaap",
        "AccruedLiabilitiesCurrent",
        "instant",
        "Current accrued liabilities.",
        "US-GAAP exact concept mapping",
    ),
    SecGreenwaldMetricDefinition(
        "current_liabilities",
        "us-gaap",
        "LiabilitiesCurrent",
        "instant",
        "Current liabilities.",
        "US-GAAP exact concept mapping",
    ),
    SecGreenwaldMetricDefinition(
        "current_debt",
        "us-gaap",
        "LongTermDebtCurrent",
        "instant",
        "Current portion of long-term debt.",
        "US-GAAP exact concept mapping",
    ),
    SecGreenwaldMetricDefinition(
        "long_term_debt",
        "us-gaap",
        "LongTermDebtNoncurrent",
        "instant",
        "Long-term debt, noncurrent.",
        "US-GAAP exact concept mapping",
    ),
    SecGreenwaldMetricDefinition(
        "long_term_debt",
        "us-gaap",
        "LongTermDebt",
        "instant",
        "Long-term debt.",
        "US-GAAP exact concept mapping",
    ),
    SecGreenwaldMetricDefinition(
        "stockholders_equity",
        "us-gaap",
        "StockholdersEquity",
        "instant",
        "Stockholders' equity.",
        "US-GAAP exact concept mapping",
    ),
    SecGreenwaldMetricDefinition(
        "stockholders_equity",
        "us-gaap",
        "StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest",
        "instant",
        "Equity including noncontrolling interests.",
        "US-GAAP exact concept mapping",
    ),
    SecGreenwaldMetricDefinition(
        "depreciation_amortization",
        "us-gaap",
        "DepreciationDepletionAndAmortization",
        "duration",
        "Depreciation, depletion and amortization.",
        "US-GAAP exact concept mapping",
    ),
    SecGreenwaldMetricDefinition(
        "depreciation_amortization",
        "us-gaap",
        "DepreciationDepletionAndAmortizationPropertyPlantAndEquipment",
        "duration",
        "Depreciation, depletion and amortization of property, plant and equipment.",
        "US-GAAP exact concept mapping",
    ),
    SecGreenwaldMetricDefinition(
        "income_tax_expense",
        "us-gaap",
        "IncomeTaxExpenseBenefit",
        "duration",
        "Income tax expense or benefit.",
        "US-GAAP exact concept mapping",
    ),
    SecGreenwaldMetricDefinition(
        "pretax_income",
        "us-gaap",
        "IncomeLossFromContinuingOperationsBeforeIncomeTaxesExtraordinaryItemsNoncontrollingInterest",
        "duration",
        "Income from continuing operations before income taxes.",
        "US-GAAP exact concept mapping",
    ),
    SecGreenwaldMetricDefinition(
        "weighted_average_diluted_shares",
        "us-gaap",
        "WeightedAverageNumberOfDilutedSharesOutstanding",
        "duration",
        "Weighted-average diluted shares outstanding.",
        "US-GAAP exact concept mapping",
    ),
    SecGreenwaldMetricDefinition(
        "common_shares_outstanding",
        "us-gaap",
        "EntityCommonStockSharesOutstanding",
        "instant",
        "Entity common shares outstanding.",
        "US-GAAP exact concept mapping",
    ),
    SecGreenwaldMetricDefinition(
        "advertising_expense",
        "us-gaap",
        "AdvertisingExpense",
        "duration",
        "Advertising expense.",
        "US-GAAP exact concept mapping",
    ),
    SecGreenwaldMetricDefinition(
        "research_and_development_expense",
        "us-gaap",
        "ResearchAndDevelopmentExpense",
        "duration",
        "Research and development expense.",
        "US-GAAP exact concept mapping",
    ),
    SecGreenwaldMetricDefinition(
        "interest_expense",
        "us-gaap",
        "InterestExpenseNonOperating",
        "duration",
        "Non-operating interest expense.",
        "US-GAAP exact concept mapping",
    ),
    SecGreenwaldMetricDefinition(
        "interest_expense",
        "us-gaap",
        "InterestAndDebtExpense",
        "duration",
        "Interest and debt expense.",
        "US-GAAP exact concept mapping",
    ),
    SecGreenwaldMetricDefinition(
        "short_term_investments",
        "us-gaap",
        "ShortTermInvestments",
        "instant",
        "Short-term investments.",
        "US-GAAP exact concept mapping",
    ),
    SecGreenwaldMetricDefinition(
        "other_current_assets",
        "us-gaap",
        "OtherCurrentAssets",
        "instant",
        "Other current assets.",
        "US-GAAP exact concept mapping",
    ),
    SecGreenwaldMetricDefinition(
        "deferred_tax_assets",
        "us-gaap",
        "DeferredIncomeTaxAssetsNet",
        "instant",
        "Deferred income tax assets, net.",
        "US-GAAP exact concept mapping",
    ),
    SecGreenwaldMetricDefinition(
        "operating_lease_liabilities_current",
        "us-gaap",
        "OperatingLeaseLiabilityCurrent",
        "instant",
        "Current operating lease liabilities.",
        "US-GAAP exact concept mapping",
    ),
    SecGreenwaldMetricDefinition(
        "operating_lease_liabilities_noncurrent",
        "us-gaap",
        "OperatingLeaseLiabilityNoncurrent",
        "instant",
        "Noncurrent operating lease liabilities.",
        "US-GAAP exact concept mapping",
    ),
    SecGreenwaldMetricDefinition(
        "pension_obligations",
        "us-gaap",
        "PensionAndOtherPostretirementDefinedBenefitPlansLiabilitiesNoncurrent",
        "instant",
        "Noncurrent pension and other postretirement benefit obligations.",
        "US-GAAP exact concept mapping",
    ),
    SecGreenwaldMetricDefinition(
        "noncontrolling_interests",
        "us-gaap",
        "MinorityInterest",
        "instant",
        "Noncontrolling interest.",
        "US-GAAP exact concept mapping",
    ),
    SecGreenwaldMetricDefinition(
        "preferred_stock_claims",
        "us-gaap",
        "PreferredStocksIncludingAdditionalPaidInCapital",
        "instant",
        "Preferred stock including additional paid-in capital.",
        "US-GAAP exact concept mapping",
    ),
    SecGreenwaldMetricDefinition(
        "dividends_paid",
        "us-gaap",
        "PaymentsOfDividendsCommonStock",
        "duration",
        "Payments of dividends on common stock.",
        "US-GAAP exact concept mapping",
    ),
    SecGreenwaldMetricDefinition(
        "share_repurchases",
        "us-gaap",
        "PaymentsForRepurchaseOfCommonStock",
        "duration",
        "Payments for repurchase of common stock.",
        "US-GAAP exact concept mapping",
    ),
)


def _definition_index(
    definitions: tuple[SecGreenwaldMetricDefinition, ...],
) -> dict[tuple[str, str], SecGreenwaldMetricDefinition]:
    index: dict[tuple[str, str], SecGreenwaldMetricDefinition] = {}
    for definition in definitions:
        key = (definition.taxonomy.casefold(), definition.tag)
        if key in index:
            raise ValueError(
                "Metric definitions must not repeat an exact taxonomy/tag pair: "
                f"{definition.taxonomy}:{definition.tag}"
            )
        if (
            not definition.metric.strip()
            or not definition.mapping_source.strip()
        ):
            raise ValueError("Metric and mapping_source must not be blank")
        index[key] = definition
    return index


def _qname_namespace(qname: str) -> str | None:
    if qname.startswith("{") and "}" in qname:
        return qname[1:].split("}", 1)[0]
    if ":" in qname:
        return qname.split(":", 1)[0]
    return None


def _mapping_namespace_status(
    mapping: SecGreenwaldMetricDefinition,
    concept_qname: str,
) -> MetricMappingStatus | None:
    namespace = _qname_namespace(concept_qname)
    if mapping.taxonomy.casefold() == "us-gaap":
        if namespace == "us-gaap" or (
            namespace is not None and "fasb.org/us-gaap/" in namespace
        ):
            return None
        return "taxonomy_concept_namespace_mismatch"
    if mapping.namespace_uri is None:
        return "taxonomy_namespace_unverified"
    if namespace != mapping.namespace_uri:
        return "taxonomy_concept_namespace_mismatch"
    return None


def mapping_namespace_status(
    mapping: SecGreenwaldMetricDefinition,
    concept_qname: str,
) -> MetricMappingStatus | None:
    """Public namespace validation for explicit metric mappings."""
    return _mapping_namespace_status(mapping, concept_qname)


def _taxonomy_concepts(
    fact: SecFact,
    taxonomy: TaxonomyData | None,
) -> tuple[tuple[str, ...], tuple[str, ...]]:
    if taxonomy is None:
        return (), ()
    concepts = tuple(
        concept for concept in taxonomy.concepts if concept.name == fact.tag
    )
    return (
        tuple(sorted({item.qname for item in concepts})),
        tuple(
            sorted(
                {
                    source_url
                    for item in concepts
                    if (source_url := getattr(item, "source_url", None))
                }
            )
        ),
    )


def _group_metric_candidates(
    candidates: tuple[SecGreenwaldMetricCandidate, ...],
) -> tuple[
    tuple[SecGreenwaldMetricCandidateGroup, ...],
    tuple[str, ...],
]:
    grouped: dict[
        tuple[str, str, str, date | None, date],
        list[tuple[int, SecGreenwaldMetricCandidate]],
    ] = {}
    units_by_metric: dict[tuple[str, str], set[str]] = {}
    periods_by_metric: dict[tuple[str, str], set[tuple[date | None, date]]] = {}
    for index, candidate in enumerate(candidates):
        if candidate.metric is None:
            continue
        fact = candidate.fact
        key = (
            fact.cik,
            candidate.metric,
            fact.unit,
            fact.start,
            fact.end,
        )
        grouped.setdefault(key, []).append((index, candidate))
        issuer_metric = (fact.cik, candidate.metric)
        units_by_metric.setdefault(issuer_metric, set()).add(fact.unit)
        periods_by_metric.setdefault(issuer_metric, set()).add(
            (fact.start, fact.end)
        )

    groups: list[SecGreenwaldMetricCandidateGroup] = []
    warnings: list[str] = []
    ordered_keys = sorted(
        grouped,
        key=lambda item: (
            item[0],
            item[1],
            item[2],
            item[3] is not None,
            item[3] or date.min,
            item[4],
        ),
    )
    for cik, metric, unit, period_start, period_end in ordered_keys:
        members = grouped[(cik, metric, unit, period_start, period_end)]
        tags = tuple(sorted({item.fact.tag for _, item in members}))
        accessions = tuple(
            sorted(
                {
                    item.fact.accession_number
                    for _, item in members
                    if item.fact.accession_number is not None
                }
            )
        )
        missing_accession_count = sum(
            item.fact.accession_number is None for _, item in members
        )
        distinct_values = tuple(
            sorted({str(item.fact.value) for _, item in members})
        )
        values_by_tag_accession: dict[tuple[str, str], set[Decimal]] = {}
        for _, item in members:
            accession = item.fact.accession_number
            if accession is None:
                continue
            values_by_tag_accession.setdefault(
                (item.fact.tag, accession), set()
            ).add(item.fact.value)
        same_tag_accession_value_conflict = any(
            len(values) > 1 for values in values_by_tag_accession.values()
        )
        if len(members) == 1:
            status: MetricGroupStatus = "single_candidate"
        elif len(tags) > 1 and len(accessions) > 1:
            status = "multiple_tags_and_accessions"
        elif len(tags) > 1:
            status = "multiple_tags"
        elif len(accessions) > 1:
            status = "multiple_accessions"
        else:
            status = "repeated_same_tag_same_accession"
        groups.append(
            SecGreenwaldMetricCandidateGroup(
                cik=cik,
                metric=metric,
                unit=unit,
                period_start=period_start,
                period_end=period_end,
                candidate_indices=tuple(index for index, _ in members),
                tags=tags,
                accessions=accessions,
                missing_accession_count=missing_accession_count,
                status=status,
                distinct_values=distinct_values,
                same_tag_accession_value_conflict=(
                    same_tag_accession_value_conflict
                ),
            )
        )
        if status == "repeated_same_tag_same_accession":
            warnings.append(
                f"Metric {metric!r} has repeated same-tag candidates in the "
                "same accession/unit/period context; duplicate observations "
                "remain separate."
            )
        if len(tags) > 1:
            warnings.append(
                f"Metric {metric!r} has multiple taxonomy tags in the same "
                f"unit/period group ({', '.join(tags)}); candidates remain separate."
            )
        if len(accessions) > 1:
            warnings.append(
                f"Metric {metric!r} has multiple filing accessions in the same "
                "unit/period group; no authoritative version was selected."
            )
        if same_tag_accession_value_conflict:
            warnings.append(
                f"Metric {metric!r} has differing values for the same exact "
                "tag and accession within one unit/period group; observations "
                "remain separate and require source-context review."
            )
        if missing_accession_count:
            warnings.append(
                f"Metric {metric!r} has {missing_accession_count} candidate(s) "
                "without accession provenance in this unit/period group."
            )

    for cik, metric in sorted(units_by_metric):
        if len(units_by_metric[(cik, metric)]) > 1:
            warnings.append(
                f"Metric {metric!r} appears in multiple exact units "
                f"for CIK {cik} ({', '.join(sorted(units_by_metric[(cik, metric)]))}); groups remain "
                "separate and no unit conversion was attempted."
            )
        if len(periods_by_metric[(cik, metric)]) > 1:
            warnings.append(
                f"Metric {metric!r} for CIK {cik} appears in multiple reported periods; "
                "groups remain separate and no annualization or period "
                "alignment was attempted."
            )
    return tuple(groups), tuple(warnings)


_DISCOVERY_LABEL_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    (
        "revenue",
        re.compile(
            r"\b(net sales|sales revenue|revenue from contracts|total revenue)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "operating_income",
        re.compile(
            r"\b(operating income|income from operations|operating profit)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "net_income",
        re.compile(
            r"\b(net income|profit for the period|profit or loss)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "operating_cash_flow",
        re.compile(
            r"\b(net cash (provided by|used in) operating activities)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "capital_expenditures",
        re.compile(
            r"\b(payments? to acquire|purchases? of) (property|property, plant|fixed assets|plant and equipment)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "depreciation_amortization",
        re.compile(
            r"\b(depreciation|amortization|depreciation and amortization)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "cash_and_equivalents",
        re.compile(
            r"\b(cash and cash equivalents|cash equivalents)\b",
            re.IGNORECASE,
        ),
    ),
    ("total_assets", re.compile(r"\btotal assets\b", re.IGNORECASE)),
    (
        "total_liabilities",
        re.compile(r"\btotal liabilities\b", re.IGNORECASE),
    ),
    (
        "long_term_debt",
        re.compile(r"\b(long[- ]term debt|borrowings)\b", re.IGNORECASE),
    ),
    ("inventory", re.compile(r"\binventor(y|ies)\b", re.IGNORECASE)),
    (
        "accounts_receivable",
        re.compile(
            r"\b(accounts? receivable|trade receivables)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "stockholders_equity",
        re.compile(
            r"\b(stockholders'? equity|shareholders'? equity)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "income_tax_expense",
        re.compile(
            r"\b(income tax expense|income tax benefit)\b",
            re.IGNORECASE,
        ),
    ),
)


DISCOVERY_LABEL_PATTERNS = _DISCOVERY_LABEL_PATTERNS


def _taxonomy_metric_discovery_candidates(
    facts: tuple[SecFact, ...],
    taxonomies_by_accession: dict[str, TaxonomyData],
    explicitly_mapped: set[tuple[str, str]],
) -> tuple[SecGreenwaldMetricDiscoveryCandidate, ...]:
    """Suggest metric families from unique accession taxonomy labels only."""
    discovered: list[SecGreenwaldMetricDiscoveryCandidate] = []
    for fact in facts:
        if (fact.taxonomy.casefold(), fact.tag) in explicitly_mapped:
            continue
        if fact.accession_number is None:
            continue
        taxonomy = taxonomies_by_accession.get(fact.accession_number)
        if taxonomy is None:
            continue
        concepts = tuple(
            item for item in taxonomy.concepts if item.name == fact.tag
        )
        qnames = {item.qname for item in concepts}
        if len(qnames) != 1:
            continue
        qname = next(iter(qnames))
        for label in getattr(taxonomy, "labels", ()):
            if (
                label.concept_qname != qname
                or label.language not in {None, "en", "en-US"}
                or not label.text.strip()
            ):
                continue
            matches = [
                metric
                for metric, pattern in _DISCOVERY_LABEL_PATTERNS
                if pattern.search(label.text)
            ]
            if len(matches) != 1:
                continue
            discovered.append(
                SecGreenwaldMetricDiscoveryCandidate(
                    fact=fact,
                    proposed_metric=matches[0],
                    taxonomy_concept_qname=qname,
                    taxonomy_label=label.text,
                    taxonomy_label_source_url=getattr(label, "source_url", ""),
                    period_type="instant" if fact.start is None else "duration",
                    warning=(
                        "Taxonomy-label discovery only: this is not an explicit "
                        "mapping, canonical fact selection, or accounting conclusion. "
                        "Confirm the concept definition, periodType, dimensions, "
                        "unit, context and filing presentation before use."
                    ),
                )
            )
    return tuple(discovered)


def map_sec_greenwald_metric_candidates(
    facts: tuple[SecFact, ...],
    *,
    taxonomies_by_accession: dict[str, TaxonomyData] | None = None,
    company_facts_source: SecSource | None = None,
    definitions: tuple[SecGreenwaldMetricDefinition, ...] = (
        DEFAULT_METRIC_DEFINITIONS
    ),
) -> SecGreenwaldMetricCandidateReview:
    """Map exact known concepts to review candidates without selecting facts.

    Taxonomy validation is accession-scoped. A missing DTS, missing concept,
    or ambiguous concept declaration remains an explicit status. Facts without
    an exact registry entry are retained as unmapped, including custom tags.
    """
    definition_index = _definition_index(definitions)
    taxonomies = taxonomies_by_accession or {}
    candidates: list[SecGreenwaldMetricCandidate] = []
    unmapped: list[SecFact] = []
    warnings: list[str] = []

    for fact in facts:
        mapping = definition_index.get((fact.taxonomy.casefold(), fact.tag))
        taxonomy = (
            taxonomies.get(fact.accession_number)
            if fact.accession_number is not None
            else None
        )
        qnames, source_urls = _taxonomy_concepts(fact, taxonomy)
        if mapping is None:
            unmapped.append(fact)
            local_warnings = [
                "No explicit taxonomy/tag mapping exists. The fact is retained "
                "as unmapped; labels are not used to infer a metric."
            ]
            if taxonomy is None:
                local_warnings.append(
                    "No accession-matched taxonomy DTS was supplied to support "
                    "manual review of this unmapped concept."
                )
            elif not qnames:
                local_warnings.append(
                    "The exact tag was not found in the accession-matched "
                    "taxonomy DTS; concept resolution remains incomplete."
                )
            warnings.extend(local_warnings)
            candidates.append(
                SecGreenwaldMetricCandidate(
                    fact=fact,
                    metric=None,
                    status="unmapped",
                    mapping=None,
                    taxonomy_concept_qnames=qnames,
                    taxonomy_source_urls=source_urls,
                    company_facts_source=company_facts_source,
                    warnings=tuple(local_warnings),
                )
            )
            continue
        if taxonomy is None:
            status: MetricMappingStatus = "taxonomy_not_supplied"
            local_warnings = (
                "No taxonomy DTS was supplied for this fact's exact accession; "
                "the explicit registry mapping is provisional pending concept validation.",
            )
        else:
            concept_qname = next(iter(qnames), None)
            if concept_qname is None:
                status = "taxonomy_concept_not_found"
                local_warnings = (
                    "The exact tag was not found in the accession-matched taxonomy DTS.",
                )
            elif len(qnames) > 1:
                status = "taxonomy_concept_ambiguous"
                local_warnings = (
                    "Multiple taxonomy concept QNames share this local tag; "
                    "namespace resolution is required before validation.",
                )
            else:
                concept = next(
                    item
                    for item in taxonomy.concepts
                    if item.qname == concept_qname
                )
                namespace_status = _mapping_namespace_status(
                    mapping, concept.qname
                )
                actual_period_type = (
                    "instant" if fact.start is None else "duration"
                )
                if namespace_status == "taxonomy_namespace_unverified":
                    status = namespace_status
                    local_warnings = (
                        "Custom taxonomy namespace was not supplied on the "
                        "explicit mapping; the concept QName cannot be "
                        "validated against its namespace.",
                    )
                elif namespace_status == "taxonomy_concept_namespace_mismatch":
                    status = namespace_status
                    local_warnings = (
                        "The accession-matched concept local name exists, but "
                        "its QName namespace does not match the mapping taxonomy.",
                    )
                elif concept.period_type in {"instant", "duration"} and (
                    concept.period_type != mapping.period_type
                    or actual_period_type != mapping.period_type
                ):
                    status = "period_type_mismatch"
                    local_warnings = (
                        "Fact context duration does not agree with the explicit "
                        "metric definition and taxonomy concept periodType.",
                    )
                elif concept.period_type not in {"instant", "duration"}:
                    status = "period_type_unavailable"
                    local_warnings = (
                        "Taxonomy concept periodType is unavailable; the "
                        "explicit mapping remains provisional.",
                    )
                else:
                    status = "mapped"
                    local_warnings = ()
        candidates.append(
            SecGreenwaldMetricCandidate(
                fact=fact,
                metric=mapping.metric,
                status=status,
                mapping=mapping,
                taxonomy_concept_qnames=qnames,
                taxonomy_source_urls=source_urls,
                company_facts_source=company_facts_source,
                warnings=local_warnings,
            )
        )
        warnings.extend(local_warnings)

    if facts and company_facts_source is None:
        warnings.append(
            "Company Facts response provenance was not supplied; accession "
            "and filing metadata remain on each fact, but response URL/hash "
            "and retrieval time are unavailable in this mapping review."
        )
    if not facts:
        warnings.append(
            "No Company Facts observations were supplied; mapping coverage is "
            "unknown, not zero or evidence that metrics are absent."
        )
    if unmapped:
        warnings.append(
            f"{len(unmapped)} fact observations have no explicit canonical "
            "metric mapping and remain available for manual review."
        )
    candidate_tuple = tuple(candidates)
    groups, group_warnings = _group_metric_candidates(candidate_tuple)
    warnings.extend(group_warnings)
    discovery_candidates = _taxonomy_metric_discovery_candidates(
        facts, taxonomies, set(definition_index)
    )
    if discovery_candidates:
        warnings.append(
            f"{len(discovery_candidates)} custom taxonomy label matches are available "
            "as discovery-only metric leads; none is promoted to an explicit mapping."
        )
    return SecGreenwaldMetricCandidateReview(
        candidates=candidate_tuple,
        unmapped_facts=tuple(unmapped),
        warnings=tuple(dict.fromkeys(warnings)),
        groups=groups,
        discovery_candidates=discovery_candidates,
    )


__all__ = [
    "DEFAULT_METRIC_DEFINITIONS",
    "DISCOVERY_LABEL_PATTERNS",
    "MetricGroupStatus",
    "MetricMappingStatus",
    "MetricPeriodType",
    "SecGreenwaldMetricCandidate",
    "SecGreenwaldMetricCandidateGroup",
    "SecGreenwaldMetricDiscoveryCandidate",
    "SecGreenwaldMetricCandidateReview",
    "SecGreenwaldMetricDefinition",
    "map_sec_greenwald_metric_candidates",
    "mapping_namespace_status",
]
