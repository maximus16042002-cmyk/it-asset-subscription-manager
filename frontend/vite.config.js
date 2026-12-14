import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// envDir '..' -> Vite reads VITE_API_URL from the repository root .env,
// the same file the backend uses.
export default defineConfig({
  plugins: [react()],
  envDir: '..',
  server: { port: 5173 },
})
