import 'package:flutter/material.dart';

import '../../app/theme.dart';
import '../../core/api_client.dart';
import '../auth/auth_controller.dart';
import '../auth/password_strength.dart';

// Mismas reglas que el registro y la API: nombre de 2 a 255 caracteres (las de la contraseña, en password_strength.dart)
const _minName = 2;
const _maxName = 255;

String? validateFullName(String? value) {
  final clean = (value ?? '').trim();
  if (clean.length < _minName) return 'El nombre debe tener al menos $_minName caracteres.';
  if (clean.length > _maxName) return 'El nombre puede tener como máximo $_maxName caracteres.';
  return null;
}

// Celular chileno (+56 9 XXXX XXXX), con o sin +56 y espacios; vacío es válido (sin teléfono)
final _chileanMobile = RegExp(r'^(\+?56)?9\d{8}$');

String? validatePhone(String? value) {
  final digits = (value ?? '').replaceAll(RegExp(r'[\s\-().]'), '');
  if (digits.isEmpty || _chileanMobile.hasMatch(digits)) return null;
  return 'Ingresa un celular chileno, por ejemplo +56 9 1234 5678.';
}

// Editar el nombre completo y el teléfono. Al guardar, el Perfil muestra los datos nuevos.
Future<void> showEditProfileDialog(BuildContext context) async {
  final saved = await showDialog<bool>(context: context, builder: (_) => const _EditProfileDialog());
  if (saved == true && context.mounted) {
    ScaffoldMessenger.of(context).showSnackBar(const SnackBar(content: Text('Guardamos tus datos.')));
  }
}

// Cambiar la contraseña pidiendo la actual. La sesión sigue abierta después del cambio.
Future<void> showChangePasswordDialog(BuildContext context) async {
  final saved = await showDialog<bool>(context: context, builder: (_) => const _ChangePasswordDialog());
  if (saved == true && context.mounted) {
    ScaffoldMessenger.of(context).showSnackBar(const SnackBar(content: Text('Cambiamos tu contraseña.')));
  }
}

// Eliminar la cuenta: explica qué se borra y pide la contraseña. Al confirmar, la sesión se cierra
// y el router lleva al login.
Future<void> showDeleteAccountDialog(BuildContext context) async {
  final messenger = ScaffoldMessenger.of(context);
  final auth = AuthScope.of(context);
  final deleted = await showDialog<bool>(context: context, builder: (_) => const _DeleteAccountDialog());
  if (deleted != true) return;
  await auth.signOut();
  messenger.showSnackBar(const SnackBar(content: Text('Eliminamos tu cuenta y tus datos.')));
}

class _EditProfileDialog extends StatefulWidget {
  const _EditProfileDialog();

  @override
  State<_EditProfileDialog> createState() => _EditProfileDialogState();
}

class _EditProfileDialogState extends State<_EditProfileDialog> {
  final _form = GlobalKey<FormState>();
  late final _name = TextEditingController(text: AuthScope.of(context).user?.fullName ?? '');
  late final _phone = TextEditingController(text: AuthScope.of(context).user?.phone ?? '');
  bool _saving = false;
  String? _error;

  @override
  void dispose() {
    _name.dispose();
    _phone.dispose();
    super.dispose();
  }

  Future<void> _save() async {
    if (!_form.currentState!.validate() || _saving) return;
    final auth = AuthScope.of(context);
    setState(() {
      _saving = true;
      _error = null;
    });
    try {
      auth.updateUser(await auth.service.updateProfile(_name.text.trim(), _phone.text.trim()));
      if (mounted) Navigator.of(context).pop(true);
    } catch (error) {
      if (!mounted) return;
      setState(() {
        _saving = false;
        _error = errorMessage(error, 'No pudimos guardar tus datos. Inténtalo nuevamente.');
      });
    }
  }

  @override
  Widget build(BuildContext context) {
    return AlertDialog(
      title: const Text('Editar perfil'),
      content: Form(
        key: _form,
        child: Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            TextFormField(
              key: const ValueKey('edit-full-name'),
              controller: _name,
              autofocus: true,
              enabled: !_saving,
              maxLength: _maxName,
              textCapitalization: TextCapitalization.words,
              decoration: const InputDecoration(labelText: 'Nombre completo', counterText: ''),
              validator: validateFullName,
            ),
            const SizedBox(height: AdoptifySpacing.md),
            TextFormField(
              key: const ValueKey('edit-phone'),
              controller: _phone,
              enabled: !_saving,
              keyboardType: TextInputType.phone,
              autofillHints: const [AutofillHints.telephoneNumber],
              decoration: const InputDecoration(labelText: 'Teléfono (opcional)', hintText: '+56 9 1234 5678'),
              validator: validatePhone,
              onFieldSubmitted: (_) => _save(),
            ),
            if (_error != null) _DialogError(message: _error!),
          ],
        ),
      ),
      actions: [
        TextButton(onPressed: _saving ? null : () => Navigator.of(context).pop(false), child: const Text('Cancelar')),
        FilledButton(onPressed: _saving ? null : _save, child: Text(_saving ? 'Guardando…' : 'Guardar')),
      ],
    );
  }
}

class _ChangePasswordDialog extends StatefulWidget {
  const _ChangePasswordDialog();

  @override
  State<_ChangePasswordDialog> createState() => _ChangePasswordDialogState();
}

class _ChangePasswordDialogState extends State<_ChangePasswordDialog> {
  final _form = GlobalKey<FormState>();
  final _current = TextEditingController();
  final _new = TextEditingController();
  final _repeat = TextEditingController();
  bool _visible = false;
  bool _saving = false;
  String? _error;

  @override
  void dispose() {
    _current.dispose();
    _new.dispose();
    _repeat.dispose();
    super.dispose();
  }

  Future<void> _save() async {
    if (!_form.currentState!.validate() || _saving) return;
    final auth = AuthScope.of(context);
    setState(() {
      _saving = true;
      _error = null;
    });
    try {
      await auth.service.changePassword(_current.text, _new.text);
      if (mounted) Navigator.of(context).pop(true);
    } catch (error) {
      if (!mounted) return;
      // Una contraseña actual mal escrita llega como 400: la sesión no se cierra y se puede reintentar
      setState(() {
        _saving = false;
        _error = errorMessage(error, 'No pudimos cambiar tu contraseña. Inténtalo nuevamente.');
      });
    }
  }

  InputDecoration _decoration(String label) => InputDecoration(
        labelText: label,
        suffixIcon: IconButton(
          tooltip: _visible ? 'Ocultar contraseñas' : 'Mostrar contraseñas',
          icon: Icon(_visible ? Icons.visibility_off_outlined : Icons.visibility_outlined),
          onPressed: () => setState(() => _visible = !_visible),
        ),
      );

  @override
  Widget build(BuildContext context) {
    return AlertDialog(
      title: const Text('Cambiar contraseña'),
      content: Form(
        key: _form,
        child: SingleChildScrollView(
          child: Column(
            mainAxisSize: MainAxisSize.min,
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              TextFormField(
                key: const ValueKey('current-password'),
                controller: _current,
                autofocus: true,
                enabled: !_saving,
                obscureText: !_visible,
                autofillHints: const [AutofillHints.password],
                decoration: _decoration('Contraseña actual'),
                validator: (value) => (value ?? '').isEmpty ? 'Escribe tu contraseña actual.' : null,
              ),
              const SizedBox(height: AdoptifySpacing.md),
              TextFormField(
                key: const ValueKey('new-password'),
                controller: _new,
                enabled: !_saving,
                obscureText: !_visible,
                autofillHints: const [AutofillHints.newPassword],
                decoration: _decoration('Nueva contraseña'),
                validator: validateNewPassword,
              ),
              PasswordStrengthMeter(controller: _new),
              const SizedBox(height: AdoptifySpacing.md),
              TextFormField(
                key: const ValueKey('repeat-password'),
                controller: _repeat,
                enabled: !_saving,
                obscureText: !_visible,
                decoration: _decoration('Repite la nueva contraseña'),
                validator: (value) => value == _new.text ? null : 'Las contraseñas no coinciden.',
                onFieldSubmitted: (_) => _save(),
              ),
              if (_error != null) _DialogError(message: _error!),
            ],
          ),
        ),
      ),
      actions: [
        TextButton(onPressed: _saving ? null : () => Navigator.of(context).pop(false), child: const Text('Cancelar')),
        FilledButton(onPressed: _saving ? null : _save, child: Text(_saving ? 'Cambiando…' : 'Cambiar')),
      ],
    );
  }
}

class _DeleteAccountDialog extends StatefulWidget {
  const _DeleteAccountDialog();

  @override
  State<_DeleteAccountDialog> createState() => _DeleteAccountDialogState();
}

class _DeleteAccountDialogState extends State<_DeleteAccountDialog> {
  final _form = GlobalKey<FormState>();
  final _password = TextEditingController();
  bool _visible = false;
  bool _deleting = false;
  String? _error;

  @override
  void dispose() {
    _password.dispose();
    super.dispose();
  }

  Future<void> _delete() async {
    if (!_form.currentState!.validate() || _deleting) return;
    final auth = AuthScope.of(context);
    setState(() {
      _deleting = true;
      _error = null;
    });
    try {
      await auth.service.deleteAccount(_password.text);
      if (mounted) Navigator.of(context).pop(true);
    } catch (error) {
      if (!mounted) return;
      // Una contraseña mal escrita llega como 400: la sesión no se cierra y se puede reintentar
      setState(() {
        _deleting = false;
        _error = errorMessage(error, 'No pudimos eliminar tu cuenta. Inténtalo nuevamente.');
      });
    }
  }

  @override
  Widget build(BuildContext context) {
    final colors = context.colors;
    final textTheme = Theme.of(context).textTheme;
    return AlertDialog(
      title: const Text('¿Eliminar tu cuenta?', textAlign: TextAlign.center),
      content: Form(
        key: _form,
        child: SingleChildScrollView(
          child: Column(
            mainAxisSize: MainAxisSize.min,
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              Text(
                'Se borran para siempre tus datos personales, tus postulaciones, tus conversaciones con fundaciones, '
                'tus favoritos, tu postulación como hogar temporal, los reportes que publicaste y tus comentarios.',
                style: textTheme.bodyMedium,
              ),
              const SizedBox(height: AdoptifySpacing.sm),
              Text(
                'No se puede deshacer. Podrás crear una cuenta nueva con el mismo correo.',
                style: textTheme.bodyMedium?.copyWith(color: colors.reportText, fontWeight: FontWeight.w600),
              ),
              const SizedBox(height: AdoptifySpacing.lg),
              TextFormField(
                key: const ValueKey('delete-account-password'),
                controller: _password,
                autofocus: true,
                enabled: !_deleting,
                obscureText: !_visible,
                autofillHints: const [AutofillHints.password],
                decoration: InputDecoration(
                  labelText: 'Tu contraseña',
                  suffixIcon: IconButton(
                    tooltip: _visible ? 'Ocultar contraseña' : 'Mostrar contraseña',
                    icon: Icon(_visible ? Icons.visibility_off_outlined : Icons.visibility_outlined),
                    onPressed: () => setState(() => _visible = !_visible),
                  ),
                ),
                validator: (value) => (value ?? '').isEmpty ? 'Escribe tu contraseña para confirmar.' : null,
                onFieldSubmitted: (_) => _delete(),
              ),
              if (_error != null) _DialogError(message: _error!),
            ],
          ),
        ),
      ),
      actions: [
        TextButton(onPressed: _deleting ? null : () => Navigator.of(context).pop(false), child: const Text('Cancelar')),
        FilledButton(
          onPressed: _deleting ? null : _delete,
          style: FilledButton.styleFrom(backgroundColor: colors.reportStrong, foregroundColor: colors.onAccent),
          child: Text(_deleting ? 'Eliminando…' : 'Eliminar cuenta'),
        ),
      ],
    );
  }
}

class _DialogError extends StatelessWidget {
  const _DialogError({required this.message});

  final String message;

  @override
  Widget build(BuildContext context) => Padding(
        padding: const EdgeInsets.only(top: AdoptifySpacing.md),
        child: Text(
          message,
          style: Theme.of(context).textTheme.bodySmall?.copyWith(color: context.colors.reportText),
        ),
      );
}
