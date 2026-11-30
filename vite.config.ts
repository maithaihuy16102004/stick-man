import {defineConfig} from 'vite';
import mcPlugin from '@motion-canvas/vite-plugin';
import ffmpegPlugin from '@motion-canvas/ffmpeg';

const motionCanvas = (mcPlugin as any).default || mcPlugin;
const motionCanvasFfmpeg = (ffmpegPlugin as any).default || ffmpegPlugin;

export default defineConfig({
  plugins: [
    motionCanvas({
      project: [
        './motioncanvas/project.ts',
        './motioncanvas/project.production.ts',
      ],
    }),
    motionCanvasFfmpeg(),
  ],
  resolve: {
    alias: {
      '@': '/motioncanvas',
    },
  },
  server: {
    port: 9000,
    open: false,
    watch: {
      ignored: ['**/output/**', '**/cache/**', '**/.staging_*', '**/node_modules/**', '**/.git/**'],
    },
  },
});
