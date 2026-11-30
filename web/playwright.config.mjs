import { defineConfig } from '@playwright/test';
import { mkdtempSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join, resolve } from 'node:path';

const python = process.env.CAPTA_TEST_PYTHON || 'python';
export default defineConfig({
  testDir: './e2e',
  workers: 1,
  use: {
    baseURL: 'http://127.0.0.1:8765',
    viewport: { width: 1440, height: 900 },
    launchOptions: { executablePath: process.env.CAPTA_TEST_CHROMIUM },
  },
  webServer: {
    command: `"${python}" -m app.run`,
    cwd: resolve('..'),
    env: { CAPTA_DATA: mkdtempSync(join(tmpdir(), 'capta-e2e-')) },
    url: 'http://127.0.0.1:8765/api/health',
    timeout: 30000,
  },
});
