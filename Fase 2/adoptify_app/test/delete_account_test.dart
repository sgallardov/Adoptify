import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';

import 'package:adoptify_app/app/theme.dart';

import 'account_test.dart' show openProfile, tapVisible;
import 'fake_api.dart';

// Eliminar la cuenta desde el Perfil: confirmación con contraseña, cierre de sesión y vuelta al login.

Future<void> openDialog(WidgetTester tester, FakeApi api) async {
  await openProfile(tester, api);
  await tapVisible(tester, find.widgetWithText(TextButton, 'Eliminar cuenta'));
}

Future<void> confirm(WidgetTester tester, String password) async {
  await tester.enterText(find.byKey(const ValueKey('delete-account-password')), password);
  await tester.pump();
  await tapVisible(tester, find.widgetWithText(FilledButton, 'Eliminar cuenta'));
}

Iterable<dynamic> deleteRequests(FakeApi api) =>
    api.requests.where((r) => r.method == 'DELETE' && r.url.path == '/users/me');

void main() {
  testWidgets('la opción va al final del Perfil, en color de alerta', (tester) async {
    final api = FakeApi();
    await openProfile(tester, api);

    final option = find.widgetWithText(TextButton, 'Eliminar cuenta');
    await tester.ensureVisible(option);
    await tester.pumpAndSettle();
    // Debajo de "Cerrar sesión", separada del resto
    expect(tester.getTopLeft(option).dy, greaterThan(tester.getTopLeft(find.text('Cerrar sesión')).dy));
    final context = tester.element(option);
    final style = tester.widget<TextButton>(option).style!;
    expect(style.foregroundColor!.resolve({}), context.colors.reportText);
  });

  testWidgets('el diálogo explica qué se borra y cancelar no borra nada', (tester) async {
    final api = FakeApi();
    await openDialog(tester, api);

    expect(find.text('¿Eliminar tu cuenta?'), findsOneWidget);
    expect(find.textContaining('los reportes que publicaste'), findsOneWidget);
    expect(find.textContaining('No se puede deshacer'), findsOneWidget);

    await tapVisible(tester, find.text('Cancelar'));
    expect(find.byType(AlertDialog), findsNothing);
    expect(deleteRequests(api), isEmpty);
    expect(api.storage.token, validToken);
  });

  testWidgets('pide la contraseña antes de enviar', (tester) async {
    final api = FakeApi();
    await openDialog(tester, api);
    await tapVisible(tester, find.widgetWithText(FilledButton, 'Eliminar cuenta'));

    expect(find.text('Escribe tu contraseña para confirmar.'), findsOneWidget);
    expect(deleteRequests(api), isEmpty);
  });

  testWidgets('con una contraseña incorrecta muestra el error y la sesión sigue abierta', (tester) async {
    final api = FakeApi();
    await openDialog(tester, api);
    await confirm(tester, 'NoEsLaClave1!');

    expect(find.text('La contraseña no es correcta.'), findsOneWidget);
    expect(find.byType(AlertDialog), findsOneWidget);
    expect(api.accountDeleted, isFalse);
    expect(api.storage.token, validToken);
  });

  testWidgets('con la contraseña correcta borra la cuenta, cierra la sesión y vuelve al login', (tester) async {
    final api = FakeApi();
    await openDialog(tester, api);
    await confirm(tester, 'Adoptante2026');

    expect(jsonDecode(deleteRequests(api).single.body), {'password': 'Adoptante2026'});
    expect(api.accountDeleted, isTrue);
    expect(api.storage.token, isNull);
    expect(find.byType(AlertDialog), findsNothing);
    expect(find.text('Eliminamos tu cuenta y tus datos.'), findsOneWidget);
    expect(find.text('Hola de nuevo'), findsOneWidget);
  });
}
