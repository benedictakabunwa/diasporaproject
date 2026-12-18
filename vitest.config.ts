import { defineConfig } from "vitest/config";

export default defineConfig({
  test: {
    include: ["web/packages/**/*.test.ts", "web/packages/**/*.test.tsx"],
    environment: "node",
  },
});
