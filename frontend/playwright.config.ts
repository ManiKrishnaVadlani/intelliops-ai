import {defineConfig} from '@playwright/test'
export default defineConfig({
  testDir:'./e2e',
  use:{baseURL:'http://localhost:5173',headless:true},
  webServer:{command:'node node_modules/vite/bin/vite.js --strictPort',url:'http://localhost:5173',reuseExistingServer:!process.env.CI},
})

