import 'package:flutter/material.dart';

import 'food.dart';
import 'food_form.dart';
import 'kitchen.dart';

class HomePage extends StatefulWidget {
  const HomePage({super.key, required this.kitchen});

  final Kitchen kitchen;

  @override
  State<HomePage> createState() => _HomePageState();
}

class _HomePageState extends State<HomePage> {
  Place? _filter;
  late final AppLifecycleListener _lifecycle;

  Kitchen get kitchen => widget.kitchen;

  @override
  void initState() {
    super.initState();
    // The day may have changed while the app was in the background.
    _lifecycle = AppLifecycleListener(onResume: () => setState(() {}));
  }

  @override
  void dispose() {
    _lifecycle.dispose();
    super.dispose();
  }

  Future<void> _openForm([Food? food]) => showModalBottomSheet<void>(
    context: context,
    isScrollControlled: true,
    showDragHandle: true,
    builder: (_) => FoodForm(kitchen: kitchen, food: food),
  );

  void _finish(Food food, {required bool eaten}) {
    kitchen.finish(food, eaten: eaten);
    ScaffoldMessenger.of(context)
      ..clearSnackBars()
      ..showSnackBar(
        SnackBar(
          content: Text('${food.name} ${eaten ? 'eaten' : 'thrown away'}'),
          persist: false,
          action: SnackBarAction(
            label: 'Undo',
            onPressed: () => kitchen.undoFinish(food),
          ),
        ),
      );
  }

  @override
  Widget build(BuildContext context) => ListenableBuilder(
    listenable: kitchen,
    builder: (context, _) => Scaffold(
      body: SafeArea(
        child: Center(
          child: ConstrainedBox(
            constraints: const BoxConstraints(maxWidth: 600),
            child: kitchen.foods.isEmpty ? _empty(context) : _list(context),
          ),
        ),
      ),
      floatingActionButton: kitchen.foods.isEmpty
          ? null
          : FloatingActionButton.extended(
              onPressed: _openForm,
              icon: const Icon(Icons.add),
              label: const Text('Add food'),
            ),
    ),
  );

  Widget _empty(BuildContext context) {
    final text = Theme.of(context).textTheme;
    return SingleChildScrollView(
      padding: const EdgeInsets.all(24),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text('What needs eating?', style: text.headlineMedium),
          const SizedBox(height: 8),
          Text(
            'Add the food you have and its use-by date. '
            'Whatever runs out soonest goes to the top.',
            style: text.bodyLarge,
          ),
          const SizedBox(height: 24),
          Wrap(
            spacing: 12,
            runSpacing: 12,
            children: [
              FilledButton(onPressed: _openForm, child: const Text('Add food')),
              TextButton(
                onPressed: kitchen.addSamples,
                child: const Text('Try it with sample food'),
              ),
            ],
          ),
          if (kitchen.eatenThisMonth + kitchen.binnedThisMonth > 0) ...[
            const SizedBox(height: 32),
            _tally(context),
          ],
        ],
      ),
    );
  }

  Widget _tally(BuildContext context) => Text(
    'This month: ${kitchen.eatenThisMonth} eaten, '
    '${kitchen.binnedThisMonth} thrown away',
    style: Theme.of(context).textTheme.bodyMedium?.copyWith(
      color: Theme.of(context).colorScheme.onSurfaceVariant,
    ),
  );

  String _headline() {
    final due = kitchen.foods
        .where((f) => f.daysLeft(kitchen.today) == 0)
        .toList();
    if (due.length == 1) {
      return 'Eat the ${due.single.name.toLowerCase()} today';
    }
    if (due.length > 1) return '${due.length} things to eat today';
    final soon = kitchen.foods.where((f) {
      final days = f.daysLeft(kitchen.today);
      return days > 0 && days <= 3;
    }).length;
    if (soon > 0) return '$soon to eat in the next 3 days';
    return 'Nothing to rush';
  }

  Widget _list(BuildContext context) {
    final theme = Theme.of(context);
    final shown = kitchen.foods.where(
      (f) => _filter == null || f.place == _filter,
    );
    final groups = groupByUrgency(shown, kitchen.today);
    return ListView(
      padding: const EdgeInsets.fromLTRB(20, 24, 20, 96),
      children: [
        Text(_headline(), style: theme.textTheme.headlineMedium),
        const SizedBox(height: 4),
        _tally(context),
        const SizedBox(height: 16),
        Wrap(
          spacing: 8,
          runSpacing: 8,
          children: [
            for (final place in [null, ...Place.values])
              ChoiceChip(
                label: Text(place?.label ?? 'Everything'),
                showCheckmark: false,
                selected: _filter == place,
                onSelected: (_) => setState(() => _filter = place),
              ),
          ],
        ),
        if (groups.isEmpty)
          Padding(
            padding: const EdgeInsets.only(top: 32),
            child: Text(
              'Nothing in the ${_filter!.label.toLowerCase()}.',
              style: theme.textTheme.bodyLarge,
            ),
          ),
        for (final MapEntry(key: urgency, value: foods) in groups.entries) ...[
          Padding(
            padding: const EdgeInsets.only(top: 24, bottom: 4),
            child: Text(urgency.label, style: theme.textTheme.titleMedium),
          ),
          for (final food in foods)
            _FoodRow(
              key: ValueKey(food.id),
              food: food,
              today: kitchen.today,
              onEdit: () => _openForm(food),
              onEaten: () => _finish(food, eaten: true),
              onBinned: () => _finish(food, eaten: false),
            ),
          if (urgency == Urgency.past)
            Padding(
              padding: const EdgeInsets.only(top: 4),
              child: Text(
                "Don't eat food past a use-by date, even if it looks fine. "
                'Best-before dates are about quality, so check those yourself.',
                style: theme.textTheme.bodySmall,
              ),
            ),
        ],
      ],
    );
  }
}

class _FoodRow extends StatelessWidget {
  const _FoodRow({
    super.key,
    required this.food,
    required this.today,
    required this.onEdit,
    required this.onEaten,
    required this.onBinned,
  });

  final Food food;
  final DateTime today;
  final VoidCallback onEdit;
  final VoidCallback onEaten;
  final VoidCallback onBinned;

  @override
  Widget build(BuildContext context) {
    final colors = Theme.of(context).colorScheme;
    final (background, foreground) = switch (Urgency.of(food.daysLeft(today))) {
      Urgency.past => (colors.errorContainer, colors.onErrorContainer),
      Urgency.today => (colors.primary, colors.onPrimary),
      Urgency.soon => (colors.primaryContainer, colors.onPrimaryContainer),
      Urgency.later => (
        colors.surfaceContainerHighest,
        colors.onSurfaceVariant,
      ),
    };
    return ListTile(
      contentPadding: EdgeInsets.zero,
      onTap: onEdit,
      title: Text(food.name),
      subtitle: Padding(
        padding: const EdgeInsets.only(top: 4),
        child: Wrap(
          spacing: 8,
          runSpacing: 4,
          crossAxisAlignment: WrapCrossAlignment.center,
          children: [
            Container(
              padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 2),
              decoration: BoxDecoration(
                color: background,
                borderRadius: BorderRadius.circular(6),
              ),
              child: Text(
                describeDate(food.useBy, today),
                style: TextStyle(color: foreground),
              ),
            ),
            Text(food.place.label),
          ],
        ),
      ),
      trailing: Row(
        mainAxisSize: MainAxisSize.min,
        children: [
          IconButton(
            tooltip: 'Eaten: ${food.name}',
            onPressed: onEaten,
            icon: const Icon(Icons.check),
          ),
          IconButton(
            tooltip: 'Thrown away: ${food.name}',
            onPressed: onBinned,
            icon: const Icon(Icons.delete_outline),
          ),
        ],
      ),
    );
  }
}
