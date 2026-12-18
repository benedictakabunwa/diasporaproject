/**
 * Official Diaspora Project Hub (DPH) Design System Tokens
 * Brand: Diaspora Project Hub (DPH) — "Your Money. Your Project. Your Control."
 */

export const DPH_BRAND = {
  name: "Diaspora Project Hub",
  abbreviation: "DPH",
  tagline: "Your Money. Your Project. Your Control.",
  logoStatus: "TEMPORARY_PLACEHOLDER_PENDING_OFFICIAL_BRAND_ASSETS",
} as const;

export const DPH_COLORS = {
  navy: {
    950: "#0A1C36",
    900: "#102B50", // Official Primary Deep Navy Blue
    800: "#183B6B",
    700: "#234F8A",
    100: "#E6EEF8",
  },
  gold: {
    600: "#B88B36",
    500: "#D6A84F", // Official Secondary / Accent Premium Gold
    400: "#E2BC72",
    100: "#FAF3E3",
  },
  neutral: {
    white: "#FFFFFF", // Official Surface White
    slateBg: "#E9EEF4", // Official Neutral Background Light Slate
    slateSubtle: "#F4F7FA",
    border: "#D3DCE6",
    charcoal: "#253447", // Official Primary Text Charcoal
    muted: "#526277",
  },
  semantic: {
    success: "#1F7A5C",
    successBg: "#E6F4EF",
    warning: "#C77D1A",
    warningBg: "#FDF3E4",
    danger: "#B83232",
    dangerBg: "#FCEAEA",
    info: "#1E5AA8",
    infoBg: "#E8F0FC",
  },
} as const;
