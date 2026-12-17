/** @type {import('tailwindcss').Config} */
export default {
  darkMode: 'class',
  content: ['./index.html', './src/**/*.{js,ts,jsx,tsx}'],
  theme: {
    extend: {
      colors: {
        midnight: '#070B18',
        slatecard: '#111827',
        cyanaccent: '#22D3EE',
        violetaccent: '#8B5CF6',
        emeraldok: '#22C55E',
        amberwarn: '#F59E0B',
        reddanger: '#EF4444',
      },
      fontFamily: {
        sans: ['Inter', 'system-ui', '-apple-system', 'Segoe UI', 'sans-serif'],
        mono: ['JetBrains Mono', 'ui-monospace', 'SFMono-Regular', 'monospace'],
      },
      boxShadow: {
        glass: '0 8px 32px rgba(0, 0, 0, 0.35), inset 0 1px 0 rgba(255, 255, 255, 0.08)',
        glow: '0 0 28px rgba(34, 211, 238, 0.25)',
      },
    },
  },
  plugins: [],
}
