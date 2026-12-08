import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

export default defineConfig({
  plugins: [react()],
  server: {
    proxy: {
      // Use 127.0.0.1, not localhost: on Windows, Node resolves localhost to ::1 (IPv6)
      // but uvicorn listens on IPv4 only, so the proxy could not connect.
      '/api': 'http://127.0.0.1:8000',
    },
  },
})
