/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        midnight: { 950: "#070b22", 900: "#0b1030", 800: "#131a46", 700: "#1c2660" },
        indigo2: { 500: "#5b5bf0", 600: "#4a47e0", 100: "#e6e6ff" },
        teal2: { 400: "#2dd4bf", 500: "#14b8a6", 600: "#0d9488", 100: "#ccfbf1" },
        lav: { 50: "#f6f4ff", 100: "#ece8ff", 200: "#d9d2ff" },
      },
      fontFamily: { sans: ["Inter", "ui-sans-serif", "system-ui", "Segoe UI", "sans-serif"], serif: ["Georgia", "Cambria", "serif"] },
      boxShadow: { soft: "0 10px 30px -12px rgba(28,38,96,.25)", glow: "0 0 0 4px rgba(91,91,240,.15)" },
    },
  },
  plugins: [],
};
