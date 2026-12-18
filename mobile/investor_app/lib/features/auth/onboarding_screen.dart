import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';
import '../../core/theme/dph_colors.dart';
import '../../core/widgets/dph_temp_logo.dart';

class OnboardingScreen extends StatefulWidget {
  const OnboardingScreen({super.key});

  @override
  State<OnboardingScreen> createState() => _OnboardingScreenState();
}

class _OnboardingScreenState extends State<OnboardingScreen> {
  int _slideIndex = 0;

  static const List<(String, String)> _slides = <(String, String)>[
    (
      'Verified Local Professionals',
      'Engage NBA property lawyers, SURCON land surveyors, ARCON architects, COREN engineers, and NIQS quantity surveyors vetted by DPH Verification Officers.'
    ),
    (
      'Independent Physical Inspections',
      'Builders never verify their own work. Geo-tagged, timestamped inspection reports confirm milestone quality before you authorize payment.'
    ),
    (
      'Non-Custodial Financial Control',
      'DPH does not hold unregulated deposits. Project funds move strictly through licensed financial partners upon your step-up approval.'
    ),
  ];

  @override
  Widget build(BuildContext context) {
    final current = _slides[_slideIndex];

    return Scaffold(
      backgroundColor: DphColors.navy900,
      body: SafeArea(
        child: Padding(
          padding: const EdgeInsets.all(24),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: <Widget>[
              const DphTempLogo(),
              const Spacer(),
              Container(
                padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 4),
                decoration: BoxDecoration(
                  color: DphColors.gold500.withOpacity(0.18),
                  borderRadius: BorderRadius.circular(20),
                ),
                child: Text(
                  'PRINCIPLE ${_slideIndex + 1} OF ${_slides.length}',
                  style: const TextStyle(
                    fontSize: 11,
                    fontWeight: FontWeight.w700,
                    color: DphColors.gold500,
                  ),
                ),
              ),
              const SizedBox(height: 16),
              Text(
                current.$1,
                style: const TextStyle(
                  fontSize: 26,
                  fontWeight: FontWeight.w700,
                  color: DphColors.white,
                  height: 1.2,
                ),
              ),
              const SizedBox(height: 12),
              Text(
                current.$2,
                style: const TextStyle(
                  fontSize: 14.5,
                  color: DphColors.lightSlate,
                  height: 1.5,
                ),
              ),
              const SizedBox(height: 28),
              Row(
                children: List<Widget>.generate(
                  _slides.length,
                  (int idx) => Container(
                    margin: const EdgeInsets.only(right: 8),
                    width: idx == _slideIndex ? 24 : 8,
                    height: 8,
                    decoration: BoxDecoration(
                      color: idx == _slideIndex ? DphColors.gold500 : DphColors.navy800,
                      borderRadius: BorderRadius.circular(99),
                    ),
                  ),
                ),
              ),
              const SizedBox(height: 28),
              SizedBox(
                width: double.infinity,
                child: ElevatedButton(
                  style: ElevatedButton.styleFrom(
                    backgroundColor: DphColors.gold500,
                    foregroundColor: DphColors.navy900,
                  ),
                  onPressed: () {
                    if (_slideIndex < _slides.length - 1) {
                      setState(() => _slideIndex += 1);
                    } else {
                      context.go('/auth/register');
                    }
                  },
                  child: Text(
                    _slideIndex < _slides.length - 1 ? 'Next' : 'Create Investor Account',
                    style: const TextStyle(fontWeight: FontWeight.w700),
                  ),
                ),
              ),
              const SizedBox(height: 10),
              SizedBox(
                width: double.infinity,
                child: TextButton(
                  onPressed: () => context.go('/auth/login'),
                  child: const Text(
                    'Already registered? Sign In',
                    style: TextStyle(color: DphColors.white),
                  ),
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }
}
