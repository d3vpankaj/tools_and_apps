import 'dart:convert';

import 'package:flutter/foundation.dart';
import 'package:shared_preferences/shared_preferences.dart';

import 'food.dart';

/// Holds the food list and saves every change on the device.
class Kitchen extends ChangeNotifier {
  Kitchen(this._prefs, {DateTime Function()? clock})
    : _clock = clock ?? DateTime.now {
    _load();
  }

  static const _key = 'kitchen';

  /// Data that could not be read is moved here, so it isn't overwritten.
  static const unreadableKey = 'kitchen_unreadable';

  final SharedPreferences _prefs;
  final DateTime Function() _clock;

  final List<Food> _foods = [];
  final List<Outcome> _outcomes = [];
  int _lastId = 0;

  DateTime get today => dateOnly(_clock());
  List<Food> get foods => List.unmodifiable(_foods);

  int get eatenThisMonth => _countThisMonth(eaten: true);
  int get binnedThisMonth => _countThisMonth(eaten: false);

  int _countThisMonth({required bool eaten}) => _outcomes
      .where(
        (o) =>
            o.eaten == eaten &&
            o.on.year == today.year &&
            o.on.month == today.month,
      )
      .length;

  void add(String name, Place place, DateTime useBy) {
    _foods.add(Food(id: _newId(), name: name, place: place, useBy: useBy));
    _changed();
  }

  void replace(Food food) {
    final i = _foods.indexWhere((f) => f.id == food.id);
    if (i < 0) return;
    _foods[i] = food;
    _changed();
  }

  /// Takes a food off the list and counts it as eaten or thrown away.
  void finish(Food food, {required bool eaten}) {
    if (!_foods.any((f) => f.id == food.id)) return;
    _foods.removeWhere((f) => f.id == food.id);
    _outcomes.add(Outcome(foodId: food.id, eaten: eaten, on: today));
    _changed();
  }

  void undoFinish(Food food) {
    if (_foods.any((f) => f.id == food.id)) return;
    _outcomes.removeWhere((o) => o.foodId == food.id);
    _foods.add(food);
    _changed();
  }

  void addSamples() {
    void sample(String name, Place place, int days) => _foods.add(
      Food(
        id: _newId(),
        name: name,
        place: place,
        useBy: today.add(Duration(days: days)),
      ),
    );
    sample('Greek yoghurt', Place.fridge, -1);
    sample('Spinach', Place.fridge, 0);
    sample('Chicken thighs', Place.fridge, 1);
    sample('Mushrooms', Place.fridge, 2);
    sample('Milk', Place.fridge, 3);
    sample('Bread', Place.cupboard, 4);
    sample('Cheddar', Place.fridge, 16);
    sample('Frozen peas', Place.freezer, 120);
    _changed();
  }

  String _newId() {
    final now = _clock().microsecondsSinceEpoch;
    _lastId = now > _lastId ? now : _lastId + 1;
    return '$_lastId';
  }

  void _load() {
    final saved = _prefs.getString(_key);
    if (saved == null) return;
    try {
      final json = jsonDecode(saved) as Map<String, dynamic>;
      final foods = [
        for (final f in json['foods'] as List)
          Food.fromJson(f as Map<String, dynamic>),
      ];
      final outcomes = [
        for (final o in json['outcomes'] as List)
          Outcome.fromJson(o as Map<String, dynamic>),
      ];
      _foods.addAll(foods);
      _outcomes.addAll(outcomes);
    } catch (e) {
      debugPrint('Saved food list could not be read: $e');
      _prefs.setString(unreadableKey, saved);
    }
  }

  void _changed() {
    _prefs.setString(
      _key,
      jsonEncode({
        'foods': [for (final f in _foods) f.toJson()],
        'outcomes': [for (final o in _outcomes) o.toJson()],
      }),
    );
    notifyListeners();
  }
}
