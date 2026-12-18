class DphAppConfig {
  const DphAppConfig({
    this.apiBaseUrl = const String.fromEnvironment(
      'DPH_API_BASE_URL',
      defaultValue: 'http://10.0.2.2:8000/api/v1',
    ),
    this.environmentBadge = const String.fromEnvironment(
      'DPH_ENV_BADGE',
      defaultValue: 'SANDBOX',
    ),
    this.initialCountryIso = 'NG',
    this.defaultCurrencyCode = 'NGN',
    this.livePaymentsEnabled = false,
  });

  final String apiBaseUrl;
  final String environmentBadge;
  final String initialCountryIso;
  final String defaultCurrencyCode;
  final bool livePaymentsEnabled;
}
