import 'package:dph_investor_mobile/core/utils/decimal_money.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  group('DecimalMoney fixed-point arithmetic', () {
    test('preserves exact decimal addition without floating-point drift', () {
      final a = DecimalMoney.parse('0.1000', 'NGN');
      final b = DecimalMoney.parse('0.2000', 'NGN');
      final total = a + b;
      expect(total.format(fractionDigits: 4), '₦0.3000');
      expect(total.format(fractionDigits: 2), '₦0.30');
    });

    test('rejects cross-currency mixing', () {
      final ngn = DecimalMoney.parse('5000.00', 'NGN');
      final usd = DecimalMoney.parse('5000.00', 'USD');
      expect(() => ngn + usd, throwsArgumentError);
    });
  });
}
