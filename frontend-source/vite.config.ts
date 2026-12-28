import { fileURLToPath, URL } from 'node:url'

import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'
import vueJsx from '@vitejs/plugin-vue-jsx'
import { createHtmlPlugin } from 'vite-plugin-html';

const apiTarget = process.env.VITE_API_TARGET || 'http://127.0.0.1:8000';
const basePath = process.env.VITE_BASE || '/tips/';

// https://vite.dev/config/
export default defineConfig({
  base: basePath,
  plugins: [
    vue(),
    vueJsx(),
    createHtmlPlugin({
      inject: {
        data: {
          version: new Date().getTime(), // 生成时间戳作为版本号
        },
      },
    }),
  ],
  resolve: {
    alias: {
      '@': fileURLToPath(new URL('./src', import.meta.url))
    },
  },
  server: {
    hmr: true,
    proxy: {
      '/media/': { target: apiTarget, changeOrigin: true },
      '/tips_data/': { target: apiTarget, changeOrigin: true },
      '/tips_api': {
        target: apiTarget,
        changeOrigin: true,
      },
    },
  },
  build: {
    outDir: '../frontend',
    emptyOutDir: true,
    rollupOptions: {
      onwarn(warning, warn) {
        if (warning.code === 'MODULE_LEVEL_DIRECTIVE') {
          return;
        }
        warn(warning);
      }
    }
  },
})
