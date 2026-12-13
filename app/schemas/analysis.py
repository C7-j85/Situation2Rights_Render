"""Structured schemas shared by the agents, API and report."""
from __future__ import annotations

from typing import Literal, Optional

from ._compat import BaseModel, Field

Classification = Literal["applicable", "conditionally_applicable", "not_applicable", "insufficient_information"]


class DateFact(BaseModel):
    label: str
    value: str                      # ISO date if known, otherwise the user's wording


class MissingFact(BaseModel):
    key: str                        # stable id, e.g. "written_appointment_letter"
    question: str                   # plain-language question for the citizen
    answer_type: Literal["yes_no", "text", "date", "choice"] = "text"
    options: list[str] = Field(default_factory=list)
    essential: bool = True


class SituationFacts(BaseModel):
    summary: str = ""
    incident_nature: str = ""
    parties: list[str] = Field(default_factory=list)
    organisation_type: Literal["public", "private", "unknown"] = "unknown"
    dates: list[DateFact] = Field(default_factory=list)
    location: str = ""
    state: str = ""
    actions_taken: list[str] = Field(default_factory=list)
    documents_received: list[str] = Field(default_factory=list)
    domain_tags: list[str] = Field(default_factory=list)       # e.g. ["public employment", "education"]
    missing_facts: list[MissingFact] = Field(default_factory=list)
    assumptions: list[str] = Field(default_factory=list)       # AI inferences - kept apart from user facts


class RightsItem(BaseModel):
    evidence_id: str
    classification: Classification
    reasoning: str
    conditions: list[str] = Field(default_factory=list)
    exceptions: list[str] = Field(default_factory=list)
    missing_facts: list[str] = Field(default_factory=list)
    supporting_quote: str = ""      # must be a verbatim substring of the evidence text
    plain_explanation: str = ""


class RightsResult(BaseModel):
    items: list[RightsItem] = Field(default_factory=list)


class CounterPoint(BaseModel):
    evidence_id: str
    kind: Literal["exception", "restriction", "condition", "territorial", "actor_type", "alternative_reading", "other"] = "other"
    argument: str


class CounterResult(BaseModel):
    points: list[CounterPoint] = Field(default_factory=list)


class RemedyGuess(BaseModel):
    remedy_id: str                  # must be one of the catalogue ids
    trigger_event: str = ""
    trigger_date: str = ""          # ISO date or ""
    reason: str = ""


class RemedyResult(BaseModel):
    remedies: list[RemedyGuess] = Field(default_factory=list)


class ActionItem(BaseModel):
    text: str
    basis: Literal["statutory", "practical"] = "practical"
    evidence_ids: list[str] = Field(default_factory=list)


class ActionPlan(BaseModel):
    next_steps: list[ActionItem] = Field(default_factory=list)
    documents_to_preserve: list[ActionItem] = Field(default_factory=list)
    authorities: list[ActionItem] = Field(default_factory=list)
    deadlines_to_verify: list[ActionItem] = Field(default_factory=list)
    precautions: list[ActionItem] = Field(default_factory=list)
    avoid_without_advice: list[ActionItem] = Field(default_factory=list)
    seek_legal_help_when: list[str] = Field(default_factory=list)
