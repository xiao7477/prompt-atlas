import { fileURLToPath } from 'node:url';
import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';
import { atlasLibrary } from './atlas-library.mjs';

const local = (name) => fileURLToPath(new URL(name, import.meta.url));

export default defineConfig({
  base: './',
  plugins: [react(), atlasLibrary()],
  build: {
    rollupOptions: {
      input: { styles: local('./index.html'), cinelex: local('./cinelex.html') },
    },
  },
});
