import { defineConfig, loadEnv } from 'vite'
import react from '@vitejs/plugin-react'

const withNoTrailingSlash = (value) => String(value || '').replace(/\/+$/, '')

// https://vitejs.dev/config/
export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, process.cwd(), '')
  const apiProxyTarget = withNoTrailingSlash(
    env.VITE_DEV_API_PROXY_TARGET || env.VITE_API_BASE_URL || 'http://localhost:8080'
  )
  const renderProxyTarget = withNoTrailingSlash(
    env.VITE_DEV_RENDER_PROXY_TARGET || 'http://localhost:3100'
  )

  return {
    plugins: [react()],
    server: {
      allowedHosts: [
        'hitspemudabatak.com',
        'www.hitspemudabatak.com'
      ],
      proxy: {
        '/api': {
          target: apiProxyTarget,
          changeOrigin: true,
        },
        '/videos': {
          target: apiProxyTarget,
          changeOrigin: true,
        },
        '/thumbnails': {
          target: apiProxyTarget,
          changeOrigin: true,
        },
        '/gallery': {
          target: apiProxyTarget,
          changeOrigin: true,
        },
        '/video': {
          target: apiProxyTarget,
          changeOrigin: true,
        },
        '/render': {
          target: renderProxyTarget,
          changeOrigin: true,
        }
      }
    }
  }
})
