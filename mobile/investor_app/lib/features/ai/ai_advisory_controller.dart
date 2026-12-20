import 'package:flutter_riverpod/flutter_riverpod.dart';

class MobileAiAdvisoryBrief {
  const MobileAiAdvisoryBrief({
    required this.title,
    required this.summary,
    required this.riskLevel,
    required this.indicators,
    required this.isStub,
    required this.advisoryOnly,
    required this.requiresHumanReview,
    required this.guardrailDisclaimer,
  });

  final String title;
  final String summary;
  final String riskLevel;
  final List<String> indicators;
  final bool isStub;
  final bool advisoryOnly;
  final bool requiresHumanReview;
  final String guardrailDisclaimer;
}

class MobileAiClassification {
  const MobileAiClassification({
    required this.suggestedCategorySlug,
    required this.specialists,
    required this.rationale,
    required this.isStub,
    required this.advisoryOnly,
  });

  final String suggestedCategorySlug;
  final List<String> specialists;
  final String rationale;
  final bool isStub;
  final bool advisoryOnly;
}

class MobileAiAdvisoryState {
  const MobileAiAdvisoryState({
    this.brief,
    this.classification,
  });

  final MobileAiAdvisoryBrief? brief;
  final MobileAiClassification? classification;
}

class MobileAiAdvisoryController extends StateNotifier<MobileAiAdvisoryState> {
  MobileAiAdvisoryController() : super(const MobileAiAdvisoryState());

  static const String guardrailDisclaimer =
      'Advisory Only: DPH AI does not certify land ownership, professional licences, independent inspections, or approve financial transactions.';

  void classifyRequest({required String title, required String description}) {
    final text = '${title.toLowerCase()} ${description.toLowerCase()}';
    if (text.contains('land') || text.contains('title') || text.contains('survey')) {
      state = MobileAiAdvisoryState(
        brief: state.brief,
        classification: const MobileAiClassification(
          suggestedCategorySlug: 'land_property_acquisition',
          specialists: <String>['property_lawyer', 'land_surveyor', 'independent_inspector'],
          rationale:
              'Detected land/title due-diligence terms. Legal and survey verification advised.',
          isStub: true,
          advisoryOnly: true,
        ),
      );
      return;
    }
    state = MobileAiAdvisoryState(
      brief: state.brief,
      classification: const MobileAiClassification(
        suggestedCategorySlug: 'residential_construction',
        specialists: <String>['architect', 'engineer', 'quantity_surveyor', 'contractor'],
        rationale:
            'Matched building construction workflow requiring BOQ and independent inspections.',
        isStub: true,
        advisoryOnly: true,
      ),
    );
  }

  void generateProjectBrief({
    required String projectTitle,
    required int completedMilestones,
    required int totalMilestones,
    required int overdueCount,
  }) {
    final riskLevel = overdueCount > 0 ? 'watch' : 'on_track';
    final indicators = overdueCount > 0
        ? <String>['$overdueCount milestone(s) past scheduled due date.']
        : <String>['No overdue milestones detected in current schedule.'];
    state = MobileAiAdvisoryState(
      classification: state.classification,
      brief: MobileAiAdvisoryBrief(
        title: projectTitle,
        summary:
            '$completedMilestones of $totalMilestones milestones investor-approved or settled.',
        riskLevel: riskLevel,
        indicators: indicators,
        isStub: true,
        advisoryOnly: true,
        requiresHumanReview: true,
        guardrailDisclaimer: guardrailDisclaimer,
      ),
    );
  }
}

final mobileAiAdvisoryProvider =
    StateNotifierProvider<MobileAiAdvisoryController, MobileAiAdvisoryState>(
  (ref) => MobileAiAdvisoryController(),
);
