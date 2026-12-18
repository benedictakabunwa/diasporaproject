/// Fixed-point 4-decimal monetary value backed by [BigInt], matching PostgreSQL `NUMERIC(19, 4)`.
/// Floating-point (`double`) arithmetic is strictly prohibited for financial calculations.
class DecimalMoney {
  const DecimalMoney._({
    required this.currencyCode,
    required this.scaledUnits,
  });

  factory DecimalMoney.parse(String decimalString, String currencyCode) {
    final trimmed = decimalString.trim();
    final pattern = RegExp(r'^-?\d+(\.\d{1,4})?$');
    if (!pattern.hasMatch(trimmed)) {
      throw FormatException('Invalid monetary decimal "$decimalString" for $currencyCode');
    }
    final isNegative = trimmed.startsWith('-');
    final unsigned = isNegative ? trimmed.substring(1) : trimmed;
    final parts = unsigned.split('.');
    final whole = BigInt.parse(parts[0]);
    final fracPadded = (parts.length > 1 ? parts[1] : '').padRight(4, '0');
    final frac = BigInt.parse(fracPadded);
    final raw = whole * _scaleFactor + frac;
    return DecimalMoney._(
      currencyCode: currencyCode.toUpperCase(),
      scaledUnits: isNegative ? -raw : raw,
    );
  }

  static final BigInt _scaleFactor = BigInt.from(10000);

  static const Map<String, String> _symbols = <String, String>{
    'NGN': '₦',
    'USD': '\$',
    'GBP': '£',
    'EUR': '€',
    'GHS': 'GH₵',
    'KES': 'KSh ',
    'ZAR': 'R ',
  };

  final String currencyCode;
  final BigInt scaledUnits;

  DecimalMoney operator +(DecimalMoney other) {
    if (currencyCode != other.currencyCode) {
      throw ArgumentError(
        'Cross-currency balance mixing prohibited: $currencyCode vs ${other.currencyCode}',
      );
    }
    return DecimalMoney._(
      currencyCode: currencyCode,
      scaledUnits: scaledUnits + other.scaledUnits,
    );
  }

  String format({int fractionDigits = 2}) {
    assert(fractionDigits == 2 || fractionDigits == 4);
    final isNeg = scaledUnits.isNegative;
    final absVal = isNeg ? -scaledUnits : scaledUnits;
    final whole = absVal ~/ _scaleFactor;
    final rem = (absVal % _scaleFactor).toString().padLeft(4, '0');
    final groupedWhole = whole.toString().replaceAllMapped(
          RegExp(r'(\d{1,3})(?=(\d{3})+(?!\d))'),
          (Match m) => '${m[1]},',
        );
    final symbol = _symbols[currencyCode] ?? '$currencyCode ';
    return '${isNeg ? '-' : ''}$symbol$groupedWhole.${rem.substring(0, fractionDigits)}';
  }
}
