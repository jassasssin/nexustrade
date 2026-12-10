const { defineConfig } = require("cypress");
const fs = require("fs");
const path = require("path");

const LOG_FILE = path.join(__dirname, "logs", "cypress-run.log");

module.exports = defineConfig({
  e2e: {
    // set by scripts/run.js (a freshly started backend) or by CYPRESS_BASE_URL
    baseUrl: process.env.CYPRESS_BASE_URL || "http://127.0.0.1:8030",
    specPattern: "cypress/e2e/**/*.cy.js",
    supportFile: "cypress/support/e2e.js",
    viewportWidth: 1440,
    viewportHeight: 900,
    defaultCommandTimeout: 10000,
    video: true,
    videoCompression: 32,
    screenshotsFolder: "screenshots",
    videosFolder: "videos",
    trashAssetsBeforeRuns: true,
    retries: { runMode: 0, openMode: 0 },
    reporter: "mochawesome",
    reporterOptions: {
      reportDir: "reports/json",
      overwrite: false,
      html: false,
      json: true,
      reportFilename: "cypress-[name]",
    },
    setupNodeEvents(on) {
      fs.mkdirSync(path.dirname(LOG_FILE), { recursive: true });
      fs.writeFileSync(LOG_FILE, ""); // fresh log for every run

      on("task", {
        // test-level logging: every step ends up in logs/cypress-run.log
        log(message) {
          const line = `${new Date().toISOString().slice(11, 23)} INFO  ${message}\n`;
          fs.appendFileSync(LOG_FILE, line);
          process.stdout.write(`      ${line}`);
          return null;
        },
      });

      // Chrome shows a "password found in a data breach" dialog after logging in with a well-known password;
      // that dialog swallows all further input, so password manager + leak detection are switched off.
      on("before:browser:launch", (browser, launchOptions) => {
        if (browser.family === "chromium") {
          launchOptions.args.push("--disable-features=PasswordLeakDetection,SafetyCheck");
          // headless Chrome's default window is smaller than the 1440x900 app viewport (plus the runner's command log),
          // which makes screenshots come out clipped - give it a bigger one
          launchOptions.args.push("--window-size=2000,1200", "--force-device-scale-factor=1");
          launchOptions.preferences = launchOptions.preferences || {};
          launchOptions.preferences.default = launchOptions.preferences.default || {};
          Object.assign(launchOptions.preferences.default, {
            credentials_enable_service: false,
            "profile.password_manager_enabled": false,
            "profile.password_manager_leak_detection": false,
          });
        }
        return launchOptions;
      });
    },
  },
});
