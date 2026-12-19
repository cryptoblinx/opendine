import type { Config } from 'tailwindcss'
import colors from 'tailwindcss/colors'

const config: Config = {
  darkMode: ['class'],
  content: [
    './src/pages/**/*.{js,ts,jsx,tsx,mdx}',
    './src/components/**/*.{js,ts,jsx,tsx,mdx}',
    './src/app/**/*.{js,ts,jsx,tsx,mdx}',
  ],
  theme: {
    extend: {
      colors: {
        /* ── Shadcn compatibility ───────────────────────────────────── */
        border:     'var(--line)',
        input:      'var(--line)',
        ring:       'var(--accent)',
        background: 'var(--bg)',
        foreground: 'var(--ink)',
        primary: {
          DEFAULT:    'var(--accent)',
          foreground: '#fff',
        },
        secondary: {
          DEFAULT:    'var(--line-2)',
          foreground: 'var(--ink)',
        },
        destructive: {
          DEFAULT:    'var(--red)',
          foreground: '#fff',
        },
        muted: {
          DEFAULT:    'var(--line-2)',
          foreground: 'var(--ink-3)',
        },
        accent: {
          DEFAULT:    'var(--line-2)',
          foreground: 'var(--ink)',
        },
        card: {
          DEFAULT:    'var(--paper)',
          foreground: 'var(--ink)',
        },
        popover: {
          DEFAULT:    'var(--paper)',
          foreground: 'var(--ink)',
        },
        /* ── OpenDine palette tokens ────────────────────────────────────── */
        bg:    'var(--bg)',
        paper: 'var(--paper)',
        ink: {
          DEFAULT: 'var(--ink)',
          2:       'var(--ink-2)',
          3:       'var(--ink-3)',
        },
        night: {
          DEFAULT: 'var(--night)',
          2:       'var(--night-2)',
        },
        'brand-accent': {
          DEFAULT: 'var(--accent)',
          2:       'var(--accent-2)',
          3:       'var(--accent-3)',
        },
        line: {
          DEFAULT: 'var(--line)',
          2:       'var(--line-2)',
        },
        // Brand colour as DEFAULT (`text-green`, `bg-red`) PLUS Tailwind's
        // numbered shades (`bg-green-100`, `text-red-600`). These used to be
        // plain strings, which REPLACES the palette: every numbered shade of
        // these four colours compiled to nothing, so badges rendered
        // uncoloured and white-on-green buttons were invisible (the takeaway
        // "Marcar listo" button among them). tailwindPalettes.test.ts pins this.
        green: { ...colors.green, DEFAULT: 'var(--green)' },
        red:   { ...colors.red,   DEFAULT: 'var(--red)' },
        amber: { ...colors.amber, DEFAULT: 'var(--amber)' },
        blue:  { ...colors.blue,  DEFAULT: 'var(--blue)' },
      },
      fontFamily: {
        // `--font-arabic` is set on <html> only for locale ar. When it is unset
        // the var() fallback is the previous family, so LTR pages stay on
        // Fraunces / Inter / Epilogue. Arabic glyphs missing from those faces
        // then use IBM Plex Sans Arabic.
        serif:    ['var(--font-fraunces)', 'var(--font-arabic, serif)', 'serif'],
        sans:     ['var(--font-arabic, var(--font-inter))', 'var(--font-inter)', 'system-ui', 'sans-serif'],
        mono:     ['var(--font-mono)', 'ui-monospace', 'monospace'],
        epilogue: ['var(--font-epilogue)', 'var(--font-arabic, sans-serif)', 'sans-serif'],
      },
      borderRadius: {
        lg: 'var(--radius)',
        md: 'calc(var(--radius) - 2px)',
        sm: 'calc(var(--radius) - 4px)',
      },
      transitionTimingFunction: {
        spring: 'cubic-bezier(.2,.8,.2,1)',
        op:     'cubic-bezier(.4,0,.2,1)',
      },
      keyframes: {
        shimmer: {
          '0%':   { backgroundPosition: '200% 0' },
          '100%': { backgroundPosition: '-200% 0' },
        },
        'row-flash': {
          '0%':   { background: 'color-mix(in oklab, var(--accent) 10%, transparent)' },
          '100%': { background: 'transparent' },
        },
        'page-in': {
          from: { opacity: '0', transform: 'translateY(8px)' },
          to:   { opacity: '1', transform: 'none' },
        },
        'scale-in': {
          from: { transform: 'scale(.93)', opacity: '0' },
          to:   { transform: 'none',       opacity: '1' },
        },
        'fade-in': {
          from: { opacity: '0' },
          to:   { opacity: '1' },
        },
        'slide-in': {
          from: { opacity: '0', transform: 'translateY(-6px)' },
          to:   { opacity: '1', transform: 'none' },
        },
        shake: {
          '0%,100%': { transform: 'translateX(0)' },
          '20%':     { transform: 'translateX(-4px)' },
          '40%':     { transform: 'translateX(4px)' },
          '60%':     { transform: 'translateX(-3px)' },
          '80%':     { transform: 'translateX(3px)' },
        },
        'draw-check': {
          to: { strokeDashoffset: '0' },
        },
        'pulse-ring': {
          '0%':   { transform: 'scale(.7)',  opacity: '.9' },
          '100%': { transform: 'scale(1.18)', opacity: '0' },
        },
        'live-pulse': {
          '0%':   { boxShadow: '0 0 0 0 color-mix(in oklab, var(--green) 60%, transparent)' },
          '70%':  { boxShadow: '0 0 0 7px color-mix(in oklab, var(--green) 0%, transparent)' },
          '100%': { boxShadow: '0 0 0 0 color-mix(in oklab, var(--green) 0%, transparent)' },
        },
        spin: {
          to: { transform: 'rotate(360deg)' },
        },
        fall: {
          '0%':   { transform: 'translateY(-20px) rotate(0deg)',   opacity: '1' },
          '100%': { transform: 'translateY(110vh) rotate(720deg)', opacity: '0' },
        },
        breathe: {
          '0%,100%': { transform: 'scale(1) translate(0,0)',        opacity: '.55' },
          '50%':     { transform: 'scale(1.15) translate(-3%,2%)',  opacity: '.85' },
        },
        'reveal-up': {
          from: { opacity: '0', transform: 'translateY(18px)', filter: 'blur(2px)' },
          to:   { opacity: '1', transform: 'none',             filter: 'none' },
        },
      },
      animation: {
        shimmer:     'shimmer 1.5s infinite',
        'row-flash': 'row-flash .7s ease',
        'page-in':   'page-in .28s cubic-bezier(.2,.8,.2,1)',
        'scale-in':  'scale-in .25s cubic-bezier(.2,.8,.2,1)',
        'fade-in':   'fade-in .2s ease',
        'slide-in':  'slide-in .25s cubic-bezier(.2,.8,.2,1)',
        shake:       'shake .35s ease',
        'pulse-ring': 'pulse-ring 1.2s cubic-bezier(.2,.8,.2,1) forwards',
        'live-pulse': 'live-pulse 1.6s infinite',
        spin:        'spin .7s linear infinite',
        fall:        'fall linear forwards',
        breathe:     'breathe 7s ease-in-out infinite',
        'reveal-up': 'reveal-up .9s ease both',
      },
    },
  },
  plugins: [require('tailwindcss-animate'), require('@tailwindcss/typography')],
}

export default config
