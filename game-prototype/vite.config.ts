import { defineConfig } from 'vite';

// Multi-page prototype: index = Panela do Quiabo (prototype 2), game = the stored galera prototype,
// lab = links to the older test pages.
export default defineConfig({
  base: './',
  server: { port: 5173, strictPort: true },
  build: {
    rollupOptions: {
      input: { index: 'index.html', game: 'game.html', lab: 'lab.html', anim: 'anim.html', frames: 'frames.html', panela: 'panela.html' },
    },
  },
});
