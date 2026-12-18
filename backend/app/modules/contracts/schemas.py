"""Pydantic v2 schemas for Project Budgets and Versioned Contracts."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


class AddBudgetItemRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    cost_category: str = Field(min_length=2, max_length=120)
    description: str = Field(min_length=3, max_length=255)
    allocated_amount: str = Field(description="Exact decimal string in project currency")


class BudgetItemDto(BaseModel):
    item_id: str
    proposal_id: str | None
    cost_category: str
    description: str
    allocated_amount: str
    committed_amount: str
    disbursed_amount: str
    currency_code: str


class ProjectBudgetDetailDto(BaseModel):
    budget_id: str
    project_id: str
    currency_code: str
    baseline_ceiling_amount: str
    total_allocated_amount: str
    total_committed_amount: str
    total_disbursed_amount: str
    remaining_uncommitted_ceiling: str
    status: str
    approved_at: str | None
    items: list[BudgetItemDto]


class CreateContractRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    proposal_id: str | None = None
    professional_user_id: str
    title: str = Field(min_length=5, max_length=180)
    contract_value: str = Field(description="Exact decimal string in project currency")
    currency_code: str = Field(min_length=3, max_length=3)
    scope_and_deliverables: str = Field(min_length=20, max_length=8000)
    payment_terms_summary: str = Field(min_length=10, max_length=4000)
    document_vault_reference: str | None = Field(default=None, max_length=160)


class AmendContractVersionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    scope_and_deliverables: str = Field(min_length=20, max_length=8000)
    payment_terms_summary: str = Field(min_length=10, max_length=4000)
    document_vault_reference: str | None = Field(default=None, max_length=160)


class ContractVersionDto(BaseModel):
    version_number: int
    scope_and_deliverables: str
    payment_terms_summary: str
    document_vault_reference: str | None
    professional_signed_at: str | None
    investor_signed_at: str | None
    created_at: str


class ContractDetailDto(BaseModel):
    contract_id: str
    project_id: str
    proposal_id: str | None
    professional_user_id: str
    contract_number: str
    title: str
    contract_value: str
    currency_code: str
    current_version_number: int
    status: str
    professional_accepted_at: str | None
    investor_approved_at: str | None
    versions: list[ContractVersionDto]
