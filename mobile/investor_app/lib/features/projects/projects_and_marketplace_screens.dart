import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import '../../core/theme/dph_colors.dart';
import '../../core/widgets/dph_primitives.dart';
import 'projects_controller.dart';

class ProjectRequestCreateScreen extends ConsumerStatefulWidget {
  const ProjectRequestCreateScreen({super.key});

  @override
  ConsumerState<ProjectRequestCreateScreen> createState() =>
      _ProjectRequestCreateScreenState();
}

class _ProjectRequestCreateScreenState
    extends ConsumerState<ProjectRequestCreateScreen> {
  final _formKey = GlobalKey<FormState>();
  String _categorySlug = 'residential_construction';
  String _stateCode = 'LA';
  final _localityCtrl = TextEditingController();
  final _titleCtrl = TextEditingController();
  final _budgetCtrl = TextEditingController(text: '45000000.00');
  String _currency = 'NGN';

  static const Map<String, String> _categoryNames = <String, String>{
    'land_property_acquisition': 'MVP 1 — Land & Property Acquisition',
    'residential_construction': 'MVP 2 — Residential Construction',
    'commercial_construction': 'MVP 2 — Commercial Construction',
    'property_renovation': 'MVP 2 — Property Renovation',
  };

  @override
  void dispose() {
    _localityCtrl.dispose();
    _titleCtrl.dispose();
    _budgetCtrl.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(
        title: const Text('New Diaspora Project Request'),
        leading: IconButton(
          icon: const Icon(Icons.arrow_back),
          onPressed: () => context.go('/'),
        ),
      ),
      body: SafeArea(
        child: ListView(
          padding: const EdgeInsets.all(16),
          children: <Widget>[
            Card(
              child: Padding(
                padding: const EdgeInsets.all(16),
                child: Form(
                  key: _formKey,
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.stretch,
                    children: <Widget>[
                      DropdownButtonFormField<String>(
                        value: _categorySlug,
                        decoration: const InputDecoration(
                          labelText: 'Project Category',
                          border: OutlineInputBorder(),
                        ),
                        items: _categoryNames.entries
                            .map(
                              (e) => DropdownMenuItem<String>(
                                value: e.key,
                                child: Text(e.value),
                              ),
                            )
                            .toList(),
                        onChanged: (v) => setState(
                          () => _categorySlug = v ?? 'residential_construction',
                        ),
                      ),
                      const SizedBox(height: 12),
                      DropdownButtonFormField<String>(
                        value: _stateCode,
                        decoration: const InputDecoration(
                          labelText: 'Nigerian State',
                          border: OutlineInputBorder(),
                        ),
                        items: const <DropdownMenuItem<String>>[
                          DropdownMenuItem(value: 'LA', child: Text('Lagos (LA)')),
                          DropdownMenuItem(value: 'FC', child: Text('Abuja FCT (FC)')),
                          DropdownMenuItem(value: 'RI', child: Text('Rivers (RI)')),
                          DropdownMenuItem(value: 'OG', child: Text('Ogun (OG)')),
                        ],
                        onChanged: (v) => setState(() => _stateCode = v ?? 'LA'),
                      ),
                      const SizedBox(height: 12),
                      TextFormField(
                        controller: _localityCtrl,
                        decoration: const InputDecoration(
                          labelText: 'City / Locality (e.g. Lekki Phase 2)',
                          border: OutlineInputBorder(),
                        ),
                        validator: (v) =>
                            (v == null || v.trim().length < 2) ? 'Required' : null,
                      ),
                      const SizedBox(height: 12),
                      TextFormField(
                        controller: _titleCtrl,
                        decoration: const InputDecoration(
                          labelText: 'Project Title',
                          border: OutlineInputBorder(),
                        ),
                        validator: (v) =>
                            (v == null || v.trim().length < 5) ? 'Min 5 chars' : null,
                      ),
                      const SizedBox(height: 12),
                      Row(
                        children: <Widget>[
                          Expanded(
                            flex: 2,
                            child: TextFormField(
                              controller: _budgetCtrl,
                              keyboardType:
                                  const TextInputType.numberWithOptions(decimal: true),
                              decoration: const InputDecoration(
                                labelText: 'Estimated Budget (Decimal)',
                                border: OutlineInputBorder(),
                              ),
                              validator: (v) => (v == null ||
                                      !RegExp(r'^\d+(\.\d{1,4})?$').hasMatch(v.trim()))
                                  ? 'Invalid decimal'
                                  : null,
                            ),
                          ),
                          const SizedBox(width: 10),
                          Expanded(
                            child: DropdownButtonFormField<String>(
                              value: _currency,
                              decoration: const InputDecoration(
                                labelText: 'Currency',
                                border: OutlineInputBorder(),
                              ),
                              items: const <DropdownMenuItem<String>>[
                                DropdownMenuItem(value: 'NGN', child: Text('NGN')),
                                DropdownMenuItem(value: 'USD', child: Text('USD')),
                                DropdownMenuItem(value: 'GBP', child: Text('GBP')),
                              ],
                              onChanged: (v) => setState(() => _currency = v ?? 'NGN'),
                            ),
                          ),
                        ],
                      ),
                      const SizedBox(height: 16),
                      ElevatedButton(
                        onPressed: () {
                          if (_formKey.currentState?.validate() ?? false) {
                            ref
                                .read(mobileProjectsProvider.notifier)
                                .submitProjectRequest(
                                  categorySlug: _categorySlug,
                                  categoryName: _categoryNames[_categorySlug]!,
                                  stateCode: _stateCode,
                                  locality: _localityCtrl.text.trim(),
                                  title: _titleCtrl.text.trim(),
                                  decimalBudget: _budgetCtrl.text.trim(),
                                  currencyCode: _currency,
                                );
                            context.go('/');
                          }
                        },
                        child: const Text('Submit Request for Operations Review'),
                      ),
                    ],
                  ),
                ),
              ),
            ),
          ],
        ),
      ),
    );
  }
}

class VerifiedMarketplaceScreen extends StatelessWidget {
  const VerifiedMarketplaceScreen({super.key});

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(
        title: const Text('Verified Professional Marketplace'),
        leading: IconButton(
          icon: const Icon(Icons.arrow_back),
          onPressed: () => context.go('/'),
        ),
      ),
      body: SafeArea(
        child: ListView(
          padding: const EdgeInsets.all(16),
          children: <Widget>[
            Container(
              padding: const EdgeInsets.all(14),
              decoration: BoxDecoration(
                color: DphColors.gold100,
                borderRadius: BorderRadius.circular(10),
                border: Border.all(color: DphColors.gold500),
              ),
              child: const Text(
                'Only professionals whose NBA, SURCON, ARCON, COREN, NIQS, or CORBON licences have been confirmed by a DPH Verification Officer appear in this directory.',
                style: TextStyle(
                  fontSize: 12,
                  fontWeight: FontWeight.w600,
                  color: DphColors.navy900,
                ),
              ),
            ),
            const SizedBox(height: 16),
            const DphEmptyStateCard(
              title: 'Live Verified Marketplace Ready',
              description:
                  'Connect to the DPH FastAPI backend (/api/v1/professionals/directory) to filter Officer-verified lawyers, surveyors, architects, engineers, contractors, and independent inspectors.',
            ),
          ],
        ),
      ),
    );
  }
}
