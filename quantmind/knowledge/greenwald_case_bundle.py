"""Portable, integrity-checked export and replay for Greenwald case manifests."""

from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, model_validator

from quantmind.knowledge.greenwald_research_case import GreenwaldResearchCase


class GreenwaldCaseBundleArchive(BaseModel):
    """Versioned portable envelope for one immutable Greenwald case manifest."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    bundle_format_version: Literal["1.0"] = "1.0"
    case_sha256: str
    case: GreenwaldResearchCase

    @model_validator(mode="after")
    def validate_case_hash(self) -> "GreenwaldCaseBundleArchive":
        if self.case_sha256 != self.case.content_sha256:
            raise ValueError(
                "case_sha256 does not match canonical case content"
            )
        return self

    def canonical_json(self) -> str:
        """Return deterministic archive JSON with no volatile export metadata."""
        return json.dumps(
            self.model_dump(mode="json"),
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
            allow_nan=False,
        )


def export_greenwald_case_bundle(
    case: GreenwaldResearchCase,
    destination: str | Path,
) -> GreenwaldCaseBundleArchive:
    """Atomically export a case manifest and its independently verifiable hash.

    Raw SEC files are deliberately not copied into this archive. The case
    manifest retains immutable source-snapshot, source-manifest and artifact
    hashes/locators so the referenced source archive remains authoritative.
    """
    archive = GreenwaldCaseBundleArchive(
        case_sha256=case.content_sha256,
        case=case,
    )
    target = Path(destination)
    target.parent.mkdir(parents=True, exist_ok=True)
    temporary_path: str | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            newline="",
            dir=target.parent,
            prefix=f".{target.name}.",
            suffix=".tmp",
            delete=False,
        ) as temporary:
            temporary_path = temporary.name
            temporary.write(archive.canonical_json())
            temporary.flush()
            os.fsync(temporary.fileno())
        os.replace(temporary_path, target)
        temporary_path = None
    finally:
        if temporary_path is not None:
            try:
                os.unlink(temporary_path)
            except FileNotFoundError:
                pass
    return archive


def load_greenwald_case_bundle(
    source: str | Path,
    *,
    expected_case_sha256: str | None = None,
) -> GreenwaldResearchCase:
    """Load and verify an exported case before returning it for replay.

    Non-canonical JSON is rejected rather than silently normalized. The
    archive format version and embedded case hash are validated by the
    envelope model; callers may additionally pin the expected case hash.
    """
    payload = Path(source).read_text(encoding="utf-8")
    archive = GreenwaldCaseBundleArchive.model_validate_json(payload)
    if archive.canonical_json() != payload:
        raise ValueError("case bundle JSON is not in canonical form")
    if (
        expected_case_sha256 is not None
        and archive.case_sha256 != expected_case_sha256
    ):
        raise ValueError("case bundle hash does not match expected SHA-256")
    return archive.case
