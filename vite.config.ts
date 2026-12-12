/// <reference types="vitest/config" />
import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'
import { defineConfig } from 'vite'

// https://vite.dev/config/
export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: {
    // The Python backend (its .venv alone is thousands of files) is not frontend code.
    watch: { ignored: ['**/backend/**', '**/test-results/**', '**/playwright-report/**'] },
  },
  test: {
    // Playwright specs in tests/ run with `npx playwright test`, not Vitest.
    include: ['src/**/*.test.{ts,tsx}'],
  },
})
