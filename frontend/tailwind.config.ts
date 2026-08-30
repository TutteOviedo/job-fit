import type { Config } from "tailwindcss";

const config: Config = {
  darkMode: "class",
  content: [
    "./app/**/*.{ts,tsx}",
    "./components/**/*.{ts,tsx}",
  ],
  theme: {
    extend: {
      colors: {
        // Se resuelven contra las CSS variables (triples RGB) definidas en
        // globals.css, que cambian de valor entre modo claro y oscuro. El
        // formato rgb(var(--x) / <alpha-value>) habilita los modificadores de
        // opacidad de Tailwind (p.ej. bg-violeta/15).
        violeta: "rgb(var(--violeta) / <alpha-value>)",
        acento: "rgb(var(--acento) / <alpha-value>)",
        bg: "rgb(var(--bg) / <alpha-value>)",
        surface: "rgb(var(--surface) / <alpha-value>)",
        "surface-alt": "rgb(var(--surface-alt) / <alpha-value>)",
        borde: "rgb(var(--borde) / <alpha-value>)",
        texto: "rgb(var(--texto) / <alpha-value>)",
        "texto-muted": "rgb(var(--texto-muted) / <alpha-value>)",
      },
      fontFamily: {
        sans: ["Inter", "system-ui", "sans-serif"],
        display: ["'Space Grotesk'", "Inter", "sans-serif"],
        mono: ["'JetBrains Mono'", "ui-monospace", "monospace"],
      },
    },
  },
  plugins: [],
};

export default config;
