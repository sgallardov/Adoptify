import 'dart:math' as math;
import 'dart:typed_data';

import 'package:flutter/material.dart';

// Íconos propios de la barra inferior: trazo redondeado, dibujados en una grilla de 24 × 24 y escalados al
// tamaño pedido. Se pintan con el color que recibe la pestaña, así siguen el tema y el modo oscuro.
enum NavGlyph { foundations, messages, map, connect, profile }

class NavIcon extends StatelessWidget {
  const NavIcon(this.glyph, {super.key, required this.color, this.size = 24, this.active = false});

  final NavGlyph glyph;
  final Color color;
  final double size;
  // La pestaña activa lleva el trazo un poco más grueso
  final bool active;

  @override
  Widget build(BuildContext context) {
    return SizedBox.square(
      dimension: size,
      child: CustomPaint(painter: _NavIconPainter(glyph, color, active ? 2.2 : 1.8)),
    );
  }
}

class _NavIconPainter extends CustomPainter {
  _NavIconPainter(this.glyph, this.color, this.strokeWidth);

  final NavGlyph glyph;
  final Color color;
  final double strokeWidth;

  @override
  void paint(Canvas canvas, Size size) {
    canvas.scale(size.width / 24, size.height / 24);
    final stroke = Paint()
      ..color = color
      ..style = PaintingStyle.stroke
      ..strokeWidth = strokeWidth
      ..strokeCap = StrokeCap.round
      ..strokeJoin = StrokeJoin.round;
    final fill = Paint()
      ..color = color
      ..style = PaintingStyle.fill;

    switch (glyph) {
      case NavGlyph.foundations:
        _house(canvas, stroke);
      case NavGlyph.messages:
        _bubbles(canvas, stroke);
      case NavGlyph.map:
        _foldedMap(canvas, stroke, fill);
      case NavGlyph.connect:
        _heartWithPaw(canvas, stroke, fill);
      case NavGlyph.profile:
        _person(canvas, stroke);
    }
  }

  // Casa con chimenea y un corazón adentro
  void _house(Canvas canvas, Paint stroke) {
    // Altura del techo derecho en x, para que la chimenea nazca justo sobre él
    double roofY(double x) => 3 + (x - 12) * 8 / 9.5;
    final house = Path()
      ..moveTo(12, 3)
      ..lineTo(15.6, roofY(15.6))
      ..lineTo(15.6, 3.6)
      ..lineTo(17.8, 3.6)
      ..lineTo(17.8, roofY(17.8))
      ..lineTo(21.5, 11)
      ..lineTo(19, 11)
      ..lineTo(19, 21)
      ..lineTo(5, 21)
      ..lineTo(5, 11)
      ..lineTo(2.5, 11)
      ..close();
    canvas.drawPath(house, stroke);
    canvas.drawPath(_heart(const Rect.fromLTWH(9, 13.2, 6, 5.4)), stroke);
  }

  // Dos globos de conversación: el de adelante con dos líneas de texto
  void _bubbles(Canvas canvas, Paint stroke) {
    const r = Radius.circular(2.5);
    final back = Path()
      ..moveTo(7, 5.2)
      ..lineTo(7, 4.5)
      ..arcToPoint(const Offset(9.5, 2), radius: r)
      ..lineTo(19.5, 2)
      ..arcToPoint(const Offset(22, 4.5), radius: r)
      ..lineTo(22, 11)
      ..arcToPoint(const Offset(19.5, 13.5), radius: r)
      ..lineTo(18.8, 13.5);
    final front = Path()
      ..moveTo(4.5, 7.5)
      ..lineTo(13.5, 7.5)
      ..arcToPoint(const Offset(16, 10), radius: r)
      ..lineTo(16, 15)
      ..arcToPoint(const Offset(13.5, 17.5), radius: r)
      ..lineTo(8.8, 17.5)
      ..lineTo(5.6, 21)
      ..lineTo(5.6, 17.5)
      ..lineTo(4.5, 17.5)
      ..arcToPoint(const Offset(2, 15), radius: r)
      ..lineTo(2, 10)
      ..arcToPoint(const Offset(4.5, 7.5), radius: r)
      ..close();
    canvas.drawPath(back, stroke);
    canvas.drawPath(front, stroke);
    canvas.drawLine(const Offset(5.6, 11.2), const Offset(6.4, 11.2), stroke);
    canvas.drawLine(const Offset(8.6, 11.2), const Offset(12.4, 11.2), stroke);
    canvas.drawLine(const Offset(5.6, 14.2), const Offset(10.4, 14.2), stroke);
  }

  // Mapa plegado en tres paneles, con caminos y un pin en el panel del centro
  void _foldedMap(Canvas canvas, Paint stroke, Paint fill) {
    final outline = Path()
      ..moveTo(2.5, 5)
      ..lineTo(8.8, 2.8)
      ..lineTo(15.2, 5)
      ..lineTo(21.5, 2.8)
      ..lineTo(21.5, 19)
      ..lineTo(15.2, 21.2)
      ..lineTo(8.8, 19)
      ..lineTo(2.5, 21.2)
      ..close();
    canvas.drawPath(outline, stroke);
    canvas.drawLine(const Offset(8.8, 2.8), const Offset(8.8, 19), stroke);
    canvas.drawLine(const Offset(15.2, 5), const Offset(15.2, 21.2), stroke);

    // Caminos: más delgados para que no compitan con el contorno
    final road = Paint()
      ..color = stroke.color
      ..style = PaintingStyle.stroke
      ..strokeWidth = stroke.strokeWidth * 0.7
      ..strokeCap = StrokeCap.round;
    canvas.drawPath(
      Path()
        ..moveTo(2.5, 10.5)
        ..cubicTo(4.6, 9, 6.4, 13.4, 8.8, 11.6),
      road,
    );
    canvas.drawPath(
      Path()
        ..moveTo(15.2, 15)
        ..cubicTo(17.4, 13.2, 19, 17.4, 21.5, 15.2),
      road,
    );

    // Pin relleno, con el agujero del centro recortado
    final pin = Path()
      ..moveTo(12, 15)
      ..cubicTo(10.4, 13, 9.6, 11.6, 9.6, 10.4)
      ..arcToPoint(const Offset(14.4, 10.4), radius: const Radius.circular(2.4))
      ..cubicTo(14.4, 11.6, 13.6, 13, 12, 15)
      ..close();
    final hole = Path()..addOval(Rect.fromCircle(center: const Offset(12, 10.4), radius: 0.9));
    canvas.drawPath(Path.combine(PathOperation.difference, pin, hole), fill);
  }

  // Corazón con una huella en la esquina superior derecha; el trazo del corazón se corta alrededor de la huella
  void _heartWithPaw(Canvas canvas, Paint stroke, Paint fill) {
    const pawCenter = Offset(18.6, 5.4);
    canvas.save();
    canvas.clipPath(
      Path.combine(
        PathOperation.difference,
        Path()..addRect(const Rect.fromLTWH(0, 0, 24, 24)),
        Path()..addOval(Rect.fromCircle(center: pawCenter, radius: 4.8)),
      ),
    );
    canvas.drawPath(_heart(const Rect.fromLTWH(1.5, 6, 17.5, 15.5)), stroke);
    canvas.restore();

    // Almohadilla y cuatro dedos
    canvas.drawOval(Rect.fromCenter(center: pawCenter.translate(0, 1.8), width: 4.4, height: 3.5), fill);
    const toes = [Offset(-2.9, -0.5), Offset(-1.1, -2.6), Offset(1.1, -2.6), Offset(2.9, -0.5)];
    for (final toe in toes) {
      canvas.drawOval(Rect.fromCenter(center: pawCenter + toe, width: 1.8, height: 2.1), fill);
    }
  }

  // Cabeza redonda y hombros en arco
  void _person(Canvas canvas, Paint stroke) {
    canvas.drawCircle(const Offset(12, 7.2), 4.2, stroke);
    final body = Path()
      ..moveTo(5.5, 21)
      ..lineTo(18.5, 21)
      ..quadraticBezierTo(20.5, 21, 20.5, 19)
      ..cubicTo(20.5, 15.6, 16.8, 13.4, 12, 13.4)
      ..cubicTo(7.2, 13.4, 3.5, 15.6, 3.5, 19)
      ..quadraticBezierTo(3.5, 21, 5.5, 21)
      ..close();
    canvas.drawPath(body, stroke);
  }

  // Corazón con punta aguda, ajustado al rectángulo dado (se diseña en 20 × 18 y se escala)
  static Path _heart(Rect box) {
    const r = Radius.circular(5.5);
    final heart = Path()
      ..moveTo(17, 11)
      ..cubicTo(18.49, 9.54, 20, 7.79, 20, 5.5)
      ..arcToPoint(const Offset(14.5, 0), radius: r, clockwise: false)
      ..cubicTo(12.74, 0, 11.5, 0.5, 10, 2)
      ..cubicTo(8.5, 0.5, 7.26, 0, 5.5, 0)
      ..arcToPoint(const Offset(0, 5.5), radius: r, clockwise: false)
      ..cubicTo(0, 7.8, 1.5, 9.55, 3, 11)
      ..lineTo(10, 18)
      ..close();
    final scale = math.min(box.width / 20, box.height / 18);
    final dx = box.left + (box.width - 20 * scale) / 2;
    final dy = box.top + (box.height - 18 * scale) / 2;
    // Matriz 4 × 4 por columnas: escala uniforme y traslado
    final matrix = Float64List.fromList([scale, 0, 0, 0, 0, scale, 0, 0, 0, 0, 1, 0, dx, dy, 0, 1]);
    return heart.transform(matrix);
  }

  @override
  bool shouldRepaint(_NavIconPainter old) =>
      old.glyph != glyph || old.color != color || old.strokeWidth != strokeWidth;
}
