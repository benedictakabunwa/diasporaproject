import 'package:flutter_riverpod/flutter_riverpod.dart';
import '../../core/utils/decimal_money.dart';

class MobileProjectRequestItem {
  const MobileProjectRequestItem({
    required this.id,
    required this.categorySlug,
    required this.categoryName,
    required this.stateCode,
    required this.locality,
    required this.title,
    required this.budget,
    required this.status,
  });

  final String id;
  final String categorySlug;
  final String categoryName;
  final String stateCode;
  final String locality;
  final String title;
  final DecimalMoney budget;
  final String status;
}

class MobileProjectsState {
  const MobileProjectsState({
    this.requests = const <MobileProjectRequestItem>[],
  });

  final List<MobileProjectRequestItem> requests;
}

class MobileProjectsController extends StateNotifier<MobileProjectsState> {
  MobileProjectsController() : super(const MobileProjectsState());

  void submitProjectRequest({
    required String categorySlug,
    required String categoryName,
    required String stateCode,
    required String locality,
    required String title,
    required String decimalBudget,
    required String currencyCode,
  }) {
    final parsedBudget = DecimalMoney.parse(decimalBudget, currencyCode);
    final next = MobileProjectRequestItem(
      id: 'req_${DateTime.now().microsecondsSinceEpoch}',
      categorySlug: categorySlug,
      categoryName: categoryName,
      stateCode: stateCode,
      locality: locality,
      title: title,
      budget: parsedBudget,
      status: 'submitted',
    );
    state = MobileProjectsState(requests: <MobileProjectRequestItem>[next, ...state.requests]);
  }
}

final mobileProjectsProvider =
    StateNotifierProvider<MobileProjectsController, MobileProjectsState>(
  (ref) => MobileProjectsController(),
);
