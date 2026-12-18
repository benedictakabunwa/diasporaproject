import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import '../../core/theme/dph_colors.dart';
import '../../core/widgets/dph_primitives.dart';
import 'execution_controller.dart';

class PropertyDueDiligenceScreen extends StatelessWidget {
  const PropertyDueDiligenceScreen({super.key});

  static const List<(String, String)> _tiers = <(String, String)>[
    ('1. Document Uploaded', 'Raw vendor title or survey scan in Private Vault; unverified.'),
    ('2. Check Requested', 'Assigned to verified NBA Property Lawyer or SURCON Land Surveyor.'),
    ('3. Check Completed', 'Specialist submitted signed opinion, registry reference, and risk level.'),
    ('4. Independently Confirmed', 'Cross-verified by a DPH Verification / Compliance Officer.'),
  ];

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(
        title: const Text('Property Due Diligence & Vault'),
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
                'Private Document Vault: All title deeds, surveys, and legal opinions use 180-second expiring signed links with access logging—never public URLs.',
                style: TextStyle(
                  fontSize: 12,
                  fontWeight: FontWeight.w600,
                  color: DphColors.navy900,
                ),
              ),
            ),
            const SizedBox(height: 16),
            const Text(
              '4-Tier Evidence Epistemology',
              style: TextStyle(
                fontSize: 16,
                fontWeight: FontWeight.w700,
                color: DphColors.navy900,
              ),
            ),
            const SizedBox(height: 8),
            ..._tiers.map(
              (tier) => Padding(
                padding: const EdgeInsets.only(bottom: 8),
                child: Card(
                  child: ListTile(
                    title: Text(
                      tier.$1,
                      style: const TextStyle(
                        fontSize: 13.5,
                        fontWeight: FontWeight.w700,
                        color: DphColors.navy900,
                      ),
                    ),
                    subtitle: Text(
                      tier.$2,
                      style: const TextStyle(fontSize: 12, color: DphColors.mutedText),
                    ),
                  ),
                ),
              ),
            ),
            const SizedBox(height: 10),
            const DphEmptyStateCard(
              title: 'No Properties Attached Yet',
              description:
                  'Candidate land parcels and their 4-tier NBA legal & SURCON charting checks appear here.',
            ),
          ],
        ),
      ),
    );
  }
}

class MilestonesAndInspectionsScreen extends ConsumerWidget {
  const MilestonesAndInspectionsScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final milestones = ref.watch(mobileExecutionProvider);

    return Scaffold(
      appBar: AppBar(
        title: const Text('Milestones & Site Inspections'),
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
                'Conflict-of-Interest Gate: Builders never inspect their own milestones. Approval unlocks strictly after an unconflicted Independent Inspector signs off.',
                style: TextStyle(
                  fontSize: 12,
                  fontWeight: FontWeight.w600,
                  color: DphColors.navy900,
                ),
              ),
            ),
            const SizedBox(height: 16),
            if (milestones.isEmpty)
              const DphEmptyStateCard(
                title: 'No Construction Milestones Active',
                description:
                    'Sequential BOQ-linked construction milestones, geo-tagged inspection reports, defect logs, and approval controls appear here.',
              )
            else
              ...milestones.map(
                (ms) => Padding(
                  padding: const EdgeInsets.only(bottom: 10),
                  child: Card(
                    child: Padding(
                      padding: const EdgeInsets.all(14),
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: <Widget>[
                          Text(
                            '#${ms.sequenceNumber}. ${ms.title} — ${ms.amount.format()}',
                            style: const TextStyle(
                              fontWeight: FontWeight.w700,
                              color: DphColors.navy900,
                            ),
                          ),
                          const SizedBox(height: 6),
                          Text(
                            'Status: ${ms.status}',
                            style: const TextStyle(fontSize: 12, color: DphColors.mutedText),
                          ),
                          if (ms.canInvestorApprove) ...<Widget>[
                            const SizedBox(height: 10),
                            ElevatedButton(
                              onPressed: () => ref
                                  .read(mobileExecutionProvider.notifier)
                                  .approveInspectedMilestone(ms.id),
                              child: const Text('Approve Inspected Milestone'),
                            ),
                          ],
                        ],
                      ),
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
