import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import '../../core/theme/dph_colors.dart';
import '../../core/widgets/dph_primitives.dart';
import 'ai_advisory_controller.dart';

class AiAdvisoryScreen extends ConsumerStatefulWidget {
  const AiAdvisoryScreen({super.key});

  @override
  ConsumerState<AiAdvisoryScreen> createState() => _AiAdvisoryScreenState();
}

class _AiAdvisoryScreenState extends ConsumerState<AiAdvisoryScreen> {
  final TextEditingController _titleCtrl = TextEditingController();
  final TextEditingController _descCtrl = TextEditingController();

  @override
  void dispose() {
    _titleCtrl.dispose();
    _descCtrl.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final aiState = ref.watch(mobileAiAdvisoryProvider);
    final ctrl = ref.read(mobileAiAdvisoryProvider.notifier);

    return Scaffold(
      appBar: AppBar(
        leading: IconButton(
          icon: const Icon(Icons.arrow_back_rounded),
          onPressed: () => context.go('/'),
        ),
        title: const Text('AI Advisory Assistant'),
      ),
      body: ListView(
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
              'ADVISORY ONLY (STUB) • AI does not certify land ownership, licences, independent inspections, or approve financial payments.',
              style: TextStyle(
                fontSize: 12,
                fontWeight: FontWeight.w600,
                color: DphColors.navy900,
                height: 1.35,
              ),
            ),
          ),
          const SizedBox(height: 14),
          Card(
            child: Padding(
              padding: const EdgeInsets.all(14),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: <Widget>[
                  const Text(
                    'Classify Project Request',
                    style: TextStyle(
                      fontSize: 15,
                      fontWeight: FontWeight.w700,
                      color: DphColors.navy900,
                    ),
                  ),
                  const SizedBox(height: 10),
                  TextField(
                    controller: _titleCtrl,
                    decoration: const InputDecoration(labelText: 'Project Title'),
                  ),
                  const SizedBox(height: 8),
                  TextField(
                    controller: _descCtrl,
                    maxLines: 3,
                    decoration: const InputDecoration(labelText: 'Project Scope'),
                  ),
                  const SizedBox(height: 10),
                  ElevatedButton(
                    onPressed: () => ctrl.classifyRequest(
                      title: _titleCtrl.text,
                      description: _descCtrl.text,
                    ),
                    child: const Text('Get Advisory Classification'),
                  ),
                ],
              ),
            ),
          ),
          if (aiState.classification != null) ...<Widget>[
            const SizedBox(height: 12),
            DphKpiCard(
              label: 'Suggested Category (Advisory)',
              value: aiState.classification!.suggestedCategorySlug,
              caption:
                  'Specialists: ${aiState.classification!.specialists.join(', ')}\n${aiState.classification!.rationale}',
            ),
          ],
          const SizedBox(height: 12),
          OutlinedButton.icon(
            onPressed: () => ctrl.generateProjectBrief(
              projectTitle: 'Active Diaspora Project',
              completedMilestones: 1,
              totalMilestones: 4,
              overdueCount: 0,
            ),
            icon: const Icon(Icons.summarize_outlined),
            label: const Text('Generate Sample Progress Brief'),
          ),
          if (aiState.brief != null) ...<Widget>[
            const SizedBox(height: 12),
            DphKpiCard(
              label: 'Delay Risk: ${aiState.brief!.riskLevel.toUpperCase()}',
              value: aiState.brief!.summary,
              caption:
                  '${aiState.brief!.indicators.join(' ')}\n${aiState.brief!.guardrailDisclaimer}',
            ),
          ],
        ],
      ),
    );
  }
}
