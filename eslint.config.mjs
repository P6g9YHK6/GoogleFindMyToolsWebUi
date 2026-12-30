// Catches typos, unused code and undefined names in the web UI's scripts.
import js from "@eslint/js";
import globals from "globals";

export default [
  { ignores: ["webui/static/dist/**", "webui/static/vendor/**", "build/**", "site/**", "scripts/media/demo-shim.js"] },
  js.configs.recommended,
  {
    files: ["webui/static/*.js"],
    languageOptions: {
      ecmaVersion: 2022,
      sourceType: "script",
      globals: { ...globals.browser, htmx: "readonly", L: "readonly" },
    },
    rules: {
      // An empty catch around localStorage or a clipboard call is on purpose
      "no-empty": ["error", { allowEmptyCatch: true }],
      "no-unused-vars": ["error", { args: "none", caughtErrors: "none" }],
      eqeqeq: ["error", "always", { null: "ignore" }],
    },
  },
  {
    files: ["scripts/**/*.mjs", "eslint.config.mjs"],
    languageOptions: { ecmaVersion: 2024, sourceType: "module", globals: { ...globals.node, ...globals.browser } },
    rules: { "no-empty": ["error", { allowEmptyCatch: true }], "no-unused-vars": ["error", { args: "none", caughtErrors: "none" }] },
  },
];
