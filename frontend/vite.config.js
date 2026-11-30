import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';
export default defineConfig({
    plugins: [react()],
    build: {
        outDir: 'dist',
        emptyOutDir: true,
        // Monaco is intentionally isolated behind React.lazy in Script Studio.
        // Its optional editor chunk is large but never blocks the dashboard boot.
        chunkSizeWarningLimit: 3500,
    },
    server: {
        host: '127.0.0.1',
        port: 5178,
        proxy: {
            '/api': 'http://127.0.0.1:8788',
            '/ws': { target: 'ws://127.0.0.1:8788', ws: true },
            '/media': 'http://127.0.0.1:8788'
        }
    }
});
