import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { defineConfig } from '@playwright/test'

// End-to-end tests against the real backend (GnuCOBOL + offline fake AI), not the MSW mocks.
// Run with: npm run test:e2e:api
const apiPort = 8001
const webPort = 5174
const uvicorn =
  process.platform === 'win32' ? 'backend\\.venv\\Scripts\\uvicorn' : 'backend/.venv/bin/uvicorn'

export default defineConfig({
  testDir: './tests-api',
  // The branch and trap searches may use 40 s of a run, and more on a busy laptop.
  timeout: 240_000,
  webServer: [
    {
      command: `${uvicorn} --app-dir backend app.main:app --port ${apiPort}`,
      url: `http://localhost:${apiPort}/api/v1/health`,
      reuseExistingServer: false,
      env: {
        PARITYLOOP_AI: 'fake',
        PARITYLOOP_WORK_DIR: join(tmpdir(), `parityloop-e2e-${Date.now()}`),
        CORS_ORIGINS: `http://localhost:${webPort}`,
      },
    },
    {
      command: `npx vite --mode api --port ${webPort} --strictPort`,
      url: `http://localhost:${webPort}`,
      reuseExistingServer: false,
      env: { VITE_API_BASE_URL: `http://localhost:${apiPort}` },
    },
  ],
  use: {
    baseURL: `http://localhost:${webPort}`,
    // Most tests start signed in; sign-in itself is tested in tests/login.spec.ts.
    storageState: {
      cookies: [],
      origins: [
        {
          origin: `http://localhost:${webPort}`,
          localStorage: [{ name: 'parityloop.session', value: '{"name":"Test Developer","role":"developer"}' }],
        },
      ],
    },
  },
  projects: [{ name: 'chromium', use: { browserName: 'chromium' } }],
})
