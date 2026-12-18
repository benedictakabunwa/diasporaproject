import 'package:flutter_riverpod/flutter_riverpod.dart';

class InvestorSessionState {
  const InvestorSessionState({
    this.isAuthenticated = false,
    this.mfaChallengeToken,
    this.email,
    this.kycStatus = 'unsubmitted',
    this.mfaEnabled = false,
    this.isReadOnlyObserver = false,
  });

  final bool isAuthenticated;
  final String? mfaChallengeToken;
  final String? email;
  final String kycStatus;
  final bool mfaEnabled;
  final bool isReadOnlyObserver;

  InvestorSessionState copyWith({
    bool? isAuthenticated,
    String? mfaChallengeToken,
    String? email,
    String? kycStatus,
    bool? mfaEnabled,
    bool? isReadOnlyObserver,
  }) {
    return InvestorSessionState(
      isAuthenticated: isAuthenticated ?? this.isAuthenticated,
      mfaChallengeToken: mfaChallengeToken,
      email: email ?? this.email,
      kycStatus: kycStatus ?? this.kycStatus,
      mfaEnabled: mfaEnabled ?? this.mfaEnabled,
      isReadOnlyObserver: isReadOnlyObserver ?? this.isReadOnlyObserver,
    );
  }
}

class InvestorAuthController extends StateNotifier<InvestorSessionState> {
  InvestorAuthController() : super(const InvestorSessionState());

  void markSignedIn({required String email, bool isObserver = false}) {
    state = state.copyWith(
      isAuthenticated: true,
      email: email,
      isReadOnlyObserver: isObserver,
    );
  }

  void updateKycStatus(String nextStatus) {
    state = state.copyWith(kycStatus: nextStatus);
  }

  void setMfaEnabled(bool enabled) {
    state = state.copyWith(mfaEnabled: enabled);
  }

  void signOut() {
    state = const InvestorSessionState();
  }
}

final investorAuthProvider =
    StateNotifierProvider<InvestorAuthController, InvestorSessionState>(
  (ref) => InvestorAuthController(),
);
