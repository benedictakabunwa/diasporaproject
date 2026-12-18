import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'core/router/app_router.dart';
import 'core/theme/dph_theme.dart';

void main() {
  WidgetsFlutterBinding.ensureInitialized();
  runApp(const ProviderScope(child: DphInvestorApp()));
}

class DphInvestorApp extends StatelessWidget {
  const DphInvestorApp({super.key});

  @override
  Widget build(BuildContext context) {
    return MaterialApp.router(
      title: 'Diaspora Project Hub',
      debugShowCheckedModeBanner: false,
      theme: DphTheme.light(),
      routerConfig: dphAppRouter,
    );
  }
}
