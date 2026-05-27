/** @type {import('tailwindcss').Config} */
export default {
  content: [
    "./index.html",
    "./src/**/*.{js,ts,jsx,tsx}",
  ],
  theme: {
    extend: {
      colors: {
        // Aviation / monitoring dark theme
        slate: {
          950: '#0a0f1a',
        },
        accent: {
          DEFAULT: '#22d3ee', // cyan-400
          dark: '#164e63',
        },
      },
    },
  },
  plugins: [],
}
