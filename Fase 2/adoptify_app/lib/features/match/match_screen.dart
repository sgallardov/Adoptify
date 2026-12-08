import 'dart:ui' show ImageFilter;

import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';

import '../../app/theme.dart';
import '../../core/api_client.dart';
import '../../shared/widgets/animal_photo.dart';
import '../../shared/widgets/coming_soon.dart';
import '../../shared/widgets/content_width.dart';
import '../auth/auth_controller.dart';
import 'match_service.dart';

// Pestaña "Match": tarjetas de mascotas ordenadas por compatibilidad con el formulario "Quiero adoptar".
// Se desliza a la derecha (me gusta) o a la izquierda (paso), o se usan los botones.
class MatchScreen extends StatefulWidget {
  const MatchScreen({super.key});

  @override
  State<MatchScreen> createState() => _MatchScreenState();
}

enum _Status { loading, needsLogin, needsProfile, error, ready }

class _MatchScreenState extends State<MatchScreen> {
  _Status _status = _Status.loading;
  List<MatchAnimal> _all = const []; // todo lo que devolvió /animals/match
  List<MatchAnimal> _cards = const []; // el mazo: sin descartados y con los poco compatibles al final
  final _liked = <int>{};
  final _discarded = <int>{};
  int _index = 0;
  Object? _loadedFor; // usuario con el que se cargó; null si no había sesión
  bool _started = false;

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    // La pestaña conserva su estado: se recarga al iniciar o cerrar sesión
    final user = AuthScope.of(context).user;
    if (_started && identical(user, _loadedFor)) return;
    _started = true;
    _loadedFor = user;
    _load();
  }

  Future<void> _load() async {
    final auth = AuthScope.of(context);
    if (auth.user == null) {
      setState(() => _status = _Status.needsLogin);
      return;
    }
    setState(() => _status = _Status.loading);
    try {
      final service = MatchService(auth.api);
      final cards = await service.fetch();
      final favorites = await _favoriteIds(service);
      final discarded = await DiscardStore(auth.user!.id).read();
      if (!mounted) return;
      setState(() {
        _all = cards;
        _discarded..clear()..addAll(discarded);
        _cards = buildDeck(cards, _discarded);
        _liked..clear()..addAll(favorites);
        _index = 0;
        _status = _Status.ready;
      });
    } on ApiException catch (error) {
      if (!mounted) return;
      setState(() => _status = switch (error.statusCode) {
            404 => _Status.needsProfile,
            401 => _Status.needsLogin,
            _ => _Status.error,
          });
    }
  }

  // Si los favoritos no cargan, el match igual funciona
  Future<Set<int>> _favoriteIds(MatchService service) async {
    try {
      return {for (final animal in await service.fetchFavorites()) animal.id};
    } on ApiException {
      return {};
    }
  }

  void _next({required bool like}) {
    if (_index >= _cards.length) return;
    final card = _cards[_index];
    setState(() {
      if (like) {
        _liked.add(card.id);
      } else {
        _discarded.add(card.id);
      }
      _index++;
    });
    if (like) {
      _saveFavorite(card.id);
    } else {
      _saveDiscards();
    }
  }

  Future<void> _saveDiscards() async {
    final user = AuthScope.of(context).user;
    if (user != null) await DiscardStore(user.id).write(_discarded);
  }

  // "Ver descartados": vuelven al mazo y se olvidan en el dispositivo
  Future<void> _restoreDiscarded() async {
    setState(() {
      _discarded.clear();
      _cards = buildDeck(_all, _discarded);
      _index = 0;
    });
    await _saveDiscards();
  }

  // La ficha se abre encima: al volver el mazo sigue en la misma tarjeta
  Future<void> _openDetail(MatchAnimal card) => context.push('/animales/${card.id}', extra: card.toAnimal());

  Future<void> _saveFavorite(int id) async {
    try {
      await MatchService(AuthScope.of(context).api).addFavorite(id);
    } on ApiException {
      if (!mounted) return;
      setState(() => _liked.remove(id));
      ScaffoldMessenger.of(context).showSnackBar(const SnackBar(content: Text('No pudimos guardar el favorito.')));
    }
  }

  Future<void> _openFavorites() async {
    await context.push('/favoritos');
    if (!mounted) return;
    final favorites = await _favoriteIds(MatchService(AuthScope.of(context).api));
    if (mounted) setState(() => _liked..clear()..addAll(favorites));
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(
        title: const Text('Conecta'),
        // La pestaña conserva su estado: así se recarga tras editar "Quiero adoptar" o iniciar sesión
        actions: [
          if (_status == _Status.ready)
            IconButton(
              tooltip: 'Mis favoritos',
              onPressed: _openFavorites,
              icon: Badge(
                isLabelVisible: _liked.isNotEmpty,
                label: Text('${_liked.length}'),
                child: const Icon(Icons.favorite_border),
              ),
            ),
          if (_status == _Status.ready && _discarded.isNotEmpty && _index < _cards.length)
            IconButton(tooltip: 'Ver descartados', onPressed: _restoreDiscarded, icon: const Icon(Icons.replay)),
          IconButton(tooltip: 'Actualizar', onPressed: _load, icon: const Icon(Icons.refresh)),
        ],
      ),
      body: switch (_status) {
        _Status.loading => const Center(child: CircularProgressIndicator()),
        _Status.needsLogin => _Prompt(
            icon: Icons.favorite,
            title: 'Inicia sesión para conectar con una mascota',
            message: 'Con tu cuenta te mostramos las mascotas que mejor encajan contigo.',
            action: 'Iniciar sesión',
            onAction: () => context.push('/login'),
          ),
        _Status.needsProfile => _Prompt(
            icon: Icons.favorite_border,
            title: 'Cuéntanos qué buscas',
            message: 'Completa "Quiero adoptar" en tu perfil (es opcional) y te ordenamos las mascotas por compatibilidad.',
            action: 'Ir a mi perfil',
            onAction: () => context.go('/cuenta'),
          ),
        _Status.error => _Prompt(
            icon: Icons.cloud_off,
            title: 'No pudimos cargar tus mascotas compatibles',
            message: 'Revisa tu conexión e inténtalo de nuevo.',
            action: 'Reintentar',
            onAction: _load,
          ),
        _Status.ready => _index >= _cards.length
            ? _Done(
                liked: _liked.length,
                discarded: _discarded.length,
                onReload: _load,
                onRestore: _discarded.isEmpty ? null : _restoreDiscarded,
              )
            : _Deck(
                card: _cards[_index],
                next: _index + 1 < _cards.length ? _cards[_index + 1] : null,
                onPass: () => _next(like: false),
                onLike: () => _next(like: true),
                onOpen: () => _openDetail(_cards[_index]),
              ),
      },
    );
  }
}

class _Prompt extends StatelessWidget {
  const _Prompt({required this.icon, required this.title, required this.message, required this.action, required this.onAction});

  final IconData icon;
  final String title;
  final String message;
  final String action;
  final VoidCallback onAction;

  @override
  Widget build(BuildContext context) => Column(
        mainAxisAlignment: MainAxisAlignment.center,
        children: [
          ComingSoon(icon: icon, title: title, message: message),
          FilledButton(onPressed: onAction, child: Text(action)),
          const SizedBox(height: AdoptifySpacing.xxl),
        ],
      );
}

// La patita del logo, muy suave, cuando ya no quedan mascotas por ver
const _donePawSize = 96.0;
const _donePawOpacity = 0.22;

class _Done extends StatelessWidget {
  const _Done({required this.liked, required this.discarded, required this.onReload, this.onRestore});

  final int liked;
  final int discarded;
  final VoidCallback onReload;
  final VoidCallback? onRestore; // null si no hay descartados

  @override
  Widget build(BuildContext context) {
    final colors = context.colors;
    final textTheme = Theme.of(context).textTheme;
    final summary = [
      if (liked > 0) 'Guardaste $liked en favoritos.',
      if (discarded > 0) 'Descartaste $discarded.',
    ].join(' ');
    // Aparece de a poco, salvo que el teléfono pida menos animaciones
    final animate = !MediaQuery.of(context).disableAnimations;
    return Center(
      child: SingleChildScrollView(
        padding: const EdgeInsets.all(AdoptifySpacing.xxl),
        child: ConstrainedBox(
          constraints: const BoxConstraints(maxWidth: 420),
          child: TweenAnimationBuilder<double>(
            tween: Tween(begin: animate ? 0 : 1, end: 1),
            duration: const Duration(milliseconds: 600),
            curve: Curves.easeOut,
            builder: (context, value, child) => Opacity(
              opacity: value,
              child: Transform.translate(offset: Offset(0, AdoptifySpacing.sm * (1 - value)), child: child),
            ),
            child: Column(
              mainAxisSize: MainAxisSize.min,
              children: [
                ExcludeSemantics(
                  child: Icon(Icons.pets, size: _donePawSize, color: colors.primary.withValues(alpha: _donePawOpacity)),
                ),
                const SizedBox(height: AdoptifySpacing.xl),
                Text('No quedan más peludos por ver', style: textTheme.titleLarge, textAlign: TextAlign.center),
                const SizedBox(height: AdoptifySpacing.sm),
                Text(
                  '¡Vuelve pronto! Las fundaciones publican nuevas mascotas en adopción todo el tiempo.',
                  style: textTheme.bodyMedium?.copyWith(color: colors.textMuted),
                  textAlign: TextAlign.center,
                ),
                if (summary.isNotEmpty) ...[
                  const SizedBox(height: AdoptifySpacing.md),
                  Text(summary, style: textTheme.bodySmall?.copyWith(color: colors.textMuted), textAlign: TextAlign.center),
                ],
                const SizedBox(height: AdoptifySpacing.xl),
                if (onRestore != null) ...[
                  FilledButton.icon(onPressed: onRestore, icon: const Icon(Icons.replay), label: const Text('Ver descartados')),
                  const SizedBox(height: AdoptifySpacing.sm),
                ],
                OutlinedButton(onPressed: onReload, child: const Text('Actualizar')),
              ],
            ),
          ),
        ),
      ),
    );
  }
}

// Difuminado máximo de la siguiente tarjeta mientras se desliza la actual
const _nextCardBlur = 12.0;
const _nextCardScale = 0.94;

class _Deck extends StatefulWidget {
  const _Deck({
    required this.card,
    required this.next,
    required this.onPass,
    required this.onLike,
    required this.onOpen,
  });

  final MatchAnimal card;
  // La que viene después: se ve detrás, difuminada, mientras se desliza la actual. null si es la última
  final MatchAnimal? next;
  final VoidCallback onPass;
  final VoidCallback onLike;
  final VoidCallback onOpen;

  @override
  State<_Deck> createState() => _DeckState();
}

class _DeckState extends State<_Deck> {
  // Cuánto se ha deslizado la tarjeta actual: 0 quieta, 1 fuera de la pantalla
  final _progress = ValueNotifier<double>(0);

  @override
  void didUpdateWidget(_Deck old) {
    super.didUpdateWidget(old);
    if (old.card.id != widget.card.id) _progress.value = 0;
  }

  @override
  void dispose() {
    _progress.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final colors = context.colors;
    final next = widget.next;
    return ContentWidth(
      child: Padding(
        padding: const EdgeInsets.all(AdoptifySpacing.lg),
        child: Column(
          children: [
            Expanded(
              child: Stack(
                fit: StackFit.expand,
                children: [
                  if (next != null)
                    // Detrás de la actual: se enfoca y crece a medida que la actual sale, y al salir del todo queda
                    // nítida. Quieta no se muestra (Offstage), pero ya está armada y su foto cargada.
                    ValueListenableBuilder<double>(
                      valueListenable: _progress,
                      builder: (context, progress, child) {
                        final blur = _nextCardBlur * (1 - progress);
                        return Offstage(
                          offstage: progress == 0,
                          child: Transform.scale(
                            scale: _nextCardScale + (1 - _nextCardScale) * progress,
                            child: ImageFiltered(
                              key: const ValueKey('next-card-blur'),
                              imageFilter: ImageFilter.blur(sigmaX: blur, sigmaY: blur, tileMode: TileMode.decal),
                              child: child,
                            ),
                          ),
                        );
                      },
                      child: IgnorePointer(
                        child: ExcludeSemantics(child: _AnimalCard(key: ValueKey('next-${next.id}'), card: next, onOpen: null)),
                      ),
                    ),
                  Dismissible(
                    key: ValueKey(widget.card.id),
                    // Sin la animación de encogerse: al salir, la de atrás ya está nítida y pasa a ser la actual
                    resizeDuration: null,
                    onUpdate: (details) => _progress.value = details.progress.clamp(0.0, 1.0),
                    onDismissed: (direction) => direction == DismissDirection.startToEnd ? widget.onLike() : widget.onPass(),
                    child: _AnimalCard(card: widget.card, onOpen: widget.onOpen),
                  ),
                ],
              ),
            ),
            const SizedBox(height: AdoptifySpacing.lg),
            Row(
              mainAxisAlignment: MainAxisAlignment.center,
              children: [
                IconButton.outlined(
                  tooltip: 'Pasar',
                  iconSize: 32,
                  onPressed: widget.onPass,
                  icon: Icon(Icons.close, color: colors.textMuted),
                ),
                const SizedBox(width: AdoptifySpacing.xxl),
                IconButton.filled(
                  tooltip: 'Me gusta',
                  iconSize: 32,
                  onPressed: widget.onLike,
                  icon: const Icon(Icons.favorite),
                ),
              ],
            ),
          ],
        ),
      ),
    );
  }
}

class _AnimalCard extends StatelessWidget {
  const _AnimalCard({super.key, required this.card, required this.onOpen});

  final MatchAnimal card;
  // null en la tarjeta de atrás, que no se puede tocar
  final VoidCallback? onOpen;

  @override
  Widget build(BuildContext context) {
    final colors = context.colors;
    final textTheme = Theme.of(context).textTheme;
    final facts = [card.species, card.age, card.size, card.gender, card.energyLabel].map((f) => f[0].toUpperCase() + f.substring(1));
    return Container(
      clipBehavior: Clip.antiAlias,
      decoration: BoxDecoration(
        color: colors.surface,
        borderRadius: BorderRadius.circular(AdoptifyRadius.lg),
        border: Border.all(color: colors.border),
        boxShadow: AdoptifyShadows.soft,
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Expanded(
            child: Stack(
              fit: StackFit.expand,
              children: [
                LayoutBuilder(
                  builder: (context, box) => AnimalPhoto(url: card.photoUrl, size: box.biggest.shortestSide),
                ),
                Positioned(
                  top: AdoptifySpacing.md,
                  right: AdoptifySpacing.md,
                  child: Container(
                    padding: const EdgeInsets.symmetric(horizontal: AdoptifySpacing.md, vertical: AdoptifySpacing.xs),
                    decoration: BoxDecoration(color: colors.primaryStrong, borderRadius: BorderRadius.circular(99)),
                    child: Text(card.lowCompatibility ? 'Poco compatible · ${percentLabel(card.percent)}' : compatibilityLabel(card.percent), style: textTheme.labelLarge?.copyWith(color: colors.onAccent)),
                  ),
                ),
              ],
            ),
          ),
          Padding(
            padding: const EdgeInsets.all(AdoptifySpacing.lg),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Row(
                  children: [
                    Expanded(child: Text(card.name, style: textTheme.titleLarge)),
                    TextButton.icon(onPressed: onOpen, icon: const Icon(Icons.info_outline), label: const Text('Ver ficha')),
                  ],
                ),
                if (card.foundationName != null) Text(card.foundationName!, style: textTheme.bodySmall),
                const SizedBox(height: AdoptifySpacing.sm),
                Wrap(
                  spacing: AdoptifySpacing.sm,
                  runSpacing: AdoptifySpacing.xs,
                  children: [for (final fact in facts) Chip(label: Text(fact), visualDensity: VisualDensity.compact)],
                ),
                if (card.description != null) ...[
                  const SizedBox(height: AdoptifySpacing.sm),
                  Text(card.description!, maxLines: 3, overflow: TextOverflow.ellipsis, style: textTheme.bodyMedium),
                ],
              ],
            ),
          ),
        ],
      ),
    );
  }
}
