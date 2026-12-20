import 'package:dph_investor_mobile/features/communication/communication_controller.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  test('MobileCommunicationController tracks messages, notifications, and payout-hold disputes', () {
    final ctrl = MobileCommunicationController();
    expect(ctrl.state.unreadNotificationCount, 1);
    expect(ctrl.state.hasActivePayoutHold, isFalse);

    ctrl.sendProjectMessage(
      projectId: 'proj_1',
      body: 'Please share updated rebar test certificates.',
    );
    expect(ctrl.state.messages.length, 1);

    final dsp = ctrl.openDispute(
      category: 'quality_defect',
      severity: 'high',
      title: 'Reinforcement spacing mismatch on column C4',
      description: 'Site inspection photo shows 200mm spacing instead of 150mm specified.',
      holdProjectPayouts: true,
    );
    expect(dsp.disputeNumber, 'DSP-NG-0001');
    expect(ctrl.state.hasActivePayoutHold, isTrue);
    expect(ctrl.state.unreadNotificationCount, 2);

    ctrl.markAllNotificationsRead();
    expect(ctrl.state.unreadNotificationCount, 0);
  });
}
