/** @type {import('tailwindcss').Config} */
export default {
  content: [
    "./index.html",
    "./src/**/*.{js,ts,jsx,tsx}",
  ],
  theme: {
    extend: {
      colors: {
        primary: {
          50: '#f0faf5',
          100: '#dff3e9',
          200: '#bee8d4',
          300: '#92d7b6',
          400: '#5dbf91',
          500: '#2f9e6a',
          600: '#1a7a4a',
          700: '#1b603f',
          800: '#1a4c34',
          900: '#173f2d',
        },
      },
    },
  },
  plugins: [],
}
