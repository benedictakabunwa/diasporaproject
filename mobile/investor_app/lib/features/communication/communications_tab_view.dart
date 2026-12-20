import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import '../../core/theme/dph_colors.dart';
import '../../core/widgets/dph_primitives.dart';
import 'communication_controller.dart';

class InvestorCommunicationsTabView extends ConsumerStatefulWidget {
  const InvestorCommunicationsTabView({super.key});

  @override
  ConsumerState<InvestorCommunicationsTabView> createState() =>
      _InvestorCommunicationsTabViewState();
}

class _InvestorCommunicationsTabViewState
    extends ConsumerState<InvestorCommunicationsTabView> {
  final TextEditingController _msgCtrl = TextEditingController();
  final TextEditingController _disputeTitleCtrl = TextEditingController();
  final TextEditingController _disputeDescCtrl = TextEditingController();
  String _disputeCategory = 'quality_defect';
  String _disputeSeverity = 'medium';
  bool _holdPayouts = false;

  @override
  void dispose() {
    _msgCtrl.dispose();
    _disputeTitleCtrl.dispose();
    _disputeDescCtrl.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final comm = ref.watch(mobileCommunicationProvider);
    final ctrl = ref.read(mobileCommunicationProvider.notifier);

    return DefaultTabController(
      length: 3,
      child: Column(
        children: <Widget>[
          Material(
            color: Colors.white,
            child: TabBar(
              labelColor: DphColors.navy900,
              unselectedLabelColor: DphColors.slate600,
              indicatorColor: DphColors.gold500,
              tabs: <Widget>[
                Tab(text: 'Messages (${comm.messages.length})'),
                Tab(text: 'Alerts (${comm.unreadNotificationCount})'),
                Tab(text: 'Disputes (${comm.disputes.length})'),
              ],
            ),
          ),
          Expanded(
            child: TabBarView(
              children: <Widget>[
                _buildMessagesTab(comm, ctrl),
                _buildAlertsTab(comm, ctrl),
                _buildDisputesTab(comm, ctrl),
              ],
            ),
          ),
        ],
      ),
    );
  }

  Widget _buildMessagesTab(
    MobileCommunicationState comm,
    MobileCommunicationController ctrl,
  ) {
    return Column(
      children: <Widget>[
        Expanded(
          child: comm.messages.isEmpty
              ? const Center(
                  child: Padding(
                    padding: EdgeInsets.all(24),
                    child: Text(
                      'No project messages yet. Send a message below to start an auditable thread with your assigned team.',
                      textAlign: TextAlign.center,
                      style: TextStyle(fontSize: 13, color: DphColors.slate600),
                    ),
                  ),
                )
              : ListView.separated(
                  padding: const EdgeInsets.all(16),
                  itemCount: comm.messages.length,
                  separatorBuilder: (_, __) => const SizedBox(height: 10),
                  itemBuilder: (BuildContext context, int i) {
                    final m = comm.messages[i];
                    return Align(
                      alignment: m.isMine
                          ? Alignment.centerRight
                          : Alignment.centerLeft,
                      child: Container(
                        padding: const EdgeInsets.all(12),
                        decoration: BoxDecoration(
                          color: m.isMine ? DphColors.navy900 : Colors.white,
                          borderRadius: BorderRadius.circular(12),
                          border: m.isMine
                              ? null
                              : Border.all(color: DphColors.slate300),
                        ),
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: <Widget>[
                            Text(
                              m.senderName,
                              style: TextStyle(
                                fontSize: 11,
                                fontWeight: FontWeight.w700,
                                color: m.isMine
                                    ? DphColors.gold500
                                    : DphColors.navy900,
                              ),
                            ),
                            const SizedBox(height: 4),
                            Text(
                              m.body,
                              style: TextStyle(
                                fontSize: 13,
                                color: m.isMine
                                    ? Colors.white
                                    : DphColors.charcoal,
                              ),
                            ),
                          ],
                        ),
                      ),
                    );
                  },
                ),
        ),
        Container(
          color: Colors.white,
          padding: const EdgeInsets.fromLTRB(12, 8, 12, 12),
          child: Row(
            children: <Widget>[
              Expanded(
                child: TextField(
                  controller: _msgCtrl,
                  decoration: const InputDecoration(
                    hintText: 'Message project team...',
                    isDense: true,
                  ),
                ),
              ),
              const SizedBox(width: 8),
              ElevatedButton(
                onPressed: () {
                  if (_msgCtrl.text.trim().isEmpty) return;
                  ctrl.sendProjectMessage(
                    projectId: 'active_project',
                    body: _msgCtrl.text,
                  );
                  _msgCtrl.clear();
                },
                child: const Text('Send'),
              ),
            ],
          ),
        ),
      ],
    );
  }

  Widget _buildAlertsTab(
    MobileCommunicationState comm,
    MobileCommunicationController ctrl,
  ) {
    return ListView(
      padding: const EdgeInsets.all(16),
      children: <Widget>[
        Row(
          mainAxisAlignment: MainAxisAlignment.spaceBetween,
          children: <Widget>[
            Text(
              'Unread: ${comm.unreadNotificationCount}',
              style: const TextStyle(
                fontWeight: FontWeight.w700,
                color: DphColors.navy900,
              ),
            ),
            TextButton(
              onPressed: ctrl.markAllNotificationsRead,
              child: const Text('Mark all read'),
            ),
          ],
        ),
        const SizedBox(height: 8),
        for (final n in comm.notifications)
          Card(
            child: ListTile(
              title: Text(
                n.title,
                style: TextStyle(
                  fontSize: 14,
                  fontWeight: n.isRead ? FontWeight.w500 : FontWeight.w700,
                ),
              ),
              subtitle: Text(
                '${n.body}${n.isSandbox ? ' (Sandbox)' : ''}',
                style: const TextStyle(fontSize: 12),
              ),
              trailing: n.isRead
                  ? const Icon(Icons.done_all, size: 18, color: DphColors.slate600)
                  : TextButton(
                      onPressed: () => ctrl.markNotificationRead(n.id),
                      child: const Text('Read'),
                    ),
            ),
          ),
      ],
    );
  }

  Widget _buildDisputesTab(
    MobileCommunicationState comm,
    MobileCommunicationController ctrl,
  ) {
    return ListView(
      padding: const EdgeInsets.all(16),
      children: <Widget>[
        if (comm.hasActivePayoutHold)
          Container(
            margin: const EdgeInsets.only(bottom: 12),
            padding: const EdgeInsets.all(12),
            decoration: BoxDecoration(
              color: const Color(0xFFFCEAEA),
              borderRadius: BorderRadius.circular(10),
              border: Border.all(color: const Color(0xFFF2B8B8)),
            ),
            child: const Text(
              'Payout Hold Active: Milestone disbursements are paused until Operations resolves the open dispute.',
              style: TextStyle(
                fontSize: 12,
                fontWeight: FontWeight.w600,
                color: Color(0xFF8A1F1F),
              ),
            ),
          ),
        Card(
          child: Padding(
            padding: const EdgeInsets.all(14),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: <Widget>[
                const Text(
                  'File a Formal Complaint',
                  style: TextStyle(
                    fontSize: 15,
                    fontWeight: FontWeight.w700,
                    color: DphColors.navy900,
                  ),
                ),
                const SizedBox(height: 10),
                DropdownButtonFormField<String>(
                  initialValue: _disputeCategory,
                  decoration: const InputDecoration(labelText: 'Category'),
                  items: const <DropdownMenuItem<String>>[
                    DropdownMenuItem(value: 'quality_defect', child: Text('Quality Defect')),
                    DropdownMenuItem(value: 'delay', child: Text('Project Delay')),
                    DropdownMenuItem(value: 'payment_discrepancy', child: Text('Payment Discrepancy')),
                    DropdownMenuItem(value: 'property_title', child: Text('Property Title')),
                    DropdownMenuItem(value: 'contract_breach', child: Text('Contract Breach')),
                  ],
                  onChanged: (String? v) {
                    if (v != null) setState(() => _disputeCategory = v);
                  },
                ),
                const SizedBox(height: 8),
                DropdownButtonFormField<String>(
                  initialValue: _disputeSeverity,
                  decoration: const InputDecoration(labelText: 'Severity'),
                  items: const <DropdownMenuItem<String>>[
                    DropdownMenuItem(value: 'low', child: Text('Low')),
                    DropdownMenuItem(value: 'medium', child: Text('Medium')),
                    DropdownMenuItem(value: 'high', child: Text('High')),
                    DropdownMenuItem(value: 'critical', child: Text('Critical')),
                  ],
                  onChanged: (String? v) {
                    if (v != null) setState(() => _disputeSeverity = v);
                  },
                ),
                const SizedBox(height: 8),
                TextField(
                  controller: _disputeTitleCtrl,
                  decoration: const InputDecoration(labelText: 'Summary Title'),
                ),
                const SizedBox(height: 8),
                TextField(
                  controller: _disputeDescCtrl,
                  maxLines: 3,
                  decoration: const InputDecoration(labelText: 'Details'),
                ),
                CheckboxListTile(
                  contentPadding: EdgeInsets.zero,
                  value: _holdPayouts,
                  onChanged: (bool? v) => setState(() => _holdPayouts = v ?? false),
                  title: const Text(
                    'Hold project payouts until resolved',
                    style: TextStyle(fontSize: 12),
                  ),
                ),
                ElevatedButton(
                  onPressed: () {
                    if (_disputeTitleCtrl.text.trim().length < 5 ||
                        _disputeDescCtrl.text.trim().length < 15) {
                      ScaffoldMessenger.of(context).showSnackBar(
                        const SnackBar(
                          content: Text(
                            'Please enter a title (>=5 chars) and detailed description (>=15 chars).',
                          ),
                        ),
                      );
                      return;
                    }
                    ctrl.openDispute(
                      category: _disputeCategory,
                      severity: _disputeSeverity,
                      title: _disputeTitleCtrl.text,
                      description: _disputeDescCtrl.text,
                      holdProjectPayouts: _holdPayouts,
                    );
                    _disputeTitleCtrl.clear();
                    _disputeDescCtrl.clear();
                    setState(() => _holdPayouts = false);
                  },
                  child: const Text('Submit Dispute'),
                ),
              ],
            ),
          ),
        ),
        const SizedBox(height: 12),
        for (final d in comm.disputes)
          DphKpiCard(
            label: '${d.disputeNumber} • ${d.status.toUpperCase()}',
            value: d.title,
            caption: d.holdProjectPayouts
                ? 'Payout hold active • ${d.severity}'
                : 'Severity: ${d.severity}',
          ),
      ],
    );
  }
}
