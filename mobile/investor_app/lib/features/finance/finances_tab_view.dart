import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import '../../core/theme/dph_colors.dart';
import '../../core/widgets/dph_primitives.dart';
import 'finance_controller.dart';

class InvestorFinancesTabView extends ConsumerWidget {
  const InvestorFinancesTabView({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final fin = ref.watch(mobileFinanceProvider);

    return ListView(
      padding: const EdgeInsets.all(16),
      children: <Widget>[
        Container(
          padding: const EdgeInsets.all(14),
          decoration: BoxDecoration(
            color: DphColors.gold100,
            borderRadius: BorderRadius.circular(10),
            border: Border.all(color: DphColors.gold500),
          ),
          child: Text(
            'NON-CUSTODIAL SANDBOX LEDGER (Live Payments: ${fin.livePaymentsEnabled ? "ON" : "DISABLED"}) • Accounting Equation Balanced: ${fin.isAccountingEquationBalanced ? "YES" : "NO"}',
            style: const TextStyle(
              fontSize: 11.5,
              fontWeight: FontWeight.w700,
              color: DphColors.navy900,
              height: 1.35,
            ),
          ),
        ),
        const SizedBox(height: 14),
        DphKpiCard(
          label: 'Partner Custody Mirror Balance',
          value: fin.partnerCustodyBalance.format(),
          caption: 'Funds confirmed at licensed partner bank',
        ),
        const SizedBox(height: 10),
        DphKpiCard(
          label: 'Unreserved Funding Pool',
          value: fin.unreservedFundingPool.format(),
          caption: 'Available for inspected milestone payouts',
        ),
        const SizedBox(height: 10),
        DphKpiCard(
          label: 'Authorized Milestone Payable',
          value: fin.authorizedMilestonePayable.format(),
          caption: 'Reserved pending partner settlement webhook',
        ),
        const SizedBox(height: 16),
        const Text(
          'Immutable Double-Entry Transaction History',
          style: TextStyle(
            fontSize: 16,
            fontWeight: FontWeight.w700,
            color: DphColors.navy900,
          ),
        ),
        const SizedBox(height: 10),
        if (fin.transactions.isEmpty)
          const DphEmptyStateCard(
            title: 'No Financial Postings Recorded Yet',
            description:
                'Sandbox partner funding confirmations, idempotent milestone payment instructions, and verified bank settlement receipts appear here.',
          )
        else
          ...fin.transactions.map(
            (tx) => Padding(
              padding: const EdgeInsets.only(bottom: 8),
              child: Card(
                child: ListTile(
                  title: Text(
                    tx.description,
                    style: const TextStyle(
                      fontSize: 13,
                      fontWeight: FontWeight.w700,
                      color: DphColors.navy900,
                    ),
                  ),
                  subtitle: Text(
                    'DR ${tx.debitAccount} / CR ${tx.creditAccount}',
                    style: const TextStyle(fontSize: 11.5, color: DphColors.mutedText),
                  ),
                  trailing: Text(
                    tx.amount.format(),
                    style: const TextStyle(
                      fontWeight: FontWeight.w700,
                      color: DphColors.navy900,
                    ),
                  ),
                ),
              ),
            ),
          ),
      ],
    );
  }
}
