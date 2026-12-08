import 'dart:async';
import 'dart:convert';

import 'package:http/http.dart' as http;

import 'config.dart';
import 'token_storage.dart';

// Error de la API. statusCode es null si no hubo respuesta (sin conexión o timeout).
class ApiException implements Exception {
  ApiException({this.statusCode, this.detail});

  final int? statusCode;
  final Object? detail;
}

// Cliente HTTP de la app: equivalente a services/api.ts del portal.
// Adjunta el token Bearer a cada petición y avisa cuando la sesión deja de ser válida.
class ApiClient {
  ApiClient({required this._tokenStorage, http.Client? httpClient, String? baseUrl})
      : _http = httpClient ?? http.Client(),
        _baseUrl = baseUrl ?? apiUrl;

  final TokenStorage _tokenStorage;
  final http.Client _http;
  final String _baseUrl;
  String? _token;

  // Se llama cuando una petición con token recibe 401 (token vencido o inválido)
  void Function()? onUnauthorized;

  bool get hasToken => _token != null;

  Future<String?> loadToken() async => _token = await _tokenStorage.read();

  Future<void> setToken(String? token) async {
    _token = token;
    await _tokenStorage.write(token);
  }

  Future<dynamic> get(String path, {Map<String, Object>? query}) => _send('GET', path, query: query);

  Future<dynamic> post(String path, Map<String, dynamic> body) => _send('POST', path, body: body);

  Future<dynamic> put(String path, [Map<String, dynamic>? body]) => _send('PUT', path, body: body);

  Future<dynamic> patch(String path, Map<String, dynamic> body) => _send('PATCH', path, body: body);

  // Con cuerpo solo cuando la API lo pide (eliminar la cuenta lleva la contraseña)
  Future<dynamic> delete(String path, [Map<String, dynamic>? body]) => _send('DELETE', path, body: body);

  // Envía un archivo como multipart/form-data en el campo 'file' (POST /uploads)
  Future<dynamic> upload(String path, List<int> bytes, String filename) {
    final request = http.MultipartRequest('POST', Uri.parse('$_baseUrl$path'))
      ..files.add(http.MultipartFile.fromBytes('file', bytes, filename: filename));
    // Una foto tarda más en subir que una petición JSON
    return _dispatch(request, timeout: const Duration(seconds: 30));
  }

  Future<dynamic> _send(String method, String path, {Map<String, dynamic>? body, Map<String, Object>? query}) {
    var uri = Uri.parse('$_baseUrl$path');
    if (query != null) {
      uri = uri.replace(queryParameters: query.map((key, value) => MapEntry(key, '$value')));
    }
    final request = http.Request(method, uri);
    if (body != null) {
      request.headers['Content-Type'] = 'application/json';
      request.body = jsonEncode(body);
    }
    return _dispatch(request);
  }

  Future<dynamic> _dispatch(http.BaseRequest request, {Duration timeout = const Duration(seconds: 10)}) async {
    final token = _token;
    request.headers['Accept'] = 'application/json';
    if (token != null) request.headers['Authorization'] = 'Bearer $token';

    final http.Response response;
    try {
      response = await http.Response.fromStream(await _http.send(request).timeout(timeout));
    } on TimeoutException {
      throw ApiException();
    } on http.ClientException {
      throw ApiException();
    }

    final text = utf8.decode(response.bodyBytes);
    final data = text.isEmpty ? null : jsonDecode(text);
    if (response.statusCode >= 400) {
      if (response.statusCode == 401 && token != null) onUnauthorized?.call();
      throw ApiException(
        statusCode: response.statusCode,
        detail: data is Map<String, dynamic> ? data['detail'] : null,
      );
    }
    return data;
  }
}

// Mensaje para mostrar al usuario, con las mismas reglas que errorMessage() del portal
String errorMessage(Object error, String fallback) {
  if (error is! ApiException) return fallback;
  if (error.statusCode == null) return 'No pudimos conectar con el servidor. Inténtalo nuevamente.';
  final detail = error.detail;
  if (detail is String) return detail;
  // Errores de validación (422): la API envía una lista con mensajes en español; se muestra el primero
  if (detail is List && detail.isNotEmpty && detail.first is Map) {
    final message = (detail.first as Map)['msg'];
    if (message is String && message.isNotEmpty) {
      return message.replaceFirst('Value error, ', '');
    }
  }
  if (error.statusCode == 422) return 'Revisa los datos ingresados.';
  return fallback;
}
