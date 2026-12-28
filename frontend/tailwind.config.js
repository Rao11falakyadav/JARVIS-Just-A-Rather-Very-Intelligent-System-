/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  theme: {
    extend: {
      colors: {
        navy: {
          950: "rgb(var(--nv-950) / <alpha-value>)",
          900: "rgb(var(--nv-900) / <alpha-value>)",
          850: "rgb(var(--nv-850) / <alpha-value>)",
          800: "rgb(var(--nv-800) / <alpha-value>)",
          700: "rgb(var(--nv-700) / <alpha-value>)",
        },
        cyan: {
          50: "rgb(var(--pri-50) / <alpha-value>)",
          100: "rgb(var(--pri-100) / <alpha-value>)",
          200: "rgb(var(--pri-200) / <alpha-value>)",
          300: "rgb(var(--pri-300) / <alpha-value>)",
          400: "rgb(var(--pri-400) / <alpha-value>)",
          500: "rgb(var(--pri-500) / <alpha-value>)",
          600: "rgb(var(--pri-600) / <alpha-value>)",
          700: "rgb(var(--pri-600) / <alpha-value>)",
          900: "rgb(var(--pri-900) / <alpha-value>)",
          950: "rgb(var(--pri-950) / <alpha-value>)",
        },
        blue: {
          200: "rgb(var(--sec-200) / <alpha-value>)",
          300: "rgb(var(--sec-300) / <alpha-value>)",
          400: "rgb(var(--sec-400) / <alpha-value>)",
          500: "rgb(var(--sec-500) / <alpha-value>)",
        },
        accent: {
          cyan: "rgb(var(--pri-400) / <alpha-value>)",
          blue: "rgb(var(--sec-500) / <alpha-value>)",
        },
      },
      fontFamily: {
        sans: ["Inter", "Segoe UI", "system-ui", "sans-serif"],
        display: ["Rajdhani", "Inter", "Segoe UI", "sans-serif"],
        mono: ["JetBrains Mono", "Cascadia Code", "Consolas", "monospace"],
      },
    },
  },
  plugins: [],
};
