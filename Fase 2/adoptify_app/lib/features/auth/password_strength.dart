import 'dart:convert';

import 'package:flutter/material.dart';

import '../../app/theme.dart';

// Mismas reglas que la API (HU-AN): 8 caracteres o más, 72 bytes como máximo, y al menos una mayúscula,
// una minúscula, un número y un símbolo. Solo se aplican al crear o cambiar la contraseña, no al iniciar sesión.
const minPassword = 8;
const maxPasswordBytes = 72;
// Desde esta cantidad de caracteres, una contraseña que cumple todo se considera fuerte
const _strongLength = 12;

class PasswordRequirement {
  const PasswordRequirement(this.label, this.met);

  final String label;
  final bool met;
}

List<PasswordRequirement> passwordRequirements(String password) => [
      PasswordRequirement('$minPassword caracteres como mínimo', password.length >= minPassword),
      PasswordRequirement('Una mayúscula', password.runes.any((r) => _isUpper(String.fromCharCode(r)))),
      PasswordRequirement('Una minúscula', password.runes.any((r) => _isLower(String.fromCharCode(r)))),
      PasswordRequirement('Un número', password.runes.any((r) => r >= 0x30 && r <= 0x39)),
      PasswordRequirement('Un símbolo', password.runes.any((r) => _isSymbol(String.fromCharCode(r)))),
    ];

bool _isUpper(String c) => c != c.toLowerCase();
bool _isLower(String c) => c != c.toUpperCase();
// Símbolo: ni letra, ni número, ni espacio
bool _isSymbol(String c) => !RegExp(r'[\p{L}\p{N}\s]', unicode: true).hasMatch(c);

enum PasswordLevel { weak, medium, strong }

// Débil: le falta algún requisito. Media: cumple todo. Fuerte: cumple todo y tiene 12 caracteres o más.
PasswordLevel passwordLevel(String password) {
  if (!passwordRequirements(password).every((r) => r.met)) return PasswordLevel.weak;
  return password.length >= _strongLength ? PasswordLevel.strong : PasswordLevel.medium;
}

String? validateNewPassword(String? value) {
  final password = value ?? '';
  if (password.length < minPassword) return 'La contraseña debe tener al menos $minPassword caracteres.';
  if (utf8.encode(password).length > maxPasswordBytes) {
    return 'La contraseña es demasiado larga (las letras con tilde o ñ cuentan doble).';
  }
  final missing = passwordRequirements(password).skip(1).where((r) => !r.met).map((r) => r.label.toLowerCase());
  if (missing.isNotEmpty) return 'La contraseña debe incluir al menos ${missing.join(', ')}.';
  return null;
}

// Lista de requisitos que se marcan al cumplirse y un indicador de nivel (débil, media o fuerte).
// Se actualiza sola mientras se escribe en [controller].
class PasswordStrengthMeter extends StatelessWidget {
  const PasswordStrengthMeter({super.key, required this.controller});

  final TextEditingController controller;

  @override
  Widget build(BuildContext context) {
    return ValueListenableBuilder<TextEditingValue>(
      valueListenable: controller,
      builder: (context, value, _) {
        final colors = context.colors;
        final textTheme = Theme.of(context).textTheme;
        final password = value.text;
        final level = passwordLevel(password);
        final (label, color, filled) = switch (level) {
          PasswordLevel.weak => ('Débil', colors.reportText, 1),
          PasswordLevel.medium => ('Media', colors.primaryDark, 2),
          PasswordLevel.strong => ('Fuerte', colors.success, 3),
        };
        return Padding(
          padding: const EdgeInsets.only(top: AdoptifySpacing.sm),
          child: Column(
            key: const ValueKey('password-strength'),
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Row(
                children: [
                  for (var i = 1; i <= 3; i++)
                    Expanded(
                      child: Container(
                        height: 4,
                        margin: EdgeInsets.only(right: i < 3 ? AdoptifySpacing.xs : 0),
                        decoration: BoxDecoration(
                          color: password.isNotEmpty && i <= filled ? color : colors.border,
                          borderRadius: BorderRadius.circular(99),
                        ),
                      ),
                    ),
                ],
              ),
              const SizedBox(height: AdoptifySpacing.xs),
              Text(
                password.isEmpty ? 'Seguridad: escribe una contraseña' : 'Seguridad: $label',
                key: const ValueKey('password-level'),
                style: textTheme.labelMedium?.copyWith(color: password.isEmpty ? colors.textMuted : color),
              ),
              const SizedBox(height: AdoptifySpacing.xs),
              for (final requirement in passwordRequirements(password))
                Padding(
                  padding: const EdgeInsets.only(top: 2),
                  child: Row(
                    children: [
                      Icon(
                        requirement.met ? Icons.check_circle : Icons.radio_button_unchecked,
                        size: 16,
                        color: requirement.met ? colors.success : colors.placeholder,
                      ),
                      const SizedBox(width: AdoptifySpacing.sm),
                      Expanded(
                        child: Text(
                          requirement.label,
                          style: textTheme.bodySmall?.copyWith(
                            color: requirement.met ? colors.text : colors.textMuted,
                          ),
                        ),
                      ),
                    ],
                  ),
                ),
            ],
          ),
        );
      },
    );
  }
}
