import 'package:flutter_riverpod/flutter_riverpod.dart';
import '../../core/utils/decimal_money.dart';

class MobileLedgerEntry {
  const MobileLedgerEntry({
    required this.id,
    required this.description,
    required this.debitAccount,
    required this.creditAccount,
    required this.amount,
    required this.isSandbox,
  });

  final String id;
  final String description;
  final String debitAccount;
  final String creditAccount;
  final DecimalMoney amount;
  final bool isSandbox;
}

class MobileFinanceState {
  MobileFinanceState({
    required this.currencyCode,
    DecimalMoney? partnerCustodyBalance,
    DecimalMoney? unreservedFundingPool,
    DecimalMoney? authorizedMilestonePayable,
    this.transactions = const <MobileLedgerEntry>[],
    this.livePaymentsEnabled = false,
  })  : partnerCustodyBalance =
            partnerCustodyBalance ?? DecimalMoney.parse('0.0000', currencyCode),
        unreservedFundingPool =
            unreservedFundingPool ?? DecimalMoney.parse('0.0000', currencyCode),
        authorizedMilestonePayable =
            authorizedMilestonePayable ?? DecimalMoney.parse('0.0000', currencyCode);

  final String currencyCode;
  final DecimalMoney partnerCustodyBalance;
  final DecimalMoney unreservedFundingPool;
  final DecimalMoney authorizedMilestonePayable;
  final List<MobileLedgerEntry> transactions;
  final bool livePaymentsEnabled;

  bool get isAccountingEquationBalanced =>
      partnerCustodyBalance.scaledUnits ==
      (unreservedFundingPool + authorizedMilestonePayable).scaledUnits;
}

class MobileFinanceController extends StateNotifier<MobileFinanceState> {
  MobileFinanceController() : super(MobileFinanceState(currencyCode: 'NGN'));

  void recordSandboxPartnerFunding({
    required String decimalAmount,
    required String partnerReference,
  }) {
    final amt = DecimalMoney.parse(decimalAmount, state.currencyCode);
    final tx = MobileLedgerEntry(
      id: 'tx_${DateTime.now().microsecondsSinceEpoch}',
      description: '[SANDBOX] Partner funding confirmed ($partnerReference)',
      debitAccount: 'partner_custody_mirror',
      creditAccount: 'project_funding_equity',
      amount: amt,
      isSandbox: true,
    );
    state = MobileFinanceState(
      currencyCode: state.currencyCode,
      partnerCustodyBalance: state.partnerCustodyBalance + amt,
      unreservedFundingPool: state.unreservedFundingPool + amt,
      authorizedMilestonePayable: state.authorizedMilestonePayable,
      transactions: <MobileLedgerEntry>[tx, ...state.transactions],
      livePaymentsEnabled: false,
    );
  }

  void authorizeMilestonePayable({
    required String decimalAmount,
    required String instructionNumber,
  }) {
    final amt = DecimalMoney.parse(decimalAmount, state.currencyCode);
    if (state.unreservedFundingPool.scaledUnits < amt.scaledUnits) {
      throw StateError('Insufficient confirmed partner funding for milestone authorization.');
    }
    final negAmt = DecimalMoney.parse('-${decimalAmount.trim()}', state.currencyCode);
    final tx = MobileLedgerEntry(
      id: 'tx_${DateTime.now().microsecondsSinceEpoch}',
      description: '[SANDBOX] Authorized milestone instruction $instructionNumber',
      debitAccount: 'project_funding_equity',
      creditAccount: 'milestone_payable_authorized',
      amount: amt,
      isSandbox: true,
    );
    state = MobileFinanceState(
      currencyCode: state.currencyCode,
      partnerCustodyBalance: state.partnerCustodyBalance,
      unreservedFundingPool: state.unreservedFundingPool + negAmt,
      authorizedMilestonePayable: state.authorizedMilestonePayable + amt,
      transactions: <MobileLedgerEntry>[tx, ...state.transactions],
      livePaymentsEnabled: false,
    );
  }
}

final mobileFinanceProvider =
    StateNotifierProvider<MobileFinanceController, MobileFinanceState>(
  (ref) => MobileFinanceController(),
);
