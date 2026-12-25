/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,ts,jsx,tsx}'],
  theme: {
    extend: {
      colors: {
        canvas: '#050505',
        surface: '#1D1D1D',
        elevated: '#262626',
        gridline: '#2E2E2E',
        limeaccent: '#B9F54F',
        orangeaccent: '#FF9B2F',
        muted: '#8C8C8C',
      },
      fontFamily: {
        display: ['"Oswald"', '"Bebas Neue"', 'ui-sans-serif', 'system-ui', 'sans-serif'],
        sans: ['"Inter"', 'ui-sans-serif', 'system-ui', 'sans-serif'],
      },
      borderRadius: {
        card: '28px',
        'card-lg': '32px',
        tooltip: '16px',
      },
    },
  },
  plugins: [],
}
