import 'package:flutter/material.dart';
import 'dph_colors.dart';

abstract final class DphTheme {
  static ThemeData light() {
    const colorScheme = ColorScheme.light(
      primary: DphColors.navy900,
      onPrimary: DphColors.white,
      secondary: DphColors.gold500,
      onSecondary: DphColors.navy900,
      surface: DphColors.white,
      onSurface: DphColors.charcoal,
      error: DphColors.danger,
      onError: DphColors.white,
    );

    return ThemeData(
      useMaterial3: true,
      colorScheme: colorScheme,
      scaffoldBackgroundColor: DphColors.lightSlate,
      appBarTheme: const AppBarTheme(
        backgroundColor: DphColors.navy900,
        foregroundColor: DphColors.white,
        elevation: 0,
        centerTitle: false,
      ),
      cardTheme: CardThemeData(
        color: DphColors.white,
        elevation: 0,
        shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.circular(12),
          side: const BorderSide(color: DphColors.hairlineBorder, width: 1),
        ),
      ),
      navigationBarTheme: NavigationBarThemeData(
        backgroundColor: DphColors.white,
        indicatorColor: DphColors.gold100,
        labelTextStyle: WidgetStateProperty.all(
          const TextStyle(
            fontSize: 12,
            fontWeight: FontWeight.w600,
            color: DphColors.navy900,
          ),
        ),
      ),
      elevatedButtonTheme: ElevatedButtonThemeData(
        style: ElevatedButton.styleFrom(
          backgroundColor: DphColors.navy900,
          foregroundColor: DphColors.white,
          minimumSize: const Size(48, 48),
          shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(8)),
          elevation: 0,
        ),
      ),
    );
  }
}
