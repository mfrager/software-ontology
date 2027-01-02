"""Pydantic DTOs for structured design analysis extraction.

Agno returns these models with ``output_schema=DesignAnalysisExtraction``. The
models only describe candidates; they never contain Turtle or RDF mutations.
"""
from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class CandidateBase(BaseModel):
    model_config = ConfigDict(extra="forbid")

    ref: str = Field(description="Local reference string, unique inside the result.")
    name: str = Field(description="Short readable name.")
    description: str = Field(default="", description="Proposed content.")
    rationale: str | None = Field(default=None, description="Why the analyst proposed it.")
    scopePath: str | None = Field(default=None, description="Optional target path inside the selected scope.")
    confidence: float | None = Field(default=None, ge=0, le=1, description="Confidence from 0 to 1.")
    assumptions: list[str] | None = Field(default=None, description="Assumptions behind the candidate.")
    openQuestions: list[str] | None = Field(default=None, description="Open questions for reviewers.")
    evidence: list[str] | None = Field(default=None, description="Quoted statements or packet references.")
    references: list[str] | None = Field(
        default=None,
        description="Candidate ref values or known project ULIDs/paths.",
    )


class RequirementCandidate(CandidateBase):
    priority: str | None = Field(default=None, description="Requirement priority.")
    mandatory: bool | None = Field(default=None, description="True when the requirement is mandatory.")
    acceptanceCriteria: list[str] | None = Field(
        default=None, description="Acceptance criteria statements."
    )
    derivedFromInputId: str | None = Field(
        default=None, description="Known requirement input ULID that supports this candidate."
    )


class DesignElementCandidate(CandidateBase):
    kind: str | None = Field(
        default=None,
        description="component, interface, rule, data concept, or other.",
    )
    owner: str | None = Field(default=None, description="Responsible owner or role.")
    children: list[str] | None = Field(
        default=None, description="Candidate refs of child design elements."
    )


class LayoutCandidate(CandidateBase):
    layoutType: str | None = Field(
        default=None,
        description="grid, flex, stack, split, sidebar, master-detail, or responsive.",
    )
    regions: list[str] | None = Field(default=None, description="Named layout regions.")
    breakpoints: list[str] | None = Field(default=None, description="Responsive breakpoints.")
    constraints: list[str] | None = Field(default=None, description="Layout constraints.")


class ThemeCandidate(CandidateBase):
    palette: str | None = Field(default=None, description="Proposed color palette.")
    typography: str | None = Field(default=None, description="Proposed typography.")
    spacing: str | None = Field(default=None, description="Proposed spacing scale.")
    density: str | None = Field(default=None, description="Proposed UI density.")
    motion: str | None = Field(default=None, description="Proposed motion policy.")
    tokenValues: list[str] | None = Field(
        default=None, description="Proposed design token values."
    )


class SoftwarePlatformCandidate(CandidateBase):
    technologyType: str | None = Field(
        default=None,
        description="runtime, framework, library, operating system, database, protocol, platform, or toolchain.",
    )
    version: str | None = Field(default=None, description="Technology version.")
    role: str | None = Field(default=None, description="Role in the platform.")
    constraints: list[str] | None = Field(default=None, description="Software constraints.")


class HardwarePlatformCandidate(CandidateBase):
    hardwareType: str | None = Field(
        default=None,
        description="system, CPU, memory, storage, GPU, network, or other.",
    )
    quantity: int | None = Field(default=None, ge=0, description="Non-negative quantity.")
    specifications: Any = Field(
        default=None,
        description="Specification text, string list, or string-to-string mapping.",
    )
    constraints: list[str] | None = Field(default=None, description="Hardware constraints.")


class DesignAnalysisExtraction(BaseModel):
    model_config = ConfigDict(extra="forbid")

    requirements: list[RequirementCandidate] = Field(default_factory=list)
    designElements: list[DesignElementCandidate] = Field(default_factory=list)
    layouts: list[LayoutCandidate] = Field(default_factory=list)
    themes: list[ThemeCandidate] = Field(default_factory=list)
    softwarePlatforms: list[SoftwarePlatformCandidate] = Field(default_factory=list)
    hardwarePlatforms: list[HardwarePlatformCandidate] = Field(default_factory=list)


__all__ = [
    "CandidateBase",
    "DesignAnalysisExtraction",
    "DesignElementCandidate",
    "HardwarePlatformCandidate",
    "LayoutCandidate",
    "RequirementCandidate",
    "SoftwarePlatformCandidate",
    "ThemeCandidate",
]
