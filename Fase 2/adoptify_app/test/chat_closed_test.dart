import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';

import 'package:adoptify_app/app/app.dart';

import 'fake_api.dart';

// Chat cerrado al rechazar una postulación (HU-AJ): historial en solo lectura con el aviso

Future<void> openChat(WidgetTester tester, FakeApi api, {String title = 'Fundación Patitas'}) async {
  await tester.pumpWidget(AdoptifyApp(auth: api.auth));
  await tester.pumpAndSettle();
  await tester.tap(find.text('Mensajes').last);
  await tester.pumpAndSettle();
  await tester.tap(find.text(title));
  await tester.pumpAndSettle();
}

void main() {
  testWidgets('un chat abierto deja escribir y no muestra el aviso', (tester) async {
    await openChat(tester, FakeApi());
    expect(find.byType(TextField), findsOneWidget);
    expect(find.text('Conversación cerrada'), findsNothing);
  });

  testWidgets('la lista marca el chat cerrado', (tester) async {
    final api = FakeApi()..closeConversation(5);
    await tester.pumpWidget(AdoptifyApp(auth: api.auth));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Mensajes'));
    await tester.pumpAndSettle();
    expect(find.text('Cerrada'), findsOneWidget);
  });

  testWidgets('un chat cerrado muestra el historial en solo lectura con el aviso', (tester) async {
    final api = FakeApi()..closeConversation(5);
    await openChat(tester, api);
    expect(find.text('¡Hola Matías! ¿Te gustaría conocer a Luna?'), findsOneWidget);
    expect(find.text('Conversación cerrada'), findsOneWidget);
    expect(find.byType(TextField), findsNothing);
  });

  testWidgets('un chat cerrado no muestra los botones del cuestionario pendiente', (tester) async {
    final api = FakeApi();
    api.startQuestionnaire(5, 1);
    api.closeConversation(5);
    await openChat(tester, api);
    expect(find.text('Conversación cerrada'), findsOneWidget);
    expect(find.text('Casa'), findsNothing);
  });

  testWidgets('si se cierra con el chat abierto, al enviar aparece el aviso', (tester) async {
    final api = FakeApi();
    await openChat(tester, api);
    api.closeConversation(5);

    await tester.enterText(find.byType(TextField), '¿Puedo ir el sábado?');
    await tester.pump();
    await tester.tap(find.byTooltip('Enviar mensaje'));
    await tester.pumpAndSettle();
    expect(find.text(FakeApi.chatClosedDetail), findsOneWidget);
    expect(find.text('Conversación cerrada'), findsOneWidget);
    expect(find.byType(TextField), findsNothing);
    // El mensaje rechazado no se agrega al historial
    expect(find.text('¿Puedo ir el sábado?'), findsNothing);
  });

  testWidgets('la fundación también ve el chat cerrado en solo lectura', (tester) async {
    final api = FakeApi(asFoundation: true)..closeConversation(5);
    await openChat(tester, api, title: 'Matías Adoptante');
    expect(find.text('Conversación cerrada'), findsOneWidget);
    expect(find.byType(TextField), findsNothing);
  });
}
