import 'package:flutter_test/flutter_test.dart';
import 'package:shared_preferences/shared_preferences.dart';
import 'package:use_it_first/food.dart';
import 'package:use_it_first/kitchen.dart';

void main() {
  final today = DateTime(2027, 1, 13, 22, 30); // a Wednesday evening
  Food food(String name, int days) => Food(
    id: name,
    name: name,
    place: Place.fridge,
    useBy: dateOnly(today).add(Duration(days: days)),
  );

  group('dates', () {
    test('time of day does not change the days left', () {
      expect(food('a', 1).daysLeft(today), 1);
      expect(food('a', 1).daysLeft(DateTime(2027, 1, 13, 0, 1)), 1);
    });

    test('a year of days is counted exactly, whatever the clocks do', () {
      for (var i = 0; i < 366; i++) {
        final day = DateTime(2027, 1, 1 + i);
        final next = DateTime(2027, 1, 2 + i);
        expect(dateOnly(next).difference(dateOnly(day)).inDays, 1);
      }
    });

    test('are described in plain words', () {
      String at(int days) => describeDate(food('a', days).useBy, today);
      expect(at(0), 'Today');
      expect(at(1), 'Tomorrow');
      expect(at(-1), 'Yesterday');
      expect(at(-4), '4 days ago');
      expect(at(2), 'Friday');
      expect(at(7), '20 Jan');
      expect(at(-20), '24 Dec 2026');
      expect(at(400), '17 Feb 2028');
    });
  });

  test('groups by urgency, soonest first, and leaves out empty groups', () {
    final groups = groupByUrgency([
      food('d', 4),
      food('c', 3),
      food('B', 1),
      food('a', 1),
      food('old', -1),
    ], today);
    expect(groups.keys, [Urgency.past, Urgency.soon, Urgency.later]);
    expect(groups[Urgency.soon]!.map((f) => f.name), ['a', 'B', 'c']);
  });

  group('kitchen', () {
    late SharedPreferences prefs;
    var now = today;

    setUp(() async {
      now = today;
      SharedPreferences.setMockInitialValues({});
      prefs = await SharedPreferences.getInstance();
    });
    Kitchen open() => Kitchen(prefs, clock: () => now);

    test('food and counts are still there after a restart', () {
      final kitchen = open()
        ..add('Milk', Place.fridge, DateTime(2027, 1, 15))
        ..add('Rice', Place.cupboard, DateTime(2027, 6, 1));
      kitchen.finish(kitchen.foods.first, eaten: true);

      final again = open();
      expect(again.foods.single.name, 'Rice');
      expect(again.foods.single.place, Place.cupboard);
      expect(again.foods.single.useBy, DateTime.utc(2027, 6, 1));
      expect(again.eatenThisMonth, 1);
    });

    test('food added at the same instant gets different ids', () {
      final kitchen = open()..addSamples();
      expect(kitchen.foods.map((f) => f.id).toSet(), hasLength(8));
    });

    test('undo puts the food back and takes it off the count', () {
      final kitchen = open()..add('Milk', Place.fridge, today);
      final milk = kitchen.foods.single;
      kitchen.finish(milk, eaten: false);
      expect(kitchen.binnedThisMonth, 1);
      kitchen
        ..undoFinish(milk)
        ..undoFinish(milk);
      expect(kitchen.foods, hasLength(1));
      expect(kitchen.binnedThisMonth, 0);
    });

    test('counts start again each month', () {
      final kitchen = open()..add('Milk', Place.fridge, today);
      kitchen.finish(kitchen.foods.single, eaten: true);
      now = DateTime(2027, 2, 1);
      expect(kitchen.eatenThisMonth, 0);
    });

    test('unreadable saved data is set aside, not lost', () async {
      SharedPreferences.setMockInitialValues({'kitchen': '{"foods": 5'});
      prefs = await SharedPreferences.getInstance();
      expect(open().foods, isEmpty);
      expect(prefs.getString(Kitchen.unreadableKey), '{"foods": 5');
    });
  });
}
