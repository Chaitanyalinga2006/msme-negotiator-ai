/** @type {import('tailwindcss').Config} */
export default {
  darkMode: "class",
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  theme: {
    extend: {
      fontFamily: {
        sans: ["Inter", "system-ui", "sans-serif"],
        mono: ["JetBrains Mono", "ui-monospace", "monospace"],
      },
      colors: {
        obsidian: {
          950: "#06060a",
          900: "#0b0b12",
          850: "#11111c",
          800: "#171726",
        },
      },
      boxShadow: {
        glow: "0 0 32px -8px rgba(139, 92, 246, 0.35)",
        "glow-sm": "0 0 18px -6px rgba(168, 85, 247, 0.3)",
      },
    },
  },
  plugins: [],
};
