import 'package:dph_investor_mobile/features/finance/finance_controller.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  test('MobileFinanceController preserves double-entry accounting equation without floats', () {
    final ctrl = MobileFinanceController();
    expect(ctrl.state.livePaymentsEnabled, isFalse);

    ctrl.recordSandboxPartnerFunding(
      decimalAmount: '40000000.0000',
      partnerReference: 'SBX-DEP-001',
    );
    expect(ctrl.state.partnerCustodyBalance.format(), '₦40,000,000.00');
    expect(ctrl.state.isAccountingEquationBalanced, isTrue);

    ctrl.authorizeMilestonePayable(
      decimalAmount: '15500000.0000',
      instructionNumber: 'PAY-NG-001',
    );
    expect(ctrl.state.unreservedFundingPool.format(), '₦24,500,000.00');
    expect(ctrl.state.authorizedMilestonePayable.format(), '₦15,500,000.00');
    expect(ctrl.state.isAccountingEquationBalanced, isTrue);

    // Over-authorizing beyond confirmed funding throws StateError
    expect(
      () => ctrl.authorizeMilestonePayable(
        decimalAmount: '30000000.0000',
        instructionNumber: 'PAY-NG-OVER',
      ),
      throwsStateError,
    );
  });
}
