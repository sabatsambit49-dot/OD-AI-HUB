/** @type {import('tailwindcss').Config} */
export default {
  content: [
    "./index.html",
    "./src/**/*.{js,ts,jsx,tsx}",
  ],
  darkMode: "class",
  theme: {
    extend: {
      colors: {
        "ivory-bg": "#F7F3EA",
        "sandstone-soft": "#E5D4B8",
        "charcoal-main": "#20201D",
        "terracotta": "#A65A3A",
        "terracotta-hover": "#8F4A2D",
        "aged-bronze": "#8C684B",
        "muted-olive": "#68705A",
        "card-white": "#FFFFFF",
        "primary": "#A65A3A",
        "primary-container": "#8C684B",
        "on-primary": "#ffffff",
        "on-primary-container": "#ffffff",
        "secondary": "#8C684B",
        "secondary-container": "#E5D4B8",
        "on-secondary": "#20201D",
        "on-secondary-container": "#20201D",
        "tertiary": "#68705A",
        "tertiary-container": "#E5D4B8",
        "on-tertiary": "#ffffff",
        "cream": "#F7F3EA",
        "background": "#F7F3EA",
        "surface": "#FFFFFF",
        "on-surface": "#20201D",
        "on-surface-variant": "#8C684B",
        "surface-container-lowest": "#FFFFFF",
        "surface-container-low": "#FAF7F2",
        "surface-container": "#F4EFEA",
        "surface-container-high": "#EFE8DE",
        "surface-container-highest": "#E5D4B8",
        "surface-dim": "#DAD0C4",
        "outline": "#8C684B",
        "outline-variant": "#E5D4B8",
        "error": "#ba1a1a",
        "error-dark": "#93000a",
        "on-error": "#ffffff",
        "error-container": "#ffdad6",
        "on-error-container": "#410002"
      },
      fontFamily: {
        headline: ["Noto Serif", "serif"],
        display: ["Noto Serif", "serif"],
        body: ["Inter", "sans-serif"],
        label: ["Public Sans", "sans-serif"]
      },
      boxShadow: {
        'curator': '0 10px 30px -10px rgba(140, 104, 75, 0.14), 0 4px 10px -4px rgba(32, 32, 29, 0.06)',
        'curator-lg': '0 24px 48px -16px rgba(166, 90, 58, 0.18), 0 8px 20px -6px rgba(32, 32, 29, 0.08)',
        'terracotta-glow': '0 10px 28px -6px rgba(166, 90, 58, 0.35)'
      },
      keyframes: {
        fadeIn: {
          '0%': { opacity: '0' },
          '100%': { opacity: '1' },
        },
        slideUp: {
          '0%': { opacity: '0', transform: 'translate3d(0, 18px, 0)' },
          '100%': { opacity: '1', transform: 'translate3d(0, 0, 0)' },
        },
        scaleIn: {
          '0%': { opacity: '0', transform: 'scale(0.95) translate3d(0, 8px, 0)' },
          '100%': { opacity: '1', transform: 'scale(1) translate3d(0, 0, 0)' },
        },
        pageEnter: {
          '0%': { opacity: '0', transform: 'translate3d(0, 10px, 0)' },
          '100%': { opacity: '1', transform: 'translate3d(0, 0, 0)' },
        },
        floatSlow: {
          '0%, 100%': { transform: 'translate3d(0, 0, 0) scale(1)' },
          '50%': { transform: 'translate3d(0, -14px, 0) scale(1.03)' },
        },
        floatReverse: {
          '0%, 100%': { transform: 'translate3d(0, 0, 0) scale(1)' },
          '50%': { transform: 'translate3d(10px, 12px, 0) scale(0.97)' },
        },
        shimmer: {
          '0%': { backgroundPosition: '-200% 0' },
          '100%': { backgroundPosition: '200% 0' },
        },
        toastIn: {
          '0%': { opacity: '0', transform: 'translate3d(0, 20px, 0) scale(0.96)' },
          '100%': { opacity: '1', transform: 'translate3d(0, 0, 0) scale(1)' },
        },
      },
      animation: {
        'fade-in': 'fadeIn 0.28s cubic-bezier(0.22, 1, 0.36, 1) both',
        'fadeIn': 'fadeIn 0.28s cubic-bezier(0.22, 1, 0.36, 1) both',
        'slide-up': 'slideUp 0.48s cubic-bezier(0.22, 1, 0.36, 1) both',
        'scale-in': 'scaleIn 0.32s cubic-bezier(0.22, 1, 0.36, 1) both',
        'page-enter': 'pageEnter 0.38s cubic-bezier(0.22, 1, 0.36, 1) backwards',
        'float-slow': 'floatSlow 9s ease-in-out infinite',
        'float-reverse': 'floatReverse 11s ease-in-out infinite',
        'shimmer': 'shimmer 2.2s linear infinite',
        'spin-slow': 'spin 28s linear infinite',
        'toast-in': 'toastIn 0.34s cubic-bezier(0.22, 1, 0.36, 1) both',
      }
    },
  },
  plugins: [],
}
