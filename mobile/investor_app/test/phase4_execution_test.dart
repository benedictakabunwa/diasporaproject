import 'package:dph_investor_mobile/core/utils/decimal_money.dart';
import 'package:dph_investor_mobile/features/execution/execution_controller.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  test('MobileExecutionController blocks milestone approval prior to independent inspection', () {
    final ctrl = MobileExecutionController();
    ctrl.setMilestones(<MobileMilestoneItem>[
      MobileMilestoneItem(
        id: 'ms_1',
        sequenceNumber: 1,
        title: 'Raft Foundation Slab',
        amount: DecimalMoney.parse('18500000.00', 'NGN'),
        status: 'work_submitted',
        requiresIndependentInspection: true,
      ),
    ]);

    expect(() => ctrl.approveInspectedMilestone('ms_1'), throwsStateError);

    // Once independent inspection approves, Investor approval succeeds
    ctrl.setMilestones(<MobileMilestoneItem>[
      ctrl.state.first.copyWith(status: 'inspection_approved'),
    ]);
    ctrl.approveInspectedMilestone('ms_1');
    expect(ctrl.state.first.status, 'investor_approved');
  });
}
