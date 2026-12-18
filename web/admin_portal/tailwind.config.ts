import type { Config } from "tailwindcss";
import { dphTailwindPreset } from "@dph/design-system/tailwind-preset";

const config: Config = {
  presets: [dphTailwindPreset as Config],
  content: [
    "./src/**/*.{ts,tsx}",
    "../packages/design-system/src/**/*.{ts,tsx}",
  ],
};

export default config;
