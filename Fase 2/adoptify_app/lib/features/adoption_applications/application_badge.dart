import 'package:flutter/material.dart';

import '../../app/theme.dart';
import 'adoption_applications_service.dart';

// Etiqueta "Postulación enviada" (o aprobada / no aprobada) en la tarjeta de un animal al que ya postulé (HU-AX)
class ApplicationBadge extends StatelessWidget {
  const ApplicationBadge({super.key, required this.application});

  final MyApplication application;

  @override
  Widget build(BuildContext context) {
    final colors = context.colors;
    final (background, foreground, icon) = application.isApproved
        ? (colors.successSoft, colors.success, Icons.check_circle_outline)
        : application.isRejected
            ? (colors.muted, colors.textMuted, Icons.info_outline)
            : (colors.primarySoft, colors.primaryTextDark, Icons.assignment_turned_in_outlined);
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: AdoptifySpacing.sm, vertical: 2),
      decoration: BoxDecoration(color: background, borderRadius: BorderRadius.circular(99)),
      child: Row(
        mainAxisSize: MainAxisSize.min,
        children: [
          Icon(icon, size: 14, color: foreground),
          const SizedBox(width: AdoptifySpacing.xs),
          Flexible(
            child: Text(
              application.badgeLabel,
              style: Theme.of(context).textTheme.labelMedium?.copyWith(color: foreground),
              overflow: TextOverflow.ellipsis,
            ),
          ),
        ],
      ),
    );
  }
}
