import type { Config } from "tailwindcss";

const config: Config = {
  darkMode: ["class"],
  content: [
    "./app/**/*.{ts,tsx}",
    "./components/**/*.{ts,tsx}",
    "./lib/**/*.{ts,tsx}",
  ],
  theme: {
    extend: {
      colors: {
        background: "rgb(var(--sw-background) / <alpha-value>)",
        surface: "rgb(var(--sw-surface) / <alpha-value>)",
        foreground: "rgb(var(--sw-text) / <alpha-value>)",
        muted: "rgb(var(--sw-muted) / <alpha-value>)",
        border: "rgb(var(--sw-border) / <alpha-value>)",
        primary: "rgb(var(--sw-primary) / <alpha-value>)",
        blue: "rgb(var(--sw-blue) / <alpha-value>)",
        teal: "rgb(var(--sw-teal) / <alpha-value>)",
        violet: "rgb(var(--sw-violet) / <alpha-value>)",
        success: "rgb(var(--sw-success) / <alpha-value>)",
        warning: "rgb(var(--sw-warning) / <alpha-value>)",
        danger: "rgb(var(--sw-danger) / <alpha-value>)",
        info: "rgb(var(--sw-info) / <alpha-value>)",
      },
      fontFamily: {
        sans: ["var(--font-inter)", "system-ui", "sans-serif"],
        mono: ["var(--font-jetbrains)", "ui-monospace", "monospace"],
      },
      borderRadius: {
        xl: "0.875rem",
        "2xl": "1.125rem",
      },
      boxShadow: {
        card: "0 1px 2px rgba(16,24,40,0.05), 0 1px 3px rgba(16,24,40,0.06)",
        lifted: "0 12px 32px -12px rgba(16,24,40,0.25)",
      },
      keyframes: {
        "fade-in": {
          from: { opacity: "0", transform: "translateY(6px)" },
          to: { opacity: "1", transform: "translateY(0)" },
        },
      },
      animation: {
        "fade-in": "fade-in 0.35s ease-out both",
      },
    },
  },
  plugins: [],
};

export default config;
