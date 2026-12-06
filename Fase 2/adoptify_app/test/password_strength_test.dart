import 'package:flutter_test/flutter_test.dart';

import 'package:adoptify_app/features/auth/password_strength.dart';

import 'fake_api.dart';
import 'login_test.dart' as login;

// Contraseña segura (HU-AN): mismas reglas que la API.
void main() {
  group('validateNewPassword', () {
    test('acepta una contraseña con mayúscula, minúscula, número y símbolo', () {
      for (final ok in ['ClaveSegura123!', 'Aa1!aaaa', 'Ñandú-2026x', 'con_Guion_bajo9']) {
        expect(validateNewPassword(ok), isNull, reason: ok);
      }
    });

    test('nombra exactamente lo que falta', () {
      expect(validateNewPassword('clavesegura123!'), 'La contraseña debe incluir al menos una mayúscula.');
      expect(validateNewPassword('CLAVESEGURA123!'), 'La contraseña debe incluir al menos una minúscula.');
      expect(validateNewPassword('ClaveSegura!!!!'), 'La contraseña debe incluir al menos un número.');
      expect(validateNewPassword('ClaveSegura1234'), 'La contraseña debe incluir al menos un símbolo.');
      expect(validateNewPassword('clavesegura'), 'La contraseña debe incluir al menos una mayúscula, un número, un símbolo.');
    });

    test('el largo se revisa antes que el resto', () {
      expect(validateNewPassword('Ab1!'), 'La contraseña debe tener al menos 8 caracteres.');
      expect(validateNewPassword(''), 'La contraseña debe tener al menos 8 caracteres.');
      expect(validateNewPassword('Ñ' * 40 + 'a1!'), contains('demasiado larga'));
    });

    test('un espacio no cuenta como símbolo', () {
      expect(validateNewPassword('Clave Segura 123'), 'La contraseña debe incluir al menos un símbolo.');
    });
  });

  group('passwordLevel', () {
    test('débil si falta algún requisito, media si cumple todo, fuerte desde 12 caracteres', () {
      expect(passwordLevel(''), PasswordLevel.weak);
      expect(passwordLevel('clavesegura123!'), PasswordLevel.weak);
      expect(passwordLevel('Abcdef1!'), PasswordLevel.medium);
      expect(passwordLevel('Abcdefghij1!'), PasswordLevel.strong);
    });
  });

  testWidgets('al registrarse se muestra el indicador y se rechaza una contraseña débil sin llamar a la API', (tester) async {
    final api = FakeApi(loggedIn: false);
    await login.openLogin(tester, api);
    expect(find.text('Seguridad: escribe una contraseña'), findsNothing); // al iniciar sesión no aparece

    await login.tapVisible(tester, find.text('Regístrate'));
    expect(find.text('Seguridad: escribe una contraseña'), findsOneWidget);

    await tester.enterText(login.field('Tu nombre'), 'Ana Prueba');
    await tester.enterText(login.field('12.345.678-5'), '12.345.678-5');
    await tester.enterText(login.field('tucorreo@ejemplo.cl'), 'ana@ejemplo.cl');
    await tester.enterText(login.field('Crea una contraseña segura'), 'clavedebil1');
    await login.submit(tester, 'Crear cuenta');

    expect(find.text('La contraseña debe incluir al menos una mayúscula, un símbolo.'), findsOneWidget);
    expect(api.requests.where((r) => r.url.path == '/auth/register'), isEmpty);
  });
}
