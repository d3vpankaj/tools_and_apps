import 'package:flutter/material.dart';
import 'package:shared_preferences/shared_preferences.dart';

import 'home_page.dart';
import 'kitchen.dart';

Future<void> main() async {
  WidgetsFlutterBinding.ensureInitialized();
  final prefs = await SharedPreferences.getInstance();
  runApp(UseItFirstApp(kitchen: Kitchen(prefs)));
}

class UseItFirstApp extends StatelessWidget {
  const UseItFirstApp({super.key, required this.kitchen});

  final Kitchen kitchen;

  ThemeData _theme(Brightness brightness) {
    final colors = ColorScheme.fromSeed(
      seedColor: const Color(0xFF3B6EA8),
      brightness: brightness,
    );
    return ThemeData(
      colorScheme: colors,
      inputDecorationTheme: const InputDecorationTheme(
        border: OutlineInputBorder(),
      ),
    );
  }

  @override
  Widget build(BuildContext context) => MaterialApp(
    title: 'Use It First',
    debugShowCheckedModeBanner: false,
    theme: _theme(Brightness.light),
    darkTheme: _theme(Brightness.dark),
    home: HomePage(kitchen: kitchen),
  );
}
