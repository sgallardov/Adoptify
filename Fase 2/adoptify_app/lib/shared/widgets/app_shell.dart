import 'dart:async';

import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';

import '../../app/theme.dart';
import '../../features/auth/auth_controller.dart';
import '../../features/messages/messages_service.dart';
import '../../features/messages/unread_messages.dart';
import 'nav_icons.dart';
import 'unread_badge.dart';

// Una pestaña de la barra inferior. highlighted la destaca (relleno de la marca) para la acción principal;
// tooltip, si está, se muestra al mantener presionada y la lee el lector de pantalla.
// showsUnread pone sobre el ícono el contador +n de mensajes no leídos.
class NavItem {
  const NavItem({
    required this.label,
    required this.glyph,
    this.tooltip,
    this.highlighted = false,
    this.showsUnread = false,
  });

  final String label;
  // Ícono propio de la barra (nav_icons.dart); la pestaña activa lo dibuja con trazo más grueso
  final NavGlyph glyph;
  final String? tooltip;
  final bool highlighted;
  final bool showsUnread;
}

// Vista de adoptante: Fundaciones, Mensajes, Mapa, Conecta y Perfil, en el mismo orden que las ramas de app/router.dart
const _userItems = [
  NavItem(label: 'Fundaciones', glyph: NavGlyph.foundations),
  NavItem(label: 'Mensajes', glyph: NavGlyph.messages, tooltip: 'Conversaciones con fundaciones', showsUnread: true),
  NavItem(label: 'Mapa', glyph: NavGlyph.map),
  NavItem(label: 'Conecta', glyph: NavGlyph.connect),
  NavItem(label: 'Perfil', glyph: NavGlyph.profile),
];

// Vista de fundación: Inicio, Mapa, Mensajes y Mi fundación, con los mismos íconos que la vista de adoptante.
// Publicar un animal vive en su propio flujo desde Inicio.
const _foundationItems = [
  NavItem(label: 'Inicio', glyph: NavGlyph.foundations),
  NavItem(label: 'Mapa', glyph: NavGlyph.map, tooltip: 'Mapa de reportes'),
  NavItem(label: 'Mensajes', glyph: NavGlyph.messages, tooltip: 'Conversaciones con adoptantes', showsUnread: true),
  NavItem(label: 'Mi fundación', glyph: NavGlyph.profile, tooltip: 'Perfil de la fundación'),
];

// Estructura de las pestañas de adoptante: contenido + barra de navegación inferior
class AppShell extends StatelessWidget {
  const AppShell({super.key, required this.shell});

  final StatefulNavigationShell shell;

  @override
  Widget build(BuildContext context) => _TabsShell(shell: shell, items: _userItems);
}

// Lo mismo para las cuentas de fundación (y admin): otra barra, igual diseño
class FoundationShell extends StatelessWidget {
  const FoundationShell({super.key, required this.shell});

  final StatefulNavigationShell shell;

  @override
  Widget build(BuildContext context) => _TabsShell(shell: shell, items: _foundationItems);
}

// La barra lleva el total de mensajes no leídos: lo pide al abrirse, al cambiar de pestaña y cada 15 s
// mientras la app está a la vista (sondeo, como el chat). La lista de Mensajes lo corrige al cargar.
class _TabsShell extends StatefulWidget {
  const _TabsShell({required this.shell, required this.items});

  final StatefulNavigationShell shell;
  final List<NavItem> items;

  @override
  State<_TabsShell> createState() => _TabsShellState();
}

class _TabsShellState extends State<_TabsShell> {
  final _unread = UnreadMessages();
  Timer? _timer;
  bool _started = false;

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    if (_started) return;
    _started = true;
    _refreshUnread();
    _timer = Timer.periodic(conversationsPollInterval, (_) => _refreshUnread());
  }

  @override
  void dispose() {
    _timer?.cancel();
    _unread.dispose();
    super.dispose();
  }

  // Con la app en segundo plano no se consulta. Un fallo deja el último total.
  Future<void> _refreshUnread() async {
    final state = WidgetsBinding.instance.lifecycleState;
    if (!mounted || (state != null && state != AppLifecycleState.resumed)) return;
    try {
      final total = await MessagesService(AuthScope.of(context).api).fetchUnreadTotal();
      if (mounted) _unread.value = total;
    } catch (_) {}
  }

  // Tocar la pestaña activa vuelve a su pantalla inicial
  void _go(int index) {
    widget.shell.goBranch(index, initialLocation: index == widget.shell.currentIndex);
    _refreshUnread();
  }

  @override
  Widget build(BuildContext context) {
    return UnreadScope(
      notifier: _unread,
      child: Scaffold(
        body: widget.shell,
        bottomNavigationBar: _NavBar(items: widget.items, currentIndex: widget.shell.currentIndex, onTap: _go),
      ),
    );
  }
}

class _NavBar extends StatelessWidget {
  const _NavBar({required this.items, required this.currentIndex, required this.onTap});

  final List<NavItem> items;
  final int currentIndex;
  final ValueChanged<int> onTap;

  @override
  Widget build(BuildContext context) {
    return DecoratedBox(
      decoration: BoxDecoration(
        color: context.colors.surface,
        border: Border(top: BorderSide(color: context.colors.border)),
        boxShadow: const [BoxShadow(color: Color(0x0A1C1917), blurRadius: 12, offset: Offset(0, -2))],
      ),
      child: SafeArea(
        top: false,
        child: Center(
          heightFactor: 1,
          // En pantallas anchas la barra no se estira: su contenido queda centrado
          child: ConstrainedBox(
            constraints: const BoxConstraints(maxWidth: 560),
            child: Padding(
              padding: const EdgeInsets.fromLTRB(
                AdoptifySpacing.md,
                AdoptifySpacing.sm,
                AdoptifySpacing.md,
                AdoptifySpacing.sm,
              ),
              child: Row(
                children: [
                  for (var i = 0; i < items.length; i++)
                    Expanded(
                      child: _NavTab(
                        item: items[i],
                        active: i == currentIndex,
                        unread: items[i].showsUnread ? UnreadScope.watch(context) : 0,
                        onTap: () => onTap(i),
                      ),
                    ),
                ],
              ),
            ),
          ),
        ),
      ),
    );
  }
}

const _iconSize = 24.0;

class _NavTab extends StatelessWidget {
  const _NavTab({required this.item, required this.active, required this.unread, required this.onTap});

  final NavItem item;
  final bool active;
  // Mensajes no leídos (solo en la pestaña Mensajes); con 0 no hay contador
  final int unread;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    final colors = context.colors;
    final highlighted = item.highlighted;
    // La pestaña destacada lleva siempre el relleno de la marca (como el botón principal de la app)
    final iconColor = highlighted ? Colors.white : (active ? colors.primaryDark : colors.textMuted);
    final pillColor = highlighted ? colors.primary : (active ? colors.primarySoft : Colors.transparent);
    final labelStyle = Theme.of(context).textTheme.labelMedium?.copyWith(
          color: active || highlighted ? colors.text : colors.textMuted,
          fontWeight: active || highlighted ? FontWeight.w700 : FontWeight.w500,
        );

    final tab = Semantics(
      button: true,
      selected: active,
      // "Mensajes, 3 mensajes sin leer": el contador no se lee por separado
      label: unread > 0 ? '${item.label}, ${unreadLabel(unread)}' : null,
      excludeSemantics: unread > 0,
      child: Material(
        type: MaterialType.transparency,
        child: InkWell(
          onTap: onTap,
          borderRadius: BorderRadius.circular(AdoptifyRadius.md),
          child: SizedBox(
            height: 52,
            child: Column(
              mainAxisAlignment: MainAxisAlignment.center,
              children: [
                // Indicador de pestaña activa: píldora naranja suave detrás del ícono
                // El contador +n va sobre la esquina del ícono, sin mover la píldora ni el texto
                Stack(
                  clipBehavior: Clip.none,
                  children: [
                    AnimatedContainer(
                      duration: const Duration(milliseconds: 180),
                      width: 56,
                      height: 28,
                      decoration: BoxDecoration(color: pillColor, borderRadius: BorderRadius.circular(99)),
                      child: Center(child: NavIcon(item.glyph, color: iconColor, size: _iconSize, active: active)),
                    ),
                    if (unread > 0)
                      Positioned(top: -AdoptifySpacing.xs, right: -AdoptifySpacing.xs, child: UnreadBadge(count: unread)),
                  ],
                ),
                const SizedBox(height: 2),
                // Con tres o cuatro pestañas el texto puede no caber: se reduce en vez de partirse en dos líneas
                FittedBox(fit: BoxFit.scaleDown, child: Text(item.label, style: labelStyle, maxLines: 1)),
              ],
            ),
          ),
        ),
      ),
    );

    final tooltip = item.tooltip;
    return tooltip == null ? tab : Tooltip(message: tooltip, child: tab);
  }
}
