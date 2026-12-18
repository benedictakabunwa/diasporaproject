import 'package:flutter_riverpod/flutter_riverpod.dart';
import '../../core/utils/decimal_money.dart';

class MobileMilestoneItem {
  const MobileMilestoneItem({
    required this.id,
    required this.sequenceNumber,
    required this.title,
    required this.amount,
    required this.status,
    required this.requiresIndependentInspection,
  });

  final String id;
  final int sequenceNumber;
  final String title;
  final DecimalMoney amount;
  final String status;
  final bool requiresIndependentInspection;

  bool get canInvestorApprove =>
      requiresIndependentInspection ? status == 'inspection_approved' : status == 'work_submitted';

  MobileMilestoneItem copyWith({String? status}) {
    return MobileMilestoneItem(
      id: id,
      sequenceNumber: sequenceNumber,
      title: title,
      amount: amount,
      status: status ?? this.status,
      requiresIndependentInspection: requiresIndependentInspection,
    );
  }
}

class MobileExecutionController extends StateNotifier<List<MobileMilestoneItem>> {
  MobileExecutionController() : super(const <MobileMilestoneItem>[]);

  void setMilestones(List<MobileMilestoneItem> items) {
    state = List<MobileMilestoneItem>.unmodifiable(items);
  }

  void approveInspectedMilestone(String milestoneId) {
    state = state.map((ms) {
      if (ms.id != milestoneId) return ms;
      if (!ms.canInvestorApprove) {
        throw StateError(
          'Independent inspection sign-off is required before Investor milestone approval.',
        );
      }
      return ms.copyWith(status: 'investor_approved');
    }).toList(growable: false);
  }
}

final mobileExecutionProvider =
    StateNotifierProvider<MobileExecutionController, List<MobileMilestoneItem>>(
  (ref) => MobileExecutionController(),
);
