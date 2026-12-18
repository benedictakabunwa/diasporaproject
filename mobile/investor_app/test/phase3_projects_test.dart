import 'package:dph_investor_mobile/features/projects/projects_controller.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  test('MobileProjectsController stores exact fixed-point DecimalMoney project requests', () {
    final ctrl = MobileProjectsController();
    ctrl.submitProjectRequest(
      categorySlug: 'residential_construction',
      categoryName: 'MVP 2 — Residential Construction',
      stateCode: 'LA',
      locality: 'Lekki Phase 2',
      title: '4-Bedroom Detached Duplex',
      decimalBudget: '45000000.5000',
      currencyCode: 'NGN',
    );

    expect(ctrl.state.requests.length, 1);
    expect(ctrl.state.requests.first.budget.format(), '₦45,000,000.50');
    expect(ctrl.state.requests.first.status, 'submitted');
  });
}
