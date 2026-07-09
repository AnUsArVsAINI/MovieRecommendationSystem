/** @type {import('tailwindcss').Config} */
export default {
  content: [
    "./index.html",
    "./src/**/*.{js,ts,jsx,tsx}",
  ],
  theme: {
    extend: {
      fontFamily: {
        sans: ['Inter', 'system-ui', 'sans-serif'],
      },
      colors: {
        brand: {
          50:  '#f0f4ff',
          100: '#dce8ff',
          200: '#b9d0ff',
          300: '#85acff',
          400: '#507cff',
          500: '#2d52ff',
          600: '#1430f5',
          700: '#1024e1',
          800: '#131eb6',
          900: '#151d8f',
          950: '#0e1260',
        },
        surface: {
          900: '#0a0e1a',
          800: '#111827',
          700: '#1a2235',
          600: '#243049',
          500: '#2e3d5c',
        },
      },
      backgroundImage: {
        'hero-gradient': 'linear-gradient(135deg, #0a0e1a 0%, #111827 50%, #1a2235 100%)',
        'card-gradient': 'linear-gradient(145deg, rgba(26,34,53,0.9) 0%, rgba(17,24,39,0.95) 100%)',
        'brand-gradient': 'linear-gradient(135deg, #2d52ff 0%, #7c3aed 100%)',
      },
      boxShadow: {
        'glow': '0 0 20px rgba(45, 82, 255, 0.3)',
        'glow-lg': '0 0 40px rgba(45, 82, 255, 0.4)',
        'card': '0 4px 24px rgba(0,0,0,0.4)',
      },
      animation: {
        'fade-in': 'fadeIn 0.4s ease-out',
        'slide-up': 'slideUp 0.5s ease-out',
        'pulse-slow': 'pulse 3s ease-in-out infinite',
      },
      keyframes: {
        fadeIn: {
          '0%': { opacity: '0' },
          '100%': { opacity: '1' },
        },
        slideUp: {
          '0%': { opacity: '0', transform: 'translateY(20px)' },
          '100%': { opacity: '1', transform: 'translateY(0)' },
        },
      },
    },
  },
  plugins: [],
}
