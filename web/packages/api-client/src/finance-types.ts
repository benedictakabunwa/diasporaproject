/**
 * Typed Phase 5 DTOs for Double-Entry Accounting Ledger, Project Financial Summaries,
 * 8-Stage Milestone Payment Instructions, Receipts, Invoices, and Reconciliations.
 */

export interface ProjectFinancialSummaryDto {
  project_id: string;
  project_code: string;
  currency_code: string;
  payment_provider_mode: string;
  live_payments_enabled: boolean;
  is_sandbox_environment: boolean;
  baseline_budget_amount: string;
  committed_budget_amount: string;
  disbursed_budget_amount: string;
  partner_custody_balance: string;
  unreserved_funding_equity: string;
  authorized_milestone_payable: string;
  is_accounting_equation_balanced: boolean;
}

export interface LedgerTransactionItemDto {
  transaction_id: string;
  project_id: string;
  idempotency_key: string;
  transaction_type: string;
  reference_type: string;
  reference_id: string;
  reverses_transaction_id: string | null;
  currency_code: string;
  description: string;
  is_sandbox: boolean;
  created_at: string;
  entries: {
    entry_id: string;
    account_code: string;
    account_type: string;
    entry_side: "DEBIT" | "CREDIT";
    amount: string;
    currency_code: string;
  }[];
}

export interface PaymentInstructionItemDto {
  instruction_id: string;
  project_id: string;
  milestone_id: string;
  beneficiary_user_id: string;
  authorized_by_user_id: string;
  instruction_number: string;
  amount: string;
  currency_code: string;
  provider_name: string;
  partner_reference: string | null;
  is_sandbox: boolean;
  status: string;
  submitted_to_partner_at: string | null;
  confirmed_at: string | null;
  reconciled_at: string | null;
  reversed_at: string | null;
  failure_or_reversal_reason: string | null;
  created_at: string;
}

export interface ReceiptItemDto {
  receipt_id: string;
  project_id: string;
  payment_instruction_id: string;
  receipt_number: string;
  amount: string;
  currency_code: string;
  partner_reference: string;
  is_sandbox: boolean;
  issued_at: string;
}

export interface ReconciliationItemDto {
  reconciliation_id: string;
  project_id: string;
  payment_instruction_id: string;
  statement_reference: string;
  statement_amount: string;
  ledger_amount: string;
  variance_amount: string;
  currency_code: string;
  status: string;
  notes: string;
  is_sandbox: boolean;
  reconciled_at: string;
}

export interface AdminFinancialGovernanceReportDto {
  live_payments_enabled: boolean;
  payment_provider_mode: string;
  total_ledger_transactions: number;
  total_payment_instructions: number;
  open_reconciliation_exceptions: number;
  confirmed_payout_totals_by_currency: Record<string, string>;
}
