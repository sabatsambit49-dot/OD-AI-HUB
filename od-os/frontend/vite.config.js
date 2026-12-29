import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import path from 'path'

// https://vitejs.dev/config/
export default defineConfig({
  plugins: [react()],
  resolve: {
    alias: {
      '@': path.resolve(__dirname, './src'),
    },
  },
  server: {
    host: '0.0.0.0',
    port: 3100,
    allowedHosts: true,
    proxy: {
      '/api/v1': {
        target: 'http://localhost:8100',
        changeOrigin: true,
      },
      '/static': {
        target: 'http://localhost:8100',
        changeOrigin: true,
      },
      '/images': {
        target: 'http://localhost:8100',
        changeOrigin: true,
      }
    }
  },
  preview: {
    host: '0.0.0.0',
    port: 3100,
    allowedHosts: true,
    proxy: {
      '/api/v1': {
        target: 'http://127.0.0.1:8100',
        changeOrigin: true,
      },
      '/static': {
        target: 'http://127.0.0.1:8100',
        changeOrigin: true,
      },
      '/images': {
        target: 'http://127.0.0.1:8100',
        changeOrigin: true,
      }
    }
  }
})
