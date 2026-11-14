import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// In dev, the frontend calls /api/* and Vite forwards it to the FastAPI server.
// In Docker, nginx does the same thing (see nginx.conf).
export default defineConfig({
  plugins: [react()],
  server: {
    proxy: {
      '/api': {
        target: process.env.API_URL ?? 'http://localhost:8000',
        rewrite: (path) => path.replace(/^\/api/, ''),
      },
    },
  },
})
