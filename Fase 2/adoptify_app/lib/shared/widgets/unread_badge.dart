import 'package:flutter/material.dart';

import '../../app/theme.dart';

// Contador +n de mensajes no leídos. Sin mensajes nuevos no hay contador; desde 100 se muestra +99.
String? unreadBadgeText(int count) => count <= 0 ? null : '+${count > 99 ? 99 : count}';

// Lo que lee el lector de pantalla en vez de "+n"
String unreadLabel(int count) => count == 1 ? '1 mensaje sin leer' : '$count mensajes sin leer';

// Píldora +n, en la pestaña Mensajes de la barra y en cada chat de la lista. Con 0 no dibuja nada.
class UnreadBadge extends StatelessWidget {
  const UnreadBadge({super.key, required this.count});

  final int count;

  @override
  Widget build(BuildContext context) {
    final text = unreadBadgeText(count);
    if (text == null) return const SizedBox.shrink();
    final colors = context.colors;
    return Semantics(
      label: unreadLabel(count),
      excludeSemantics: true,
      child: Container(
        constraints: const BoxConstraints(minWidth: AdoptifySpacing.xl),
        padding: const EdgeInsets.symmetric(horizontal: AdoptifySpacing.xs + 2, vertical: 1),
        decoration: BoxDecoration(color: colors.primaryStrong, borderRadius: BorderRadius.circular(AdoptifyRadius.md)),
        child: Text(
          text,
          textAlign: TextAlign.center,
          style: Theme.of(context).textTheme.labelSmall?.copyWith(color: colors.onAccent, fontWeight: FontWeight.w700),
        ),
      ),
    );
  }
}
