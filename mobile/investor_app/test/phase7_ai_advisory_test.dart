import 'package:dph_investor_mobile/features/ai/ai_advisory_controller.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  test('MobileAiAdvisoryController enforces stub & advisory_only flags', () {
    final ctrl = MobileAiAdvisoryController();

    ctrl.classifyRequest(
      title: 'Verify C of O land title in Lagos',
      description: 'Need property lawyer and land surveyor verification.',
    );
    expect(ctrl.state.classification?.suggestedCategorySlug, 'land_property_acquisition');
    expect(ctrl.state.classification?.isStub, isTrue);
    expect(ctrl.state.classification?.advisoryOnly, isTrue);

    ctrl.generateProjectBrief(
      projectTitle: 'Lekki Duplex',
      completedMilestones: 2,
      totalMilestones: 5,
      overdueCount: 1,
    );
    expect(ctrl.state.brief?.riskLevel, 'watch');
    expect(ctrl.state.brief?.requiresHumanReview, isTrue);
    expect(ctrl.state.brief?.guardrailDisclaimer, contains('Advisory Only'));
  });
}
