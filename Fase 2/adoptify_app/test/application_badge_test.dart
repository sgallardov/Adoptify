import 'package:flutter_test/flutter_test.dart';
import 'package:shared_preferences/shared_preferences.dart';

import 'package:adoptify_app/app/app.dart';

import 'fake_api.dart';

// HU-AX: los favoritos de Conecta y la ficha del animal muestran si ya postulé
const _profile = {
  'housing_type': 'departamento',
  'has_kids': 'no',
  'has_pets': 'no',
  'hours_alone': '2_5',
  'wanted_species': ['perro'],
  'wanted_sizes': ['mediano'],
  'wanted_ages': <String>[],
  'accepts_follow_up': true,
};

Map<String, dynamic> _application(String status) => {
      'id': 1,
      'animal_id': 7,
      'animal_name': 'Luna',
      'animal_photo_url': null,
      'foundation_name': 'Fundación Patitas',
      'status': status,
      'created_at': '2026-12-01T10:00:00Z',
    };

FakeApi _api() => FakeApi()
  ..adoptionProfile = Map<String, dynamic>.of(_profile)
  ..favorites.add(7);

Future<void> _openFavorites(WidgetTester tester, FakeApi api) async {
  await tester.pumpWidget(AdoptifyApp(auth: api.auth));
  await tester.pumpAndSettle();
  await tester.tap(find.text('Conecta'));
  await tester.pumpAndSettle();
  await tester.tap(find.byTooltip('Mis favoritos'));
  await tester.pumpAndSettle();
}

void main() {
  setUp(() => SharedPreferences.setMockInitialValues({}));

  testWidgets('sin postulación el favorito no tiene etiqueta y la ficha ofrece postular', (tester) async {
    await _openFavorites(tester, _api());
    expect(find.text('Luna'), findsOneWidget);
    expect(find.text('Postulación enviada'), findsNothing);

    await tester.tap(find.text('Luna'));
    await tester.pumpAndSettle();
    expect(find.text('Postular a adoptar'), findsOneWidget);
  });

  testWidgets('con postulación el favorito y la ficha dicen "Postulación enviada" y no se puede postular de nuevo', (tester) async {
    await _openFavorites(tester, _api()..myApplications = [_application('submitted')]);
    expect(find.text('Postulación enviada'), findsOneWidget);

    await tester.tap(find.text('Luna'));
    await tester.pumpAndSettle();
    expect(find.text('Postulación enviada'), findsOneWidget);
    expect(find.text('Postular a adoptar'), findsNothing);
  });

  testWidgets('la etiqueta muestra si la postulación fue aprobada o no', (tester) async {
    await _openFavorites(tester, _api()..myApplications = [_application('approved')]);
    expect(find.text('Postulación aprobada'), findsOneWidget);
  });

  testWidgets('al postular desde la ficha, la ficha y el favorito pasan a "Postulación enviada"', (tester) async {
    final api = _api();
    await _openFavorites(tester, api);
    await tester.tap(find.text('Luna'));
    await tester.pumpAndSettle();

    await tester.tap(find.text('Postular a adoptar'));
    await tester.pumpAndSettle();
    await tester.ensureVisible(find.text('Enviar postulación'));
    await tester.tap(find.text('Enviar postulación'));
    await tester.pumpAndSettle();
    expect(api.myApplications, hasLength(1));
    expect(find.text('Postular a adoptar'), findsNothing);
    expect(find.text('Postulación enviada'), findsOneWidget);

    await tester.tap(find.byTooltip('Volver'));
    await tester.pumpAndSettle();
    expect(find.text('Mis favoritos'), findsOneWidget);
    expect(find.text('Postulación enviada'), findsOneWidget);
  });

  testWidgets('si la postulación se retira, la etiqueta desaparece al volver a favoritos', (tester) async {
    final api = _api()..myApplications = [_application('submitted')];
    await _openFavorites(tester, api);
    expect(find.text('Postulación enviada'), findsOneWidget);

    api.myApplications.clear();
    await tester.tap(find.text('Luna'));
    await tester.pumpAndSettle();
    expect(find.text('Postular a adoptar'), findsOneWidget);
    await tester.tap(find.byTooltip('Volver'));
    await tester.pumpAndSettle();
    expect(find.text('Postulación enviada'), findsNothing);
  });
}
