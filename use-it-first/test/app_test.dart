import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:shared_preferences/shared_preferences.dart';
import 'package:use_it_first/food.dart';
import 'package:use_it_first/kitchen.dart';
import 'package:use_it_first/main.dart';

void main() {
  late Kitchen kitchen;

  Future<void> start(
    WidgetTester tester, {
    bool samples = false,
    double height = 1400,
  }) async {
    // The test font is very wide, so lists need more height than on a phone.
    tester.view.physicalSize = Size(360, height);
    tester.view.devicePixelRatio = 1;
    addTearDown(tester.view.reset);
    SharedPreferences.setMockInitialValues({});
    kitchen = Kitchen(
      await SharedPreferences.getInstance(),
      clock: () => DateTime(2027, 1, 13, 12),
    );
    if (samples) kitchen.addSamples();
    await tester.pumpWidget(UseItFirstApp(kitchen: kitchen));
  }

  testWidgets('adds a food, refusing a blank name', (tester) async {
    await start(tester);
    await tester.tap(find.text('Add food'));
    await tester.pumpAndSettle();
    await tester.enterText(find.byType(TextField), '   ');
    await tester.tap(find.text('Save'));
    await tester.pumpAndSettle();
    expect(find.text('Enter a name for the food'), findsOneWidget);
    expect(kitchen.foods, isEmpty);

    await tester.enterText(find.byType(TextField), ' Eggs ');
    await tester.tap(find.text('Today'));
    await tester.tap(find.text('Save'));
    await tester.pumpAndSettle();
    expect(find.text('Eat the eggs today'), findsOneWidget);
    expect(kitchen.foods.single.name, 'Eggs');
  });

  testWidgets('marks food eaten and undoes it', (tester) async {
    await start(tester, samples: true);
    await tester.tap(find.byTooltip('Eaten: Spinach'));
    await tester.pumpAndSettle();
    expect(find.text('Spinach'), findsNothing);
    expect(find.text('This month: 1 eaten, 0 thrown away'), findsOneWidget);
    await tester.tap(find.text('Undo'));
    await tester.pumpAndSettle();
    expect(find.text('Spinach'), findsOneWidget);
  });

  testWidgets('filters by place', (tester) async {
    await start(tester, samples: true);
    await tester.tap(find.widgetWithText(ChoiceChip, 'Freezer'));
    await tester.pumpAndSettle();
    expect(find.text('Frozen peas'), findsOneWidget);
    expect(find.text('Milk'), findsNothing);
  });

  testWidgets('edits a food through the date picker', (tester) async {
    await start(tester, samples: true);
    await tester.tap(find.text('Spinach'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Pick a date'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('20'));
    await tester.tap(find.text('OK'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Save'));
    await tester.pumpAndSettle();
    final spinach = kitchen.foods.singleWhere((f) => f.name == 'Spinach');
    expect(spinach.useBy, DateTime.utc(2027, 1, 20));
  });

  testWidgets('long names and large text fit on a small phone', (tester) async {
    tester.platformDispatcher.textScaleFactorTestValue = 1.5;
    addTearDown(tester.platformDispatcher.clearTextScaleFactorTestValue);
    await start(tester, samples: true, height: 740);
    kitchen.add('W' * 40, Place.cupboard, DateTime(2027, 1, 14));
    await tester.pumpAndSettle();
    for (var i = 0; i < 15; i++) {
      await tester.drag(find.byType(ListView), const Offset(0, -200));
      await tester.pumpAndSettle();
    }
    expect(find.text('Frozen peas'), findsOneWidget);
    await tester.tap(find.text('Add food'));
    await tester.pumpAndSettle();
    await tester.ensureVisible(find.text('Save'));
    await tester.tap(find.text('Save'));
    await tester.pumpAndSettle();
    expect(find.text('Enter a name for the food'), findsOneWidget);
    expect(tester.takeException(), isNull);
  });
}
