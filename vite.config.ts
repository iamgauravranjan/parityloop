/// <reference types="vitest/config" />
import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'
import { defineConfig } from 'vite'

// https://vite.dev/config/
export default defineConfig({
  plugins: [react(), tailwindcss()],
  test: {
    // Playwright specs in tests/ run with `npx playwright test`, not Vitest.
    include: ['src/**/*.test.{ts,tsx}'],
  },
})
