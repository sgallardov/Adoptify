import 'package:flutter/widgets.dart';

// Total de mensajes no leídos, para el contador +n de la pestaña Mensajes. Lo crea y lo consulta la
// barra inferior (AppShell y FoundationShell); la lista de Mensajes lo corrige al tiro con lo que trae.
class UnreadMessages extends ValueNotifier<int> {
  UnreadMessages() : super(0);
}

class UnreadScope extends InheritedNotifier<UnreadMessages> {
  const UnreadScope({super.key, required UnreadMessages super.notifier, required super.child});

  // Para escribir el total sin redibujarse cuando cambia (la lista de Mensajes)
  static UnreadMessages? maybeOf(BuildContext context) =>
      context.getInheritedWidgetOfExactType<UnreadScope>()?.notifier;

  // Para dibujar el contador: se redibuja cuando cambia
  static int watch(BuildContext context) =>
      context.dependOnInheritedWidgetOfExactType<UnreadScope>()?.notifier?.value ?? 0;
}
