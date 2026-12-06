import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';

import 'package:adoptify_app/app/app.dart';
import 'package:adoptify_app/shared/widgets/unread_badge.dart';

import 'fake_api.dart';

// Contador +n de mensajes no leídos: en la pestaña Mensajes de la barra y en cada chat de la lista

Future<void> openApp(WidgetTester tester, FakeApi api) async {
  await tester.pumpWidget(AdoptifyApp(auth: api.auth));
  await tester.pumpAndSettle();
}

Future<void> openMessagesTab(WidgetTester tester) async {
  await tester.tap(find.text('Mensajes'));
  await tester.pumpAndSettle();
}

void main() {
  test('el contador dice +n, no aparece sin mensajes nuevos y se queda en +99', () {
    expect(unreadBadgeText(0), isNull);
    expect(unreadBadgeText(-2), isNull);
    expect(unreadBadgeText(1), '+1');
    expect(unreadBadgeText(12), '+12');
    expect(unreadBadgeText(150), '+99');
    expect(unreadLabel(1), '1 mensaje sin leer');
    expect(unreadLabel(4), '4 mensajes sin leer');
  });

  testWidgets('sin mensajes nuevos no hay contador', (tester) async {
    await openApp(tester, FakeApi());
    await openMessagesTab(tester);
    expect(find.byWidgetPredicate((w) => w is Text && (w.data ?? '').startsWith('+')), findsNothing);
  });

  testWidgets('la barra muestra el total y la lista el de cada chat', (tester) async {
    final api = FakeApi()
      ..foundationWrites(5, 'Te esperamos el sábado.')
      ..foundationWrites(5, 'Trae tu carnet, por favor.');
    final semantics = tester.ensureSemantics();
    await openApp(tester, api);
    expect(find.text('+2'), findsOneWidget);
    expect(find.bySemanticsLabel(RegExp('Mensajes, 2 mensajes sin leer')), findsOneWidget);

    await openMessagesTab(tester);
    // Uno en la barra y otro en el chat de Fundación Patitas
    expect(find.text('+2'), findsNWidgets(2));
    semantics.dispose();
  });

  testWidgets('al abrir el chat el contador vuelve a 0', (tester) async {
    final api = FakeApi()..foundationWrites(5, 'Te esperamos el sábado.');
    await openApp(tester, api);
    await openMessagesTab(tester);
    expect(find.text('+1'), findsNWidgets(2));

    await tester.tap(find.text('Fundación Patitas'));
    await tester.pumpAndSettle();
    await tester.pageBack();
    await tester.pumpAndSettle();
    expect(find.text('+1'), findsNothing);
    expect(api.unreadCount(5, asFoundation: false), 0);
  });

  testWidgets('un mensaje nuevo aparece en el contador sin recargar', (tester) async {
    final api = FakeApi();
    await openApp(tester, api);
    expect(find.text('+1'), findsNothing);
    api.foundationWrites(5, '¿Sigues interesado en Luna?');
    await tester.pump(const Duration(seconds: 15));
    await tester.pumpAndSettle();
    expect(find.text('+1'), findsOneWidget);
  });

  testWidgets('la fundación ve el contador de lo que escriben los adoptantes', (tester) async {
    final api = FakeApi(asFoundation: true);
    api.chatMessages[5]!.add({'id': 300, 'body': '¡Hola! Me interesa Luna', 'created_at': '2026-11-15T12:10:00Z',
      'from_foundation': false});
    await openApp(tester, api);
    expect(find.text('+1'), findsOneWidget);
    // Lo que escribe la propia fundación no cuenta
    api.foundationWrites(5, 'Hola, Matías');
    await tester.pump(const Duration(seconds: 15));
    await tester.pumpAndSettle();
    expect(find.text('+1'), findsOneWidget);
  });
}
