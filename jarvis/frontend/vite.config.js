import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// https://vite.dev/config/
export default defineConfig({
  plugins: [react()],
  // The server only accepts these ports, so don't move to the next one when they are taken
  server: { port: 5173, strictPort: true },
  preview: { port: 4173, strictPort: true },
})
