import { defineConfig, loadEnv } from 'vite';
import react from '@vitejs/plugin-react';
import { VitePWA } from 'vite-plugin-pwa';

// Nota: este manifest de PWA es para la app "de creación" en sí (la que usa
// el novio para armar el regalo). Cada regalo individual (/p/:slug) tiene su
// PROPIO manifest dinámico servido por el backend, con el ícono y nombre de
// esa mascota -- ver src/pages/GiftPage.jsx para eso.
export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, process.cwd(), '');
  // Fotos, dibujos y audios: el backend los guarda como archivos y el
  // juego los pide a /media/… de SU PROPIO dominio (así se pueden dibujar
  // en un canvas sin "ensuciarlo"). En desarrollo Vite los reenvía al
  // backend; en producción lo hace Netlify (netlify.toml).
  const media = { '/media': { target: env.VITE_API_BASE || 'http://localhost:8000', changeOrigin: true } };
  return {
  server: { proxy: media },
  preview: { proxy: media },
  plugins: [
    react(),
    VitePWA({
      registerType: 'autoUpdate',
      includeAssets: ['icons/icon-192.png', 'icons/icon-512.png'],
      manifest: {
        name: 'Tamamochi — Crea el regalo',
        short_name: 'Tamamochi',
        description: 'Crea una mascota virtual personalizada como regalo para tu pareja',
        theme_color: '#D8697F',
        background_color: '#FBF1EC',
        display: 'standalone',
        start_url: '/',
        icons: [
          { src: '/icons/icon-192.png', sizes: '192x192', type: 'image/png' },
          { src: '/icons/icon-512.png', sizes: '512x512', type: 'image/png' },
        ],
      },
      // Que el service worker nunca responda /media/… con la página.
      workbox: { navigateFallbackDenylist: [/^\/media\//, /^\/api\//] },
    }),
  ],
  };
});
