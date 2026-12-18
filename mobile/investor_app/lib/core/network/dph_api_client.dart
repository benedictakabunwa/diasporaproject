import 'package:dio/dio.dart';
import '../config/app_config.dart';
import '../storage/secure_token_storage.dart';

class DphApiClient {
  DphApiClient({
    required DphAppConfig config,
    required SecureTokenStorage tokenStorage,
    Dio? dio,
  }) : _dio = dio ??
            Dio(
              BaseOptions(
                baseUrl: config.apiBaseUrl,
                connectTimeout: const Duration(seconds: 15),
                receiveTimeout: const Duration(seconds: 20),
                headers: const <String, String>{'Accept': 'application/json'},
              ),
            ) {
    _dio.interceptors.add(
      InterceptorsWrapper(
        onRequest: (RequestOptions options, RequestInterceptorHandler handler) async {
          final token = await tokenStorage.readAccessToken();
          if (token != null && token.isNotEmpty) {
            options.headers['Authorization'] = 'Bearer $token';
          }
          options.headers.putIfAbsent(
            'X-Request-ID',
            () => 'req_mob_${DateTime.now().microsecondsSinceEpoch}',
          );
          handler.next(options);
        },
      ),
    );
  }

  final Dio _dio;

  Future<Response<Map<String, dynamic>>> getSystemInfo() {
    return _dio.get<Map<String, dynamic>>('/system/info');
  }

  Future<Response<Map<String, dynamic>>> postFinancialMutation(
    String path, {
    required String idempotencyKey,
    required Map<String, dynamic> data,
  }) {
    if (idempotencyKey.trim().isEmpty) {
      throw ArgumentError('Idempotency-Key is mandatory for financial operations.');
    }
    return _dio.post<Map<String, dynamic>>(
      path,
      data: data,
      options: Options(headers: <String, String>{'Idempotency-Key': idempotencyKey}),
    );
  }
}
