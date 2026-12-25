"""quantmind.knowledge — data standard for extracted financial knowledge.

The standard defines three shapes that share `BaseKnowledge`:

- `FlattenKnowledge` — atomic cards (`News`, `Earnings`, `Factor`, `Thesis`).
- `TreeKnowledge` — conventional hierarchical knowledge artifacts.
- `GraphKnowledge` — cross-item edges (placeholder, not implemented).

Every concrete subclass is frozen Pydantic v2 with ``extra="forbid"``,
suitable for ``Agent(output_type=...)`` and round-tripping through JSON.
Paper sources and artifacts are separate immutable models. Search projection
text and vectors remain rebuildable library-owned data.
"""

from quantmind.knowledge._base import (
    ArtifactMeta,
    BaseKnowledge,
    Citation,
    ExtractionRef,
    SourceRef,
)
from quantmind.knowledge._flatten import FlattenKnowledge
from quantmind.knowledge._graph import GraphKnowledge
from quantmind.knowledge._tree import (
    StructureTree,
    StructureTreeValidationError,
    TreeKnowledge,
    TreeNode,
)
from quantmind.knowledge.earnings import Earnings
from quantmind.knowledge.equity_classification import (
    EquityBusinessClassification,
    classify_equity_from_sic,
)
from quantmind.knowledge.factor import Factor
from quantmind.knowledge.greenwald import (
    AssetValuation,
    AssetValueLine,
    EarningsAdjustment,
    EarningsPowerValuation,
    GreenwaldAccountingAdjustment,
    GreenwaldAccountingNormalization,
    GreenwaldAnalystAssumption,
    GreenwaldAssessment,
    GreenwaldDerivedValue,
    GreenwaldEvidenceReference,
    GreenwaldExternalRequirement,
    GreenwaldNormalizedMetric,
)
from quantmind.knowledge.greenwald_asset_valuation import (
    GreenwaldAssetValueBridge,
    GreenwaldAssetValueInput,
    build_greenwald_asset_value_bridge,
)
from quantmind.knowledge.greenwald_case_bundle import (
    GreenwaldCaseBundleArchive,
    GreenwaldCaseBundleArtifact,
    export_greenwald_case_bundle,
    load_greenwald_case_bundle,
    load_greenwald_case_bundle_archive,
)
from quantmind.knowledge.greenwald_case_report import (
    render_greenwald_case_report,
)
from quantmind.knowledge.greenwald_evidence_comparison import (
    GreenwaldEvidenceComparison,
    GreenwaldEvidenceObservation,
    compare_greenwald_evidence,
)
from quantmind.knowledge.greenwald_evidence_review import (
    GreenwaldEvidenceReview,
    build_greenwald_evidence_review,
)
from quantmind.knowledge.greenwald_franchise_value import (
    GreenwaldFranchiseValueAnalysis,
    build_greenwald_franchise_value_analysis,
)
from quantmind.knowledge.greenwald_margin_of_safety import (
    GreenwaldMarginOfSafetyAnalysis,
    GreenwaldMarketPriceObservation,
    build_greenwald_margin_of_safety_analysis,
)
from quantmind.knowledge.greenwald_research_case import (
    GreenwaldCaseArtifactReference,
    GreenwaldCaseIssue,
    GreenwaldCaseMarketObservation,
    GreenwaldCaseSourceFamily,
    GreenwaldResearchCase,
)
from quantmind.knowledge.greenwald_reverse_valuation import (
    GreenwaldReverseValuationResult,
    build_greenwald_reverse_valuation,
)
from quantmind.knowledge.greenwald_scenarios import (
    GreenwaldValuationScenario,
    GreenwaldValuationScenarioResult,
    build_greenwald_valuation_scenarios,
)
from quantmind.knowledge.greenwald_segment_mix import (
    GreenwaldSegmentMixAnalysis,
    build_greenwald_segment_mix_analysis,
)
from quantmind.knowledge.greenwald_validation import (
    GreenwaldCriterionValidation,
    GreenwaldValidationReport,
    build_greenwald_validation_report,
)
from quantmind.knowledge.greenwald_valuation import (
    GreenwaldEarningsPowerBridge,
    build_greenwald_earnings_power_bridge,
)
from quantmind.knowledge.greenwald_value_creation import (
    GreenwaldValueCreationAnalysis,
    build_greenwald_value_creation_analysis,
)
from quantmind.knowledge.news import News
from quantmind.knowledge.paper import (
    ArtifactLocator,
    LegacyPaper,
    PaperArtifact,
    PaperArtifactKind,
    PaperAssetInput,
    PaperAssetRef,
    PaperBoundingBox,
    PaperChunk,
    PaperChunkingConfig,
    PaperChunkInput,
    PaperChunkSet,
    PaperCitation,
    PaperCitationDraft,
    PaperCitationValidationError,
    PaperGlobalSummary,
    PaperPageInput,
    PaperParsedBlock,
    PaperParsedManifest,
    PaperParsedPage,
    PaperSemanticResult,
    PaperSourceFacts,
    PaperSourceRevision,
    PaperSourceSpan,
    PaperStructureNodeDraft,
    PaperStructureProducer,
    PaperStructureTree,
    PaperStructureTreeDraft,
    PaperSummaryProducer,
    ResolvedPaperArtifact,
)
from quantmind.knowledge.thesis import Thesis

__all__ = [
    # Base
    "ArtifactMeta",
    "BaseKnowledge",
    "Citation",
    "ExtractionRef",
    "SourceRef",
    # Shapes
    "FlattenKnowledge",
    "GraphKnowledge",
    "StructureTree",
    "StructureTreeValidationError",
    "TreeKnowledge",
    "TreeNode",
    # Concrete
    "Earnings",
    "EquityBusinessClassification",
    "classify_equity_from_sic",
    "Factor",
    "AssetValuation",
    "AssetValueLine",
    "EarningsAdjustment",
    "EarningsPowerValuation",
    "GreenwaldAnalystAssumption",
    "GreenwaldAssessment",
    "GreenwaldAccountingAdjustment",
    "GreenwaldAccountingNormalization",
    "GreenwaldNormalizedMetric",
    "GreenwaldDerivedValue",
    "GreenwaldEvidenceReference",
    "GreenwaldExternalRequirement",
    "GreenwaldMarginOfSafetyAnalysis",
    "GreenwaldMarketPriceObservation",
    "build_greenwald_margin_of_safety_analysis",
    "GreenwaldReverseValuationResult",
    "build_greenwald_reverse_valuation",
    "GreenwaldSegmentMixAnalysis",
    "build_greenwald_segment_mix_analysis",
    "GreenwaldValuationScenario",
    "GreenwaldValuationScenarioResult",
    "build_greenwald_valuation_scenarios",
    "GreenwaldValueCreationAnalysis",
    "build_greenwald_value_creation_analysis",
    "GreenwaldCriterionValidation",
    "GreenwaldValidationReport",
    "build_greenwald_validation_report",
    "GreenwaldCaseArtifactReference",
    "GreenwaldCaseIssue",
    "GreenwaldCaseMarketObservation",
    "GreenwaldCaseSourceFamily",
    "GreenwaldResearchCase",
    "GreenwaldCaseBundleArchive",
    "GreenwaldCaseBundleArtifact",
    "export_greenwald_case_bundle",
    "load_greenwald_case_bundle",
    "load_greenwald_case_bundle_archive",
    "render_greenwald_case_report",
    "GreenwaldAssetValueBridge",
    "GreenwaldAssetValueInput",
    "build_greenwald_asset_value_bridge",
    "News",
    "ArtifactLocator",
    "LegacyPaper",
    "PaperArtifact",
    "PaperArtifactKind",
    "PaperAssetInput",
    "PaperAssetRef",
    "PaperBoundingBox",
    "PaperChunk",
    "PaperChunkInput",
    "PaperChunkingConfig",
    "PaperChunkSet",
    "PaperCitation",
    "PaperCitationDraft",
    "PaperCitationValidationError",
    "PaperSemanticResult",
    "PaperGlobalSummary",
    "PaperPageInput",
    "PaperParsedBlock",
    "PaperParsedManifest",
    "PaperParsedPage",
    "PaperSourceFacts",
    "PaperSourceRevision",
    "PaperSourceSpan",
    "PaperStructureNodeDraft",
    "PaperStructureProducer",
    "PaperStructureTree",
    "PaperStructureTreeDraft",
    "PaperSummaryProducer",
    "ResolvedPaperArtifact",
    "Thesis",
]
