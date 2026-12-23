"""Build an auditable, criterion-level Greenwald assessment."""

from datetime import datetime, timezone
from decimal import Decimal

from quantmind.knowledge._base import SourceRef
from quantmind.knowledge.greenwald import (
    GreenwaldAssessment,
    GreenwaldDerivedValue,
    GreenwaldEvidenceReference,
    GreenwaldExternalRequirement,
)


def main() -> None:
    """Create an assessment without blending evidence and assumptions."""
    assessment = GreenwaldAssessment(
        as_of=datetime.now(timezone.utc),
        source=SourceRef(
            kind="manual", uri="research://illustrative-greenwald-review"
        ),
        company="Illustrative Manufacturing Co",
        criterion="earnings_power",
        status="incomplete",
        summary=(
            "Reported operating earnings provide a starting point, but "
            "sustainable earnings are not established."
        ),
        evidence=[
            GreenwaldEvidenceReference(
                evidence_id="sec:fy2025:operating-income",
                relationship="supports",
                interpretation="Reported operating income from the annual filing.",
            )
        ],
        derived_values=[
            GreenwaldDerivedValue(
                name="Reported operating income",
                value=Decimal("30"),
                unit="USD millions",
                formula="SEC-reported operating income",
                input_evidence_ids=["sec:fy2025:operating-income"],
                period="FY2025",
            )
        ],
        external_requirements=[
            GreenwaldExternalRequirement(
                description="Estimate maintenance capital expenditure.",
                reason=(
                    "The filing reports total capital expenditure but does "
                    "not reliably separate maintenance from growth."
                ),
            )
        ],
        limitations=[
            "This example does not estimate normalized earnings or intrinsic value."
        ],
    )
    print(assessment.model_dump_json(indent=2))


if __name__ == "__main__":
    main()
