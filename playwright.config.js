const { defineConfig, devices } = require('@playwright/test');
const { spawn } = require('child_process');
const fs = require('fs');
const path = require('path');

// Endpoint security blocks ~/Library/Application Support/Firefox, and Firefox
// before 153.6 hangs headless when it cannot read profiles.ini there.
const firefoxHome = path.join(__dirname, 'build/firefox-home');
fs.mkdirSync(firefoxHome, { recursive: true });
const firefoxEnv = { ...process.env, CFFIXED_USER_HOME: firefoxHome };

// While the display sleeps, macOS keeps every window buffer WebKit draws, until
// it runs out and the window server crashes. Keep the display on until we exit.
if (process.platform === 'darwin') {
  spawn('caffeinate', ['-du', '-w', String(process.pid)], { stdio: 'ignore' }).unref();
}

module.exports = defineConfig({
  testDir: './tests',
  outputDir: 'build/test-results',
  fullyParallel: true,
  workers: process.env.CI ? undefined : 3,
  reporter: 'list',
  use: { baseURL: 'http://127.0.0.1:4185' },
  projects: [
    { name: 'chromium', use: { ...devices['Desktop Chrome'] } },
    { name: 'firefox', use: { ...devices['Desktop Firefox'], launchOptions: { env: firefoxEnv } } },
    { name: 'webkit', use: { ...devices['Desktop Safari'] } }
  ],
  webServer: {
    command: 'python3 -m http.server 4185 --bind 127.0.0.1',
    port: 4185,
    stderr: 'ignore',
    reuseExistingServer: !process.env.CI
  }
});
