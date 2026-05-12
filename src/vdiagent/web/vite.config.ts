import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

// https://vitejs.dev/config/
export default defineConfig({
  plugins: [react()],
  base: '/web/', // 确保资源在 /web/ 下正确加载
  build: {
    outDir: 'dist',
  }
});
