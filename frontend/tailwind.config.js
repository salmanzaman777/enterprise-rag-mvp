/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,jsx}"],
  theme: {
    extend: {
      fontFamily: {
        sans: ['"Open Sans"', "Aptos", "ui-sans-serif", "system-ui", "-apple-system", "Segoe UI", "Arial", "sans-serif"],
        mono: ['"JetBrains Mono"', "ui-monospace", "SFMono-Regular", "Consolas", "monospace"],
      },
      colors: {
        deloitte: {
          green: "#86BC25",
          greenHover: "#6EA01E",
          greenMid: "#26890D",
          greenDeep: "#046A38",
          teal: "#0D8390",
          blue: "#007CB0",
          grayDark: "#222222",
          grayMuted: "#53565A",
          grayBorder: "#D0D0CE",
          grayLight: "#F4F4F4",
        },
      },
    },
  },
  plugins: [],
};
