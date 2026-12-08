// Mismas reglas que la API (backend/app/core/rut.py): formato 12.345.678-5 o 12345678-5 y dígito verificador
// (módulo 11). Se revisa antes de enviar el registro; la API vuelve a validarlo.
final _rutFormat = RegExp(r'^(\d{1,2}(?:\.\d{3}){2}|\d{7,8})-[\dkK]$');

// Dígito verificador del cuerpo del RUT (sin puntos): de derecha a izquierda por 2, 3, 4, 5, 6, 7 y vuelta a 2;
// 11 - (suma % 11), donde 11 da 0 y 10 da K.
String rutCheckDigit(String body) {
  var total = 0;
  var factor = 2;
  for (final digit in body.split('').reversed) {
    total += int.parse(digit) * factor;
    factor = factor == 7 ? 2 : factor + 1;
  }
  final result = 11 - total % 11;
  if (result == 11) return '0';
  if (result == 10) return 'K';
  return '$result';
}

String? validateRut(String? value) {
  final rut = (value ?? '').trim();
  if (rut.isEmpty) return 'Ingresa tu RUT';
  if (!_rutFormat.hasMatch(rut)) return 'Formato de RUT inválido. Usa 12.345.678-5 o 12345678-5';
  final parts = rut.replaceAll('.', '').toUpperCase().split('-');
  if (rutCheckDigit(parts[0]) != parts[1]) return 'El RUT no es válido: revisa el dígito verificador';
  return null;
}
