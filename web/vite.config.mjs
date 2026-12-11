import { fileURLToPath } from 'node:url';
import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';
import { atlasLibrary } from './atlas-library.mjs';

const local = (name) => fileURLToPath(new URL(name, import.meta.url));
const styleSnapshot = process.env.ATLAS_PAGES === '1' ? local('./pages-assets/') : undefined;

export default defineConfig({
  base: './',
  publicDir: styleSnapshot,
  plugins: [react(), atlasLibrary({ styleSnapshot })],
  build: {
    rollupOptions: {
      input: { styles: local('./index.html'), cinelex: local('./cinelex.html') },
    },
  },
});
