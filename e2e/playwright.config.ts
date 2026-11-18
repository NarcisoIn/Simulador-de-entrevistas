import { defineConfig, devices } from "@playwright/test";
import path from "node:path";
import { fileURLToPath } from "node:url";

const aqui = path.dirname(fileURLToPath(import.meta.url));
export const AUDIO_FALSO = path.resolve(aqui, "../backend/tests/fixtures/respuesta.wav");

const microfonoFalso = [
  "--use-fake-ui-for-media-stream",
  "--use-fake-device-for-media-stream",
  `--use-file-for-fake-audio-capture=${AUDIO_FALSO}`,
  "--autoplay-policy=no-user-gesture-required",
];

export default defineConfig({
  testDir: "./pruebas",
  outputDir: "./test-results",
  fullyParallel: false,
  workers: 1, // un solo backend en memoria con una inferencia a la vez
  retries: 0,
  timeout: 90_000,
  expect: { timeout: 15_000 },
  reporter: [["list"], ["html", { outputFolder: "playwright-report", open: "never" }]],
  use: {
    baseURL: process.env.E2E_BASE_URL ?? "http://localhost:8000",
    trace: "retain-on-failure",
    locale: "es-MX",
    permissions: ["microphone"],
    launchOptions: { args: microfonoFalso },
  },
  projects: [
    {
      name: "escritorio",
      use: { ...devices["Desktop Chrome"], viewport: { width: 1440, height: 900 }, deviceScaleFactor: 1 },
    },
    {
      name: "movil",
      use: {
        ...devices["Desktop Chrome"],
        viewport: { width: 390, height: 844 },
        deviceScaleFactor: 2,
        isMobile: true,
        hasTouch: true,
      },
    },
  ],
});
