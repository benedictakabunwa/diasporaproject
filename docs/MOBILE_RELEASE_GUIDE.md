# Mobile App Release Preparation Guide
## Diaspora Project Hub — Investor App (`mobile/investor_app`)

## 1. Pre-Release Checklist
- Replace `DphTempLogo` placeholder widgets with official approved DPH app icons and splash assets (`flutter_launcher_icons`).
- Verify `DphAppConfig.apiBaseUrl` points to the TLS 1.3 production API (`https://api.diasporaprojecthub.example/api/v1`) via `--dart-define=DPH_API_BASE_URL=...`.
- Run `flutter test` from `mobile/investor_app` on a host terminal and confirm all 6 test suites (`decimal_money_test.dart`, `investor_shell_widget_test.dart`, `phase3_projects_test.dart`, `phase4_execution_test.dart`, `phase5_finance_ledger_test.dart`, `phase6_communication_test.dart`, `phase7_ai_advisory_test.dart`) pass.

## 2. Android (Google Play Console)
1. Configure `android/key.properties` (never committed to Git) and release signing in `android/app/build.gradle`.
2. Build signed App Bundle:
   ```bash
   flutter build appbundle --release --obfuscate --split-debug-info=build/debug-info
   ```
3. Upload `.aab` to Google Play Internal Testing track first; verify `flutter_secure_storage` Android Keystore behaviour on physical devices.

## 3. iOS (App Store Connect)
1. Configure Bundle ID, provisioning profiles, and PrivacyInfo.xcprivacy in Xcode (`ios/Runner`).
2. Build archive:
   ```bash
   flutter build ipa --release --obfuscate --split-debug-info=build/debug-info
   ```
3. Upload via Xcode / Transporter to TestFlight before App Store submission.
