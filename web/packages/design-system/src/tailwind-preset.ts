import type { Config } from "tailwindcss";
import { DPH_COLORS } from "./tokens";

export const dphTailwindPreset: Partial<Config> = {
  theme: {
    extend: {
      colors: {
        navy: DPH_COLORS.navy,
        gold: DPH_COLORS.gold,
        slatebg: DPH_COLORS.neutral.slateBg,
        charcoal: DPH_COLORS.neutral.charcoal,
        muted: DPH_COLORS.neutral.muted,
        borderline: DPH_COLORS.neutral.border,
        status: {
          success: DPH_COLORS.semantic.success,
          successBg: DPH_COLORS.semantic.successBg,
          warning: DPH_COLORS.semantic.warning,
          warningBg: DPH_COLORS.semantic.warningBg,
          danger: DPH_COLORS.semantic.danger,
          dangerBg: DPH_COLORS.semantic.dangerBg,
          info: DPH_COLORS.semantic.info,
          infoBg: DPH_COLORS.semantic.infoBg,
        },
      },
      fontFamily: {
        sans: ["Inter", "Manrope", "system-ui", "-apple-system", "sans-serif"],
      },
      borderRadius: {
        control: "8px",
        card: "12px",
      },
      boxShadow: {
        card: "0 2px 8px rgba(16, 43, 80, 0.06)",
        elevated: "0 8px 24px rgba(16, 43, 80, 0.10)",
      },
    },
  },
};
