import { defineConfig } from "vitest/config";

export default defineConfig({
  test: {
    environment: "node",
    coverage: {
      provider: "v8",
      reporter: ["text", "lcov"],
      include: ["core/**/*.ts", "connectors/**/*.ts"],
      exclude: ["core/testing/**", "**/*.test.ts"],
      thresholds: { lines: 90, branches: 85 },
    },
  },
});
