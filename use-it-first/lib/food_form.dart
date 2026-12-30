import 'package:flutter/material.dart';

import 'food.dart';
import 'kitchen.dart';

/// The sheet for adding a food, or editing [food] when it is given.
class FoodForm extends StatefulWidget {
  const FoodForm({super.key, required this.kitchen, this.food});

  final Kitchen kitchen;
  final Food? food;

  @override
  State<FoodForm> createState() => _FoodFormState();
}

class _FoodFormState extends State<FoodForm> {
  late final _name = TextEditingController(text: widget.food?.name);
  late Place _place = widget.food?.place ?? Place.fridge;
  late DateTime _useBy =
      widget.food?.useBy ?? widget.kitchen.today.add(const Duration(days: 3));
  String? _nameError;

  DateTime get _today => widget.kitchen.today;

  @override
  void dispose() {
    _name.dispose();
    super.dispose();
  }

  void _save() {
    final name = _name.text.trim();
    if (name.isEmpty) {
      setState(() => _nameError = 'Enter a name for the food');
      return;
    }
    final food = widget.food;
    if (food == null) {
      widget.kitchen.add(name, _place, _useBy);
    } else {
      widget.kitchen.replace(
        Food(id: food.id, name: name, place: _place, useBy: _useBy),
      );
    }
    Navigator.pop(context);
  }

  Future<void> _pickDate() async {
    final earliest = _today.subtract(const Duration(days: 365));
    final latest = _today.add(const Duration(days: 365 * 5));
    final picked = await showDatePicker(
      context: context,
      initialDate: _useBy,
      firstDate: _useBy.isBefore(earliest) ? _useBy : earliest,
      lastDate: _useBy.isAfter(latest) ? _useBy : latest,
      helpText: 'Use-by date',
    );
    if (picked != null && mounted) {
      setState(() => _useBy = dateOnly(picked));
    }
  }

  @override
  Widget build(BuildContext context) {
    final text = Theme.of(context).textTheme;
    const quick = {
      'Today': 0,
      'Tomorrow': 1,
      '3 days': 3,
      '1 week': 7,
      '1 month': 30,
    };
    return SingleChildScrollView(
      padding: EdgeInsets.fromLTRB(
        24,
        0,
        24,
        24 + MediaQuery.viewInsetsOf(context).bottom,
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text(
            widget.food == null ? 'Add food' : 'Edit food',
            style: text.titleLarge,
          ),
          const SizedBox(height: 16),
          TextField(
            controller: _name,
            autofocus: widget.food == null,
            maxLength: 40,
            textCapitalization: TextCapitalization.sentences,
            decoration: InputDecoration(
              labelText: 'Food',
              errorText: _nameError,
              counterText: '',
            ),
            onChanged: (_) {
              if (_nameError != null) setState(() => _nameError = null);
            },
            onSubmitted: (_) => _save(),
          ),
          const SizedBox(height: 20),
          Text('Kept in', style: text.titleSmall),
          const SizedBox(height: 8),
          Wrap(
            spacing: 8,
            runSpacing: 8,
            children: [
              for (final place in Place.values)
                ChoiceChip(
                  label: Text(place.label),
                  showCheckmark: false,
                  selected: _place == place,
                  onSelected: (_) => setState(() => _place = place),
                ),
            ],
          ),
          const SizedBox(height: 20),
          Text(
            'Use by: ${describeDate(_useBy, _today)}',
            style: text.titleSmall,
          ),
          const SizedBox(height: 8),
          Wrap(
            spacing: 8,
            runSpacing: 8,
            children: [
              for (final MapEntry(key: label, value: days) in quick.entries)
                ChoiceChip(
                  label: Text(label),
                  showCheckmark: false,
                  selected: _useBy == _today.add(Duration(days: days)),
                  onSelected: (_) =>
                      setState(() => _useBy = _today.add(Duration(days: days))),
                ),
              ActionChip(
                avatar: const Icon(Icons.calendar_today, size: 18),
                label: const Text('Pick a date'),
                onPressed: _pickDate,
              ),
            ],
          ),
          const SizedBox(height: 24),
          FilledButton(onPressed: _save, child: const Text('Save')),
        ],
      ),
    );
  }
}
