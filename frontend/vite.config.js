import { defineConfig } from 'vite'
  import react from '@vitejs/plugin-react'

  export default defineConfig({
    plugins: [react()],
    server: {
      host: '0.0.0.0',
      port: 5173,
      // https:true тут НЕ работает: в Vite 5 без @vitejs/plugin-basic-ssl
      // сертификат не генерируется, порт остаётся на чистом HTTP. Открывай
      // именно http://localhost:5173. Для плагина КриптоПро localhost —
      // безопасный контекст, HTTP достаточно.
      proxy: {
        '/api': {
          target: 'http://localhost:8000',
          changeOrigin: true,
        },
        '/media': {
          target: 'http://localhost:8000',
          changeOrigin: true,
        },
      },
    },
  })