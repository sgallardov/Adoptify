import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';

import 'package:adoptify_app/features/auth/rut.dart';

import 'fake_api.dart';
import 'login_test.dart' as login;

// RUT con dígito verificador (módulo 11): mismas reglas que la API.
void main() {
  group('validateRut', () {
    test('acepta RUT válidos con o sin puntos y la K en mayúscula o minúscula', () {
      for (final ok in ['12.345.678-5', '12345678-5', '11.111.111-1', '6.000.000-K', '6000000-k', '1000013-0']) {
        expect(validateRut(ok), isNull, reason: ok);
      }
    });

    test('calcula el 0 cuando da 11 y la K cuando da 10', () {
      expect(rutCheckDigit('1000013'), '0');
      expect(rutCheckDigit('1000005'), 'K');
      expect(rutCheckDigit('12345678'), '5');
    });

    test('rechaza un dígito verificador incorrecto', () {
      for (final bad in ['12.345.678-9', '12345678-K', '1000013-1']) {
        expect(validateRut(bad), 'El RUT no es válido: revisa el dígito verificador', reason: bad);
      }
    });

    test('mantiene los mensajes de vacío y de formato', () {
      expect(validateRut(''), 'Ingresa tu RUT');
      expect(validateRut('12345678'), 'Formato de RUT inválido. Usa 12.345.678-5 o 12345678-5');
    });
  });

  testWidgets('al registrarse con un dígito verificador incorrecto avisa y no llama a la API', (tester) async {
    final api = FakeApi(loggedIn: false);
    await login.openLogin(tester, api);
    await login.tapVisible(tester, find.text('Regístrate'));

    await tester.enterText(login.field('Tu nombre'), 'Ana Prueba');
    await tester.enterText(login.field('12.345.678-5'), '12.345.678-9');
    await tester.enterText(login.field('tucorreo@ejemplo.cl'), 'ana@ejemplo.cl');
    await tester.enterText(login.field('Crea una contraseña segura'), 'ClaveSegura123!');
    await login.submit(tester, 'Crear cuenta');

    expect(find.text('El RUT no es válido: revisa el dígito verificador'), findsOneWidget);
    expect(api.requests.where((r) => r.url.path == '/auth/register'), isEmpty);
    expect(find.byType(TextFormField), findsWidgets);
  });
}
