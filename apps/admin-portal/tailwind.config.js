module.exports = {
  content: [
    './src/**/*.{js,ts,jsx,tsx,mdx}',
    '../design-system/src/**/*.{js,ts,jsx,tsx}',
  ],
  theme: {
    extend: {
      fontFamily: {
        sans: ['Inter', 'system-ui', 'sans-serif'],
      },
    },
  },
  plugins: [],
};
