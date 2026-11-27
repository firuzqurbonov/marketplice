import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

const target = process.env.FRONTEND_API_TARGET || 'http://127.0.0.1:8001';
const proxy = {
  '/backend': {
    target,
    changeOrigin: true,
    rewrite: path => path.replace(/^\/backend/, ''),
  },
};

export default defineConfig({
  plugins: [react()],
  server: { proxy },
  preview: { proxy },
});
