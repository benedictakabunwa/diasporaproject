"""Pydantic v2 schemas for Project Proposals and Itemised Decimal Quotations."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class QuotationLineItemInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    description: str = Field(min_length=2, max_length=240)
    unit: str = Field(default="lump_sum", min_length=1, max_length=32)
    quantity: str = Field(description="Exact decimal string, e.g. '1.0000' or '250.5000'")
    unit_price: str = Field(description="Exact decimal string in project currency")


class SubmitProposalAndQuotationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    proposed_role: Literal[
        "project_manager",
        "contractor",
        "property_lawyer",
        "land_surveyor",
        "architect",
        "engineer",
        "quantity_surveyor",
        "independent_inspector",
    ]
    executive_summary: str = Field(min_length=10, max_length=240)
    approach_and_deliverables: str = Field(min_length=20, max_length=5000)
    estimated_duration_days: int = Field(ge=1, le=3650)
    currency_code: str = Field(min_length=3, max_length=3)
    tax_amount: str = Field(default="0.0000")
    validity_days: int = Field(default=30, ge=7, le=180)
    line_items: list[QuotationLineItemInput] = Field(min_length=1)


class InvestorProposalDecisionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    decision: Literal["accepted", "rejected"]
    decision_notes: str = Field(min_length=3, max_length=2000)


class QuotationLineItemDto(BaseModel):
    description: str
    unit: str
    quantity: str
    unit_price: str
    line_total: str


class QuotationDto(BaseModel):
    quotation_id: str
    reference_number: str
    subtotal_amount: str
    tax_amount: str
    total_amount: str
    currency_code: str
    validity_days: int
    line_items: list[QuotationLineItemDto]


class ProjectProposalDto(BaseModel):
    proposal_id: str
    project_id: str
    professional_profile_id: str
    submitted_by_user_id: str
    proposed_role: str
    executive_summary: str
    approach_and_deliverables: str
    estimated_duration_days: int
    total_quoted_amount: str
    currency_code: str
    status: str
    investor_decision_notes: str | None
    decided_at: str | None
    created_at: str
    quotation: QuotationDto | None
