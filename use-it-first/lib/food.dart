/// Calendar dates are kept as UTC midnights so that counting days between
/// them is never thrown off by daylight saving changes.
DateTime dateOnly(DateTime d) => DateTime.utc(d.year, d.month, d.day);

enum Place {
  fridge('Fridge'),
  cupboard('Cupboard'),
  freezer('Freezer');

  const Place(this.label);
  final String label;
}

class Food {
  Food({
    required this.id,
    required this.name,
    required this.place,
    required DateTime useBy,
  }) : useBy = dateOnly(useBy);

  final String id;
  final String name;
  final Place place;
  final DateTime useBy;

  int daysLeft(DateTime today) => useBy.difference(dateOnly(today)).inDays;

  Map<String, Object> toJson() => {
    'id': id,
    'name': name,
    'place': place.name,
    'useBy': useBy.toIso8601String().substring(0, 10),
  };

  factory Food.fromJson(Map<String, dynamic> json) => Food(
    id: json['id'] as String,
    name: json['name'] as String,
    place: Place.values.byName(json['place'] as String),
    useBy: DateTime.parse(json['useBy'] as String),
  );
}

/// Something that has left the kitchen, either eaten or thrown away.
class Outcome {
  Outcome({required this.foodId, required this.eaten, required DateTime on})
    : on = dateOnly(on);

  final String foodId;
  final bool eaten;
  final DateTime on;

  Map<String, Object> toJson() => {
    'foodId': foodId,
    'eaten': eaten,
    'on': on.toIso8601String().substring(0, 10),
  };

  factory Outcome.fromJson(Map<String, dynamic> json) => Outcome(
    foodId: json['foodId'] as String,
    eaten: json['eaten'] as bool,
    on: DateTime.parse(json['on'] as String),
  );
}

enum Urgency {
  past('Past its date'),
  today('Today'),
  soon('Next 3 days'),
  later('Later');

  const Urgency(this.label);
  final String label;

  static Urgency of(int daysLeft) => switch (daysLeft) {
    < 0 => past,
    0 => today,
    <= 3 => soon,
    _ => later,
  };
}

/// Groups food by urgency, soonest first. Empty groups are left out.
Map<Urgency, List<Food>> groupByUrgency(Iterable<Food> foods, DateTime today) {
  final sorted = foods.toList()
    ..sort((a, b) {
      final byDate = a.useBy.compareTo(b.useBy);
      return byDate != 0
          ? byDate
          : a.name.toLowerCase().compareTo(b.name.toLowerCase());
    });
  return {
    for (final urgency in Urgency.values)
      if (sorted.any((f) => Urgency.of(f.daysLeft(today)) == urgency))
        urgency: [
          for (final f in sorted)
            if (Urgency.of(f.daysLeft(today)) == urgency) f,
        ],
  };
}

const _weekdays = [
  'Monday',
  'Tuesday',
  'Wednesday',
  'Thursday',
  'Friday',
  'Saturday',
  'Sunday',
];
const _months = [
  'Jan',
  'Feb',
  'Mar',
  'Apr',
  'May',
  'Jun',
  'Jul',
  'Aug',
  'Sep',
  'Oct',
  'Nov',
  'Dec',
];

/// "Today", "Tomorrow", "Friday", "12 Jan" or "2 days ago".
String describeDate(DateTime date, DateTime today) {
  final day = dateOnly(date);
  final days = day.difference(dateOnly(today)).inDays;
  if (days == 0) return 'Today';
  if (days == 1) return 'Tomorrow';
  if (days == -1) return 'Yesterday';
  if (days < 0 && days >= -13) return '${-days} days ago';
  if (days > 0 && days < 7) return _weekdays[day.weekday - 1];
  final short = '${day.day} ${_months[day.month - 1]}';
  return day.year == today.year || (days > 0 && days < 180)
      ? short
      : '$short ${day.year}';
}
