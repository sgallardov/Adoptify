import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:shared_preferences/shared_preferences.dart';

import 'package:adoptify_app/app/app.dart';
import 'package:adoptify_app/shared/widgets/nav_icons.dart';

import 'fake_api.dart';

// Los íconos de la barra inferior, de izquierda a derecha
List<NavIcon> barIcons(WidgetTester tester) {
  double left(Element element) => (element.renderObject! as RenderBox).localToGlobal(Offset.zero).dx;
  final elements = find.byType(NavIcon).evaluate().toList()..sort((a, b) => left(a).compareTo(left(b)));
  return [for (final element in elements) element.widget as NavIcon];
}

void main() {
  setUp(() => SharedPreferences.setMockInitialValues({}));

  testWidgets('la barra del adoptante usa los íconos propios y marca solo la pestaña activa', (tester) async {
    await tester.pumpWidget(AdoptifyApp(auth: FakeApi().auth));
    await tester.pumpAndSettle();

    final icons = barIcons(tester);
    expect(icons.map((icon) => icon.glyph), [
      NavGlyph.foundations,
      NavGlyph.messages,
      NavGlyph.map,
      NavGlyph.connect,
      NavGlyph.profile,
    ]);
    // El adoptante entra al Mapa: es la única pestaña activa
    expect(icons.where((icon) => icon.active).map((icon) => icon.glyph), [NavGlyph.map]);

    await tester.tap(find.text('Perfil'));
    await tester.pumpAndSettle();
    expect(barIcons(tester).where((icon) => icon.active).map((icon) => icon.glyph), [NavGlyph.profile]);
  });

  testWidgets('la barra de la fundación reutiliza los mismos íconos', (tester) async {
    await tester.pumpWidget(AdoptifyApp(auth: FakeApi(asFoundation: true).auth));
    await tester.pumpAndSettle();

    final icons = barIcons(tester);
    expect(icons.map((icon) => icon.glyph), [
      NavGlyph.foundations,
      NavGlyph.map,
      NavGlyph.messages,
      NavGlyph.profile,
    ]);
    expect(icons.where((icon) => icon.active).map((icon) => icon.glyph), [NavGlyph.foundations]);
  });

  testWidgets('los íconos se dibujan sin errores en modo oscuro', (tester) async {
    await tester.pumpWidget(
      MaterialApp(
        theme: ThemeData.dark(),
        home: Scaffold(
          body: Row(
            children: [
              for (final glyph in NavGlyph.values) ...[
                NavIcon(glyph, color: Colors.white),
                NavIcon(glyph, color: Colors.white, active: true),
              ],
            ],
          ),
        ),
      ),
    );
    expect(tester.takeException(), isNull);
    expect(find.byType(NavIcon), findsNWidgets(NavGlyph.values.length * 2));
  });
}
