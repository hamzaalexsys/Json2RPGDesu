/** @type {import('tailwindcss').Config} */
export default {
  content: [
    "./index.html",
    "./src/**/*.{js,ts,jsx,tsx}",
  ],
  theme: {
    extend: {
      colors: {
        // Visual Novel theme colors
        vn: {
          dark: '#0a0a0f',
          darker: '#050508',
          primary: '#ff6b9d',
          secondary: '#00d4ff',
          accent: '#ffd700',
          text: '#ffffff',
          muted: '#8892b0',
          dialogueBg: 'rgba(10, 10, 15, 0.95)',
        }
      },
      fontFamily: {
        display: ['Cinzel', 'serif'],
        body: ['Noto Sans JP', 'sans-serif'],
        dialogue: ['Source Han Sans', 'Noto Sans JP', 'sans-serif'],
      },
      animation: {
        'fade-in': 'fadeIn 0.5s ease-out',
        'slide-up': 'slideUp 0.3s ease-out',
        'slide-in-right': 'slideInRight 0.3s ease-out',
        'typewriter': 'typewriter 0.05s steps(1) forwards',
        'blink': 'blink 1s step-end infinite',
        'pulse-glow': 'pulseGlow 2s ease-in-out infinite',
        'shake': 'shake 0.5s ease-in-out',
      },
      keyframes: {
        fadeIn: {
          '0%': { opacity: '0' },
          '100%': { opacity: '1' },
        },
        slideUp: {
          '0%': { transform: 'translateY(20px)', opacity: '0' },
          '100%': { transform: 'translateY(0)', opacity: '1' },
        },
        slideInRight: {
          '0%': { transform: 'translateX(20px)', opacity: '0' },
          '100%': { transform: 'translateX(0)', opacity: '1' },
        },
        blink: {
          '0%, 100%': { opacity: '1' },
          '50%': { opacity: '0' },
        },
        pulseGlow: {
          '0%, 100%': { boxShadow: '0 0 5px rgba(255, 107, 157, 0.5)' },
          '50%': { boxShadow: '0 0 20px rgba(255, 107, 157, 0.8)' },
        },
        shake: {
          '0%, 100%': { transform: 'translateX(0)' },
          '10%, 30%, 50%, 70%, 90%': { transform: 'translateX(-5px)' },
          '20%, 40%, 60%, 80%': { transform: 'translateX(5px)' },
        },
      },
      backgroundImage: {
        'gradient-radial': 'radial-gradient(var(--tw-gradient-stops))',
        'vn-gradient': 'linear-gradient(135deg, #0a0a0f 0%, #1a1a2e 100%)',
      },
    },
  },
  plugins: [],
};

