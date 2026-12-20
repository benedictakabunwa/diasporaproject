import 'package:flutter_riverpod/flutter_riverpod.dart';

class MobileChatMessage {
  const MobileChatMessage({
    required this.id,
    required this.projectId,
    required this.senderName,
    required this.isMine,
    required this.body,
    required this.createdAt,
    this.attachmentFilename,
  });

  final String id;
  final String projectId;
  final String senderName;
  final bool isMine;
  final String body;
  final DateTime createdAt;
  final String? attachmentFilename;
}

class MobileNotificationItem {
  const MobileNotificationItem({
    required this.id,
    required this.category,
    required this.title,
    required this.body,
    required this.isSandbox,
    required this.isRead,
    required this.createdAt,
  });

  final String id;
  final String category;
  final String title;
  final String body;
  final bool isSandbox;
  final bool isRead;
  final DateTime createdAt;

  MobileNotificationItem copyWith({bool? isRead}) {
    return MobileNotificationItem(
      id: id,
      category: category,
      title: title,
      body: body,
      isSandbox: isSandbox,
      isRead: isRead ?? this.isRead,
      createdAt: createdAt,
    );
  }
}

class MobileDisputeItem {
  const MobileDisputeItem({
    required this.id,
    required this.disputeNumber,
    required this.category,
    required this.severity,
    required this.title,
    required this.description,
    required this.status,
    required this.holdProjectPayouts,
    required this.responses,
    required this.createdAt,
  });

  final String id;
  final String disputeNumber;
  final String category;
  final String severity;
  final String title;
  final String description;
  final String status;
  final bool holdProjectPayouts;
  final List<String> responses;
  final DateTime createdAt;

  MobileDisputeItem copyWith({
    String? status,
    bool? holdProjectPayouts,
    List<String>? responses,
  }) {
    return MobileDisputeItem(
      id: id,
      disputeNumber: disputeNumber,
      category: category,
      severity: severity,
      title: title,
      description: description,
      status: status ?? this.status,
      holdProjectPayouts: holdProjectPayouts ?? this.holdProjectPayouts,
      responses: responses ?? this.responses,
      createdAt: createdAt,
    );
  }
}

class MobileCommunicationState {
  const MobileCommunicationState({
    this.messages = const <MobileChatMessage>[],
    this.notifications = const <MobileNotificationItem>[],
    this.disputes = const <MobileDisputeItem>[],
  });

  final List<MobileChatMessage> messages;
  final List<MobileNotificationItem> notifications;
  final List<MobileDisputeItem> disputes;

  int get unreadNotificationCount =>
      notifications.where((n) => !n.isRead).length;

  bool get hasActivePayoutHold => disputes.any(
        (d) =>
            d.holdProjectPayouts &&
            d.status != 'resolved' &&
            d.status != 'closed',
      );
}

class MobileCommunicationController
    extends StateNotifier<MobileCommunicationState> {
  MobileCommunicationController()
      : super(
          MobileCommunicationState(
            notifications: <MobileNotificationItem>[
              MobileNotificationItem(
                id: 'ntf_welcome',
                category: 'project',
                title: 'Project Communications & Dispute Protection Ready',
                body:
                    'Message your assigned professionals and raise formal disputes with Vault evidence.',
                isSandbox: true,
                isRead: false,
                createdAt: DateTime.now(),
              ),
            ],
          ),
        );

  void sendProjectMessage({
    required String projectId,
    required String body,
    String? attachmentFilename,
  }) {
    final trimmed = body.trim();
    if (trimmed.isEmpty) {
      throw ArgumentError('Message body cannot be empty.');
    }
    final msg = MobileChatMessage(
      id: 'msg_${DateTime.now().microsecondsSinceEpoch}',
      projectId: projectId,
      senderName: 'You (Investor)',
      isMine: true,
      body: trimmed,
      createdAt: DateTime.now(),
      attachmentFilename: attachmentFilename,
    );
    state = MobileCommunicationState(
      messages: <MobileChatMessage>[...state.messages, msg],
      notifications: state.notifications,
      disputes: state.disputes,
    );
  }

  void markNotificationRead(String notificationId) {
    state = MobileCommunicationState(
      messages: state.messages,
      notifications: state.notifications
          .map((n) => n.id == notificationId ? n.copyWith(isRead: true) : n)
          .toList(),
      disputes: state.disputes,
    );
  }

  void markAllNotificationsRead() {
    state = MobileCommunicationState(
      messages: state.messages,
      notifications:
          state.notifications.map((n) => n.copyWith(isRead: true)).toList(),
      disputes: state.disputes,
    );
  }

  MobileDisputeItem openDispute({
    required String category,
    required String severity,
    required String title,
    required String description,
    required bool holdProjectPayouts,
  }) {
    if (title.trim().length < 5 || description.trim().length < 15) {
      throw ArgumentError(
        'Dispute title (>=5 chars) and description (>=15 chars) are required.',
      );
    }
    final numIdx = state.disputes.length + 1;
    final dispute = MobileDisputeItem(
      id: 'dsp_${DateTime.now().microsecondsSinceEpoch}',
      disputeNumber: 'DSP-NG-${numIdx.toString().padLeft(4, '0')}',
      category: category,
      severity: severity,
      title: title.trim(),
      description: description.trim(),
      status: 'open',
      holdProjectPayouts: holdProjectPayouts,
      responses: const <String>[],
      createdAt: DateTime.now(),
    );
    final ntf = MobileNotificationItem(
      id: 'ntf_${DateTime.now().microsecondsSinceEpoch}',
      category: 'dispute',
      title: 'Dispute ${dispute.disputeNumber} filed',
      body: dispute.title,
      isSandbox: true,
      isRead: false,
      createdAt: DateTime.now(),
    );
    state = MobileCommunicationState(
      messages: state.messages,
      notifications: <MobileNotificationItem>[ntf, ...state.notifications],
      disputes: <MobileDisputeItem>[dispute, ...state.disputes],
    );
    return dispute;
  }

  void addDisputeResponse(String disputeId, String body) {
    final trimmed = body.trim();
    if (trimmed.length < 3) {
      throw ArgumentError('Response must be at least 3 characters.');
    }
    state = MobileCommunicationState(
      messages: state.messages,
      notifications: state.notifications,
      disputes: state.disputes
          .map(
            (d) => d.id == disputeId
                ? d.copyWith(responses: <String>[...d.responses, trimmed])
                : d,
          )
          .toList(),
    );
  }
}

final mobileCommunicationProvider = StateNotifierProvider<
    MobileCommunicationController, MobileCommunicationState>(
  (ref) => MobileCommunicationController(),
);
