import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import '../../core/theme/dph_colors.dart';
import '../auth/auth_controller.dart';

class IdentityAndSecurityScreen extends ConsumerStatefulWidget {
  const IdentityAndSecurityScreen({super.key});

  @override
  ConsumerState<IdentityAndSecurityScreen> createState() =>
      _IdentityAndSecurityScreenState();
}

class _IdentityAndSecurityScreenState
    extends ConsumerState<IdentityAndSecurityScreen> {
  String _docType = 'International Passport';
  final _docRefCtrl = TextEditingController();

  @override
  void dispose() {
    _docRefCtrl.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final session = ref.watch(investorAuthProvider);

    return Scaffold(
      appBar: AppBar(
        title: const Text('Identity Verification & Security'),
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
              child: Text(
                'KYC Status: ${session.kycStatus.toUpperCase()} • Sandbox KYC Adapter active (human Verification Officer review required before Verified status is granted).',
                style: const TextStyle(
                  fontSize: 12,
                  fontWeight: FontWeight.w600,
                  color: DphColors.navy900,
                ),
              ),
            ),
            const SizedBox(height: 14),
            Card(
              child: Padding(
                padding: const EdgeInsets.all(16),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.stretch,
                  children: <Widget>[
                    const Text(
                      '1. Submit Identity & Liveness Check',
                      style: TextStyle(
                        fontSize: 16,
                        fontWeight: FontWeight.w700,
                        color: DphColors.navy900,
                      ),
                    ),
                    const SizedBox(height: 12),
                    DropdownButtonFormField<String>(
                      value: _docType,
                      decoration: const InputDecoration(
                        labelText: 'Identity Document Type',
                        border: OutlineInputBorder(),
                      ),
                      items: const <DropdownMenuItem<String>>[
                        DropdownMenuItem(
                          value: 'International Passport',
                          child: Text('International Passport'),
                        ),
                        DropdownMenuItem(
                          value: 'Nigerian NIN Slip',
                          child: Text('Nigerian NIN Slip / Digital ID'),
                        ),
                        DropdownMenuItem(
                          value: 'Residence Permit',
                          child: Text('Diaspora Residence Permit'),
                        ),
                      ],
                      onChanged: (v) =>
                          setState(() => _docType = v ?? 'International Passport'),
                    ),
                    const SizedBox(height: 12),
                    TextField(
                      controller: _docRefCtrl,
                      decoration: const InputDecoration(
                        labelText: 'Document Number / Private Vault Reference',
                        border: OutlineInputBorder(),
                      ),
                    ),
                    const SizedBox(height: 14),
                    ElevatedButton(
                      onPressed: () {
                        if (_docRefCtrl.text.trim().length >= 4) {
                          // Never auto-sets 'verified'; queues 'under_review'
                          ref
                              .read(investorAuthProvider.notifier)
                              .updateKycStatus('under_review');
                        }
                      },
                      child: const Text('Submit KYC for Officer Review'),
                    ),
                  ],
                ),
              ),
            ),
            const SizedBox(height: 14),
            Card(
              child: SwitchListTile(
                title: const Text(
                  'Authenticator Multi-Factor (TOTP MFA)',
                  style: TextStyle(fontWeight: FontWeight.w600, fontSize: 14),
                ),
                subtitle: const Text(
                  'Required before authorizing milestone payments or contract changes.',
                  style: TextStyle(fontSize: 12),
                ),
                activeColor: DphColors.navy900,
                value: session.mfaEnabled,
                onChanged: (bool enabled) {
                  ref.read(investorAuthProvider.notifier).setMfaEnabled(enabled);
                },
              ),
            ),
            const SizedBox(height: 14),
            const Card(
              child: Padding(
                padding: EdgeInsets.all(16),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: <Widget>[
                    Text(
                      'Family Observer Access Guardrail',
                      style: TextStyle(
                        fontSize: 15,
                        fontWeight: FontWeight.w700,
                        color: DphColors.navy900,
                      ),
                    ),
                    SizedBox(height: 6),
                    Text(
                      'Invited Family Observers receive backend-enforced read-only visibility on authorized projects only. They cannot approve payments, alter contracts, or transfer project ownership.',
                      style: TextStyle(
                        fontSize: 12.5,
                        color: DphColors.mutedText,
                        height: 1.4,
                      ),
                    ),
                  ],
                ),
              ),
            ),
          ],
        ),
      ),
    );
  }
}
