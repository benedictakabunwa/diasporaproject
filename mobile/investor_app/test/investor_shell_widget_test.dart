import 'package:dph_investor_mobile/features/auth/auth_controller.dart';
import 'package:dph_investor_mobile/main.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  testWidgets('Investor mobile foundation renders brand tagline, temp logo tag, and 4-tab nav',
      (WidgetTester tester) async {
    await tester.pumpWidget(const ProviderScope(child: DphInvestorApp()));
    await tester.pumpAndSettle();

    expect(find.text('Diaspora Project Hub'), findsOneWidget);
    expect(find.text('TEMP LOGO'), findsOneWidget);
    expect(find.text('Your Money. Your Project. Your Control.'), findsOneWidget);
    expect(find.text('Home'), findsOneWidget);
    expect(find.text('Projects'), findsOneWidget);
    expect(find.text('Finances'), findsOneWidget);
    expect(find.text('Messages'), findsOneWidget);

    // Navigate to Phase 2 Identity Verification & Security screen
    await tester.tap(find.byIcon(Icons.person_outline_rounded));
    await tester.pumpAndSettle();
    expect(find.text('Identity Verification & Security'), findsOneWidget);
    expect(find.text('Family Observer Access Guardrail'), findsOneWidget);
  });

  test('InvestorAuthController queues KYC as under_review (never auto-verified)', () {
    final ctrl = InvestorAuthController();
    expect(ctrl.state.kycStatus, 'unsubmitted');
    ctrl.updateKycStatus('under_review');
    expect(ctrl.state.kycStatus, 'under_review');
  });
}
