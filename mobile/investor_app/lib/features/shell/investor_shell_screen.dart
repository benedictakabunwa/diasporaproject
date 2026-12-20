import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import '../../core/theme/dph_colors.dart';
import '../../core/utils/decimal_money.dart';
import '../../core/widgets/dph_primitives.dart';
import '../../core/widgets/dph_temp_logo.dart';
import '../communication/communication_controller.dart';
import '../communication/communications_tab_view.dart';
import '../finance/finances_tab_view.dart';
import '../projects/projects_controller.dart';

class InvestorShellScreen extends ConsumerStatefulWidget {
  const InvestorShellScreen({super.key});

  @override
  ConsumerState<InvestorShellScreen> createState() => _InvestorShellScreenState();
}

class _InvestorShellScreenState extends ConsumerState<InvestorShellScreen> {
  int _selectedIndex = 0;

  @override
  Widget build(BuildContext context) {
    final zeroNgn = DecimalMoney.parse('0.0000', 'NGN').format();
    final projState = ref.watch(mobileProjectsProvider);
    final unreadAlerts = ref.watch(mobileCommunicationProvider).unreadNotificationCount;

    final pages = <Widget>[
      _HomeOverviewTab(zeroNgn: zeroNgn, requestCount: projState.requests.length),
      _ProjectsPortfolioTab(requests: projState.requests),
      const InvestorFinancesTabView(),
      const InvestorCommunicationsTabView(),
    ];

    return Scaffold(
      appBar: AppBar(
        title: const DphTempLogo(),
        actions: <Widget>[
          IconButton(
            tooltip: 'Alerts ($unreadAlerts unread)',
            onPressed: () => setState(() => _selectedIndex = 3),
            icon: Badge.count(
              count: unreadAlerts,
              isLabelVisible: unreadAlerts > 0,
              child: const Icon(Icons.notifications_outlined),
            ),
          ),
          IconButton(
            tooltip: 'Verified Marketplace',
            onPressed: () => context.go('/marketplace'),
            icon: const Icon(Icons.verified_user_outlined),
          ),
          IconButton(
            tooltip: 'Profile & Security',
            onPressed: () => context.go('/kyc'),
            icon: const Icon(Icons.person_outline_rounded),
          ),
        ],
      ),
      body: SafeArea(child: pages[_selectedIndex]),
      bottomNavigationBar: NavigationBar(
        selectedIndex: _selectedIndex,
        onDestinationSelected: (int idx) => setState(() => _selectedIndex = idx),
        destinations: const <NavigationDestination>[
          NavigationDestination(
            icon: Icon(Icons.dashboard_outlined),
            selectedIcon: Icon(Icons.dashboard_rounded, color: DphColors.navy900),
            label: 'Home',
          ),
          NavigationDestination(
            icon: Icon(Icons.apartment_outlined),
            selectedIcon: Icon(Icons.apartment_rounded, color: DphColors.navy900),
            label: 'Projects',
          ),
          NavigationDestination(
            icon: Icon(Icons.account_balance_wallet_outlined),
            selectedIcon: Icon(Icons.account_balance_wallet_rounded, color: DphColors.navy900),
            label: 'Finances',
          ),
          NavigationDestination(
            icon: Icon(Icons.chat_bubble_outline_rounded),
            selectedIcon: Icon(Icons.chat_bubble_rounded, color: DphColors.navy900),
            label: 'Messages',
          ),
        ],
      ),
    );
  }
}

class _HomeOverviewTab extends StatelessWidget {
  const _HomeOverviewTab({required this.zeroNgn, required this.requestCount});

  final String zeroNgn;
  final int requestCount;

  @override
  Widget build(BuildContext context) {
    return ListView(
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
            'SANDBOX MODE • Funds are handled exclusively by licensed financial partners after independent inspection and your approval.',
            style: TextStyle(
              fontSize: 12,
              fontWeight: FontWeight.w600,
              color: DphColors.navy900,
              height: 1.35,
            ),
          ),
        ),
        const SizedBox(height: 14),
        DphKpiCard(
          label: 'Approved Project Budgets',
          value: zeroNgn,
          caption: 'Initial operating market: Nigeria (NG)',
        ),
        const SizedBox(height: 10),
        DphKpiCard(
          label: 'Submitted Project Requests',
          value: '$requestCount',
          caption: 'Reviewed by Operations prior to RFP bidding',
        ),
        const SizedBox(height: 14),
        Row(
          children: <Widget>[
            Expanded(
              child: OutlinedButton.icon(
                onPressed: () => context.go('/due-diligence'),
                icon: const Icon(Icons.policy_outlined, size: 18),
                label: const Text('Due Diligence'),
              ),
            ),
            const SizedBox(width: 10),
            Expanded(
              child: OutlinedButton.icon(
                onPressed: () => context.go('/milestones'),
                icon: const Icon(Icons.fact_check_outlined, size: 18),
                label: const Text('Milestones'),
              ),
            ),
          ],
        ),
        const SizedBox(height: 10),
        OutlinedButton.icon(
          onPressed: () => context.go('/ai-advisory'),
          icon: const Icon(Icons.auto_awesome_outlined, size: 18),
          label: const Text('AI Advisory Assistant (Beta Stub)'),
        ),
        const SizedBox(height: 14),
        DphEmptyStateCard(
          title: 'Start Your First Diaspora Project',
          description:
              'MVP 1: Land & Property Due Diligence • MVP 2: Residential Construction with itemised BOQs and geo-tagged inspections.',
          actionLabel: 'Create Project Request',
          onAction: () => context.go('/projects/new'),
        ),
      ],
    );
  }
}

class _ProjectsPortfolioTab extends StatelessWidget {
  const _ProjectsPortfolioTab({required this.requests});

  final List<MobileProjectRequestItem> requests;

  @override
  Widget build(BuildContext context) {
    return ListView(
      padding: const EdgeInsets.all(16),
      children: <Widget>[
        Row(
          mainAxisAlignment: MainAxisAlignment.spaceBetween,
          children: <Widget>[
            const Text(
              'My Diaspora Projects',
              style: TextStyle(
                fontSize: 18,
                fontWeight: FontWeight.w700,
                color: DphColors.navy900,
              ),
            ),
            ElevatedButton(
              onPressed: () => context.go('/projects/new'),
              child: const Text('New Request'),
            ),
          ],
        ),
        const SizedBox(height: 14),
        if (requests.isEmpty)
          DphEmptyStateCard(
            title: 'No Projects Initiated Yet',
            description:
                'Request Land & Property Acquisition due diligence or start a Residential Construction project in Nigeria with verified professionals.',
            actionLabel: 'New Project Request',
            onAction: () => context.go('/projects/new'),
          )
        else
          ...requests.map(
            (r) => Padding(
              padding: const EdgeInsets.only(bottom: 10),
              child: Card(
                child: ListTile(
                  title: Text(
                    r.title,
                    style: const TextStyle(
                      fontWeight: FontWeight.w700,
                      color: DphColors.navy900,
                    ),
                  ),
                  subtitle: Text(
                    '${r.categoryName}\n${r.locality}, ${r.stateCode} • ${r.budget.format()}',
                  ),
                  isThreeLine: true,
                  trailing: Chip(
                    label: Text(
                      r.status.toUpperCase(),
                      style: const TextStyle(fontSize: 10, fontWeight: FontWeight.w700),
                    ),
                    backgroundColor: DphColors.gold100,
                  ),
                ),
              ),
            ),
          ),
      ],
    );
  }
}

class _SectionPlaceholderTab extends StatelessWidget {
  const _SectionPlaceholderTab({
    required this.title,
    required this.description,
  });

  final String title;
  final String description;

  @override
  Widget build(BuildContext context) {
    return Center(
      child: Padding(
        padding: const EdgeInsets.all(20),
        child: DphEmptyStateCard(
          title: title,
          description: description,
        ),
      ),
    );
  }
}
