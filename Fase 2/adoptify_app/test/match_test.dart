import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:go_router/go_router.dart';
import 'package:shared_preferences/shared_preferences.dart';

import 'package:adoptify_app/app/app.dart';

import 'fake_api.dart';

// FakeApi() ya parte con la sesión de Matías iniciada (login obligatorio)
Future<void> openMatch(WidgetTester tester, FakeApi api) async {
  await tester.pumpWidget(AdoptifyApp(auth: api.auth));
  await tester.pumpAndSettle();
  await tester.tap(find.text('Conecta'));
  await tester.pumpAndSettle();
}

void main() {
  setUp(() => SharedPreferences.setMockInitialValues({}));

  testWidgets('sin sesión no se llega a Conecta: la app abre en el login', (tester) async {
    // Login obligatorio: sin sesión no hay barra inferior ni pestaña Conecta
    await tester.pumpWidget(AdoptifyApp(auth: FakeApi(loggedIn: false).auth));
    await tester.pumpAndSettle();
    expect(find.text('Hola de nuevo'), findsOneWidget);
    expect(find.text('Conecta'), findsNothing);
  });

  testWidgets('la pestaña se llama Conecta, vive en /conecta y /match redirige', (tester) async {
    final api = FakeApi();
    await openMatch(tester, api);
    expect(find.widgetWithText(AppBar, 'Conecta'), findsOneWidget);
    final router = GoRouter.of(tester.element(find.byType(AppBar)));
    expect(router.state.matchedLocation, '/conecta');

    router.go('/mapa');
    await tester.pumpAndSettle();
    router.go('/match');
    await tester.pumpAndSettle();
    expect(router.state.matchedLocation, '/conecta');
    expect(find.widgetWithText(AppBar, 'Conecta'), findsOneWidget);
  });

  testWidgets('sin "Quiero adoptar" invita a completarlo en el perfil', (tester) async {
    await openMatch(tester, FakeApi());
    expect(find.text('Cuéntanos qué buscas'), findsOneWidget);

    await tester.tap(find.text('Ir a mi perfil'));
    await tester.pumpAndSettle();
    expect(find.text('Quiero adoptar'), findsOneWidget);
  });

  testWidgets('muestra las tarjetas por compatibilidad, sin zona, y avanza al pasar o dar me gusta', (tester) async {
    final api = FakeApi()
      ..adoptionProfile = {
        'housing_type': 'departamento',
        'has_kids': 'no',
        'has_pets': 'no',
        'hours_alone': '2_5',
        'wanted_species': ['perro'],
        'wanted_sizes': ['mediano'],
        'wanted_ages': <String>[],
        'accepts_follow_up': true,
      };
    await openMatch(tester, api);

    expect(find.text('Luna'), findsOneWidget);
    expect(find.text('100 % compatible'), findsOneWidget);
    expect(find.textContaining('Zona'), findsNothing);

    await tester.tap(find.byTooltip('Me gusta'));
    await tester.pumpAndSettle();
    expect(find.text('Thor'), findsOneWidget);

    await tester.tap(find.byTooltip('Pasar'));
    await tester.pumpAndSettle();
    expect(find.text('No quedan más peludos por ver'), findsOneWidget);
    expect(find.text('Guardaste 1 en favoritos. Descartaste 1.'), findsOneWidget);
    expect(find.byIcon(Icons.pets), findsOneWidget);
  });

  testWidgets('al deslizar se ve detrás la siguiente mascota difuminada y al soltar del todo queda nítida', (tester) async {
    final api = FakeApi()
      ..adoptionProfile = {
        'housing_type': 'departamento',
        'has_kids': 'no',
        'has_pets': 'no',
        'hours_alone': '2_5',
        'wanted_species': ['perro'],
        'wanted_sizes': ['mediano'],
        'wanted_ages': <String>[],
        'accepts_follow_up': true,
      };
    await openMatch(tester, api);
    final blur = find.byKey(const ValueKey('next-card-blur'));
    double sigma() => (tester.widget<ImageFiltered>(blur).imageFilter as dynamic).sigmaX as double;

    // Quieta: la siguiente (Thor) no se ve
    expect(find.text('Luna'), findsOneWidget);
    expect(find.text('Thor'), findsNothing);

    // A mitad del gesto: Thor aparece detrás, difuminado
    final gesture = await tester.startGesture(tester.getCenter(find.text('Luna')));
    await gesture.moveBy(const Offset(60, 0));
    await tester.pump();
    expect(find.text('Thor'), findsOneWidget);
    final halfway = sigma();
    expect(halfway, greaterThan(0));

    // Más lejos, menos difuminado
    await gesture.moveBy(const Offset(80, 0));
    await tester.pump();
    expect(sigma(), lessThan(halfway));

    // Al soltar del todo, Thor pasa a ser la tarjeta actual, sin difuminar
    await gesture.moveBy(const Offset(400, 0));
    await gesture.up();
    await tester.pumpAndSettle();
    expect(find.text('Luna'), findsNothing);
    expect(find.text('Thor'), findsOneWidget);
    expect(blur, findsNothing); // Thor es la última: no queda nada detrás
    expect(api.favorites, contains(luna['id'])); // deslizar a la derecha es "me gusta"
  });

  testWidgets('el corazón guarda el favorito y se ve en Mis favoritos, donde se puede quitar', (tester) async {
    final api = FakeApi()
      ..adoptionProfile = {
        'housing_type': 'departamento',
        'has_kids': 'no',
        'has_pets': 'no',
        'hours_alone': '2_5',
        'wanted_species': ['perro'],
        'wanted_sizes': ['mediano'],
        'wanted_ages': <String>[],
        'accepts_follow_up': true,
      };
    await openMatch(tester, api);

    await tester.tap(find.byTooltip('Me gusta'));
    await tester.pumpAndSettle();
    expect(api.favorites, {7});

    await tester.tap(find.byTooltip('Mis favoritos'));
    await tester.pumpAndSettle();
    expect(find.text('Luna'), findsOneWidget);

    await tester.tap(find.byTooltip('Quitar de favoritos'));
    await tester.pumpAndSettle();
    expect(api.favorites, isEmpty);
    expect(find.text('Aún no tienes favoritos'), findsOneWidget);
  });
}
