import { defineConfig, devices } from '@playwright/test'

// Runs its own backend and frontend against the test database, so the
// development data is never touched. Needs: docker compose up -d --wait db
const API = 'http://localhost:8001'
const APP = 'http://localhost:5174'

export default defineConfig({
  testDir: './e2e',
  use: { baseURL: APP },
  projects: [{ name: 'chromium', use: { ...devices['Desktop Chrome'] } }],
  webServer: [
    {
      command:
        '.venv/bin/python -m app.db_setup && .venv/bin/python -m app.cli seed-demo && .venv/bin/uvicorn app.main:app --port 8001',
      cwd: '../backend',
      env: { POSTGRES_DB: 'bank_cheque_test', APP_ENV: 'development' },
      url: `${API}/api/v1/health`,
      reuseExistingServer: false,
    },
    {
      command: 'npm run dev -- --port 5174',
      env: { API_PROXY_TARGET: API },
      url: APP,
      reuseExistingServer: false,
    },
  ],
})
