"""Conservative SIC-based first-pass equity business classification."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from quantmind.knowledge.greenwald_segment_mix import (\n    GreenwaldSegmentMixAnalysis,\n)

EquityArchetype = Literal[
    "bank",
    "insurer",
    "reit_candidate",
    "real_estate",
    "regulated_utility",
    "oil_and_gas",
    "mining",
    "pharmaceutical",
    "software",
    "telecommunications",
    "consumer_staples",
    "retailer",
    "wholesaler",
    "industrial",
    "other_financial",
    "other_operating_company",
    "unknown",
]

ValuationMethod = Literal[
    "greenwald_epv",
    "multi_stage_dcf",
    "asset_reproduction",
    "asset_nav",
    "relative_valuation",
    "bank_residual_income",
    "insurance_embedded_value",
    "residual_income",
    "reit_nav_ffo",
    "property_dcf",
    "regulated_asset_base",
    "dividend_discount",
    "commodity_normalized_dcf",
    "rnpv",
    "sum_of_parts",
    "manual_method_selection",
]


class EquityBusinessClassification(BaseModel):
    """SIC-derived candidate business archetype and valuation methods."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    issuer_name: str = Field(min_length=1)
    sic_code: str = Field(pattern=r"^\d{4}$")
    sic_description: str | None = None
    industry_group: str = Field(min_length=1)
    archetype: EquityArchetype
    candidate_valuation_methods: list[ValuationMethod] = Field(min_length=1)
    confidence: Literal["low", "medium"] = "low"
    classification_basis: Literal["sic_code_only"] = "sic_code_only"
    human_review_required: bool = True
    segment_mix_analysis: GreenwaldSegmentMixAnalysis | None = None
    rationale: str = Field(min_length=1)
    limitations: list[str] = Field(min_length=1)


_LIMITATIONS = [
    "SIC is an issuer-level industry label, not a segment-revenue breakdown.",
    "A conglomerate or diversified issuer may require sum-of-the-parts analysis.",
    "Candidate valuation methods are not approved automatically; review the "
    "business model, accounting and segment disclosures.",
    "Classification does not determine moat quality, earnings sustainability "
    "or the correct valuation assumptions.",
]


def _profile(
    issuer_name: str,
    sic_code: str,
    sic_description: str | None,
    *,
    industry_group: str,
    archetype: EquityArchetype,
    methods: list[ValuationMethod],
    confidence: Literal["low", "medium"],
    rationale: str,
) -> EquityBusinessClassification:
    """Construct one classification while retaining the SIC-only caveats."""
    return EquityBusinessClassification(
        issuer_name=issuer_name.strip(),
        sic_code=sic_code,
        sic_description=sic_description,
        industry_group=industry_group,
        archetype=archetype,
        candidate_valuation_methods=methods,
        confidence=confidence,
        rationale=rationale,
        limitations=list(_LIMITATIONS),
    )


def classify_equity_from_sic(
    sic_code: str | int,
    issuer_name: str,
    *,
    sic_description: str | None = None,
) -> EquityBusinessClassification:
    """Return a conservative valuation-family candidate from a four-digit SIC.

    This is a deterministic first-pass classifier, not a complete business
    understanding engine. It always requires analyst review and deliberately
    returns manual selection for unrecognised or ambiguous SIC codes.
    """
    raw_code = str(sic_code).strip()
    if not raw_code.isdigit() or len(raw_code) > 4:
        raise ValueError("sic_code must contain one to four digits")
    code = raw_code.zfill(4)
    if not issuer_name.strip():
        raise ValueError("issuer_name must not be blank")

    if 6021 <= int(code) <= 6099:
        return _profile(
            issuer_name,
            code,
            sic_description,
            industry_group="Depository and related banking",
            archetype="bank",
            methods=[
                "bank_residual_income",
                "dividend_discount",
                "relative_valuation",
            ],
            confidence="medium",
            rationale=(
                "SIC falls within the depository banking range; enterprise "
                "DCF and industrial EPV should not be the default methods."
            ),
        )

    if int(code) in {6311, 6321, 6331, 6351, 6361, 6399}:
        return _profile(
            issuer_name,
            code,
            sic_description,
            industry_group="Insurance carriers",
            archetype="insurer",
            methods=[
                "insurance_embedded_value",
                "residual_income",
                "relative_valuation",
            ],
            confidence="medium",
            rationale=(
                "SIC identifies an insurance carrier; statutory capital, "
                "reserves and underwriting economics require specialist review."
            ),
        )

    if code == "6798":
        return _profile(
            issuer_name,
            code,
            sic_description,
            industry_group="Real estate investment trusts",
            archetype="reit_candidate",
            methods=["reit_nav_ffo", "property_dcf", "relative_valuation"],
            confidence="medium",
            rationale=(
                "SIC 6798 identifies a REIT candidate; confirm REIT status, "
                "property mix, leverage and FFO/AFFO definitions."
            ),
        )

    if int(code) in {4911, 4922, 4931, 4941}:
        return _profile(
            issuer_name,
            code,
            sic_description,
            industry_group="Electric, gas and water utilities",
            archetype="regulated_utility",
            methods=[
                "regulated_asset_base",
                "dividend_discount",
                "multi_stage_dcf",
            ],
            confidence="medium",
            rationale=(
                "SIC identifies a utility activity; rate-base, regulatory "
                "jurisdiction and allowed-return evidence are required."
            ),
        )

    if int(code) in {1311, 1381, 1382, 1389}:
        return _profile(
            issuer_name,
            code,
            sic_description,
            industry_group="Oil and gas extraction and services",
            archetype="oil_and_gas",
            methods=[
                "commodity_normalized_dcf",
                "asset_nav",
                "relative_valuation",
            ],
            confidence="medium",
            rationale=(
                "SIC identifies an oil-and-gas activity; reserves, production "
                "decline, commodity prices and decommissioning liabilities matter."
            ),
        )

    if code == "2080":
        return _profile(
            issuer_name,
            code,
            sic_description,
            industry_group="Beverages",
            archetype="consumer_staples",
            methods=[
                "greenwald_epv",
                "multi_stage_dcf",
                "asset_reproduction",
                "relative_valuation",
            ],
            confidence="medium",
            rationale=(
                "SIC 2080 identifies beverage manufacturing; brand, bottler "
                "and distribution economics still need company-specific analysis."
            ),
        )

    if 2833 <= int(code) <= 2836:
        return _profile(
            issuer_name,
            code,
            sic_description,
            industry_group="Pharmaceutical preparations and biological products",
            archetype="pharmaceutical",
            methods=["rnpv", "multi_stage_dcf", "sum_of_parts"],
            confidence="medium",
            rationale=(
                "SIC identifies pharmaceutical or biological products; "
                "pipeline probability, patent life and clinical-stage assets "
                "make a simple no-growth EPV unsuitable as the sole method."
            ),
        )

    if code == "7372":
        return _profile(
            issuer_name,
            code,
            sic_description,
            industry_group="Prepackaged software",
            archetype="software",
            methods=[
                "multi_stage_dcf",
                "greenwald_epv",
                "relative_valuation",
            ],
            confidence="medium",
            rationale=(
                "SIC identifies prepackaged software; R&D, stock compensation, "
                "capitalized software and customer retention need review."
            ),
        )

    if 4810 <= int(code) <= 4899:
        return _profile(
            issuer_name,
            code,
            sic_description,
            industry_group="Communications",
            archetype="telecommunications",
            methods=[
                "multi_stage_dcf",
                "dividend_discount",
                "asset_nav",
                "relative_valuation",
            ],
            confidence="low",
            rationale=(
                "SIC indicates a communications business; distinguish "
                "telecommunications infrastructure from media and services."
            ),
        )

    if 1000 <= int(code) <= 1499:
        return _profile(
            issuer_name,
            code,
            sic_description,
            industry_group="Mining and natural resources",
            archetype="mining",
            methods=[
                "commodity_normalized_dcf",
                "asset_nav",
                "relative_valuation",
            ],
            confidence="low",
            rationale=(
                "SIC indicates a natural-resources activity; reserve quality, "
                "commodity cycles and closure liabilities require specialist review."
            ),
        )

    if 6500 <= int(code) <= 6599:
        return _profile(
            issuer_name,
            code,
            sic_description,
            industry_group="Real estate",
            archetype="real_estate",
            methods=["asset_nav", "property_dcf", "relative_valuation"],
            confidence="low",
            rationale=(
                "SIC indicates a real-estate activity; determine whether the "
                "issuer is an operating company, developer, owner or REIT."
            ),
        )

    if 5200 <= int(code) <= 5999:
        return _profile(
            issuer_name,
            code,
            sic_description,
            industry_group="Retail trade",
            archetype="retailer",
            methods=[
                "greenwald_epv",
                "multi_stage_dcf",
                "asset_reproduction",
                "relative_valuation",
            ],
            confidence="low",
            rationale=(
                "SIC indicates retail trade; leases, store economics, "
                "inventory turns and working capital need review."
            ),
        )

    if 5000 <= int(code) <= 5199:
        return _profile(
            issuer_name,
            code,
            sic_description,
            industry_group="Wholesale trade",
            archetype="wholesaler",
            methods=[
                "greenwald_epv",
                "multi_stage_dcf",
                "relative_valuation",
            ],
            confidence="low",
            rationale=(
                "SIC indicates wholesale trade; distribution economics, "
                "customer concentration and working capital need review."
            ),
        )

    if 2000 <= int(code) <= 2099:
        return _profile(
            issuer_name,
            code,
            sic_description,
            industry_group="Food and kindred products",
            archetype="consumer_staples",
            methods=[
                "greenwald_epv",
                "multi_stage_dcf",
                "asset_reproduction",
                "relative_valuation",
            ],
            confidence="low",
            rationale=(
                "SIC indicates food or beverage manufacturing; product mix, "
                "brand ownership and distribution model require review."
            ),
        )

    if 3500 <= int(code) <= 3899:
        return _profile(
            issuer_name,
            code,
            sic_description,
            industry_group="Industrial, computer and electronic equipment",
            archetype="industrial",
            methods=[
                "greenwald_epv",
                "multi_stage_dcf",
                "asset_reproduction",
                "relative_valuation",
            ],
            confidence="low",
            rationale=(
                "SIC indicates equipment manufacturing; cyclicality, "
                "aftermarket economics and R&D intensity need review."
            ),
        )

    if 6000 <= int(code) <= 6999:
        return _profile(
            issuer_name,
            code,
            sic_description,
            industry_group="Financial and real-estate activities",
            archetype="other_financial",
            methods=["manual_method_selection", "relative_valuation"],
            confidence="low",
            rationale=(
                "SIC indicates a financial or real-estate activity not covered "
                "by a specialist rule; select a sector-specific model manually."
            ),
        )

    return _profile(
        issuer_name,
        code,
        sic_description,
        industry_group="Unclassified SIC activity",
        archetype="unknown",
        methods=["manual_method_selection"],
        confidence="low",
        rationale=(
            "No sufficiently specific SIC rule is available; no default "
            "operating-company valuation method is assigned."
        ),
    )


def classify_equity_from_sic(
    sic_code: str | int,
    issuer_name: str,
    *,
    sic_description: str | None = None,
    segment_mix_analysis: GreenwaldSegmentMixAnalysis | None = None,
) -> EquityBusinessClassification:
    """Classify from SIC while attaching, but not adjudicating, segment evidence.

    A supplied segment mix remains a separate sourced analysis. It is exposed
    alongside the SIC-based candidate to support analyst review; segment labels
    or concentration do not silently change the issuer archetype or valuation
    methods.
    """
    classification = _classify_equity_from_sic(
        sic_code,
        issuer_name,
        sic_description=sic_description,
    )
    return classification.model_copy(
        update={"segment_mix_analysis": segment_mix_analysis}
    )
