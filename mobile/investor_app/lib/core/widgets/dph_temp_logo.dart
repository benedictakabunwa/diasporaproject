import 'package:flutter/material.dart';
import '../theme/dph_colors.dart';

/// Clearly marked temporary geometric placeholder logo (`DPH_TEMP_LOGO`)
/// until official Diaspora Project Hub brand assets are provided.
class DphTempLogo extends StatelessWidget {
  const DphTempLogo({
    super.key,
    this.compact = false,
  });

  final bool compact;

  @override
  Widget build(BuildContext context) {
    return Semantics(
      label: 'Diaspora Project Hub (Temporary Logo Placeholder)',
      child: Row(
        mainAxisSize: MainAxisSize.min,
        children: <Widget>[
          Container(
            width: 36,
            height: 36,
            decoration: BoxDecoration(
              color: DphColors.navy900,
              borderRadius: BorderRadius.circular(9),
              border: Border.all(color: DphColors.gold500, width: 1.5),
            ),
            alignment: Alignment.center,
            child: const Icon(
              Icons.account_balance_outlined,
              size: 20,
              color: DphColors.gold500,
            ),
          ),
          if (!compact) ...<Widget>[
            const SizedBox(width: 10),
            Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              mainAxisSize: MainAxisSize.min,
              children: <Widget>[
                Row(
                  mainAxisSize: MainAxisSize.min,
                  children: <Widget>[
                    const Text(
                      'Diaspora Project Hub',
                      style: TextStyle(
                        fontSize: 15,
                        fontWeight: FontWeight.w700,
                        color: DphColors.white,
                      ),
                    ),
                    const SizedBox(width: 6),
                    Container(
                      padding: const EdgeInsets.symmetric(horizontal: 5, vertical: 1),
                      decoration: BoxDecoration(
                        color: DphColors.gold500.withOpacity(0.2),
                        borderRadius: BorderRadius.circular(4),
                      ),
                      child: const Text(
                        'TEMP LOGO',
                        style: TextStyle(
                          fontSize: 9,
                          fontWeight: FontWeight.w700,
                          color: DphColors.gold500,
                        ),
                      ),
                    ),
                  ],
                ),
                const Text(
                  'Your Money. Your Project. Your Control.',
                  style: TextStyle(
                    fontSize: 10,
                    color: DphColors.gold500,
                  ),
                ),
              ],
            ),
          ],
        ],
      ),
    );
  }
}
