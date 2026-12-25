# OmniResearch Web M4

## Bahasa Indonesia

Prototype antarmuka M4 menggunakan Preact, Vite, dan TypeScript. Sidebar tetap di tempat saat konten utama di-scroll. Tombol panel dapat menutup dan mengembalikan sidebar, dengan dukungan keyboard, Escape, backdrop pada mobile, dan reduced motion.

```bash
npm ci
npm run dev
```

Buka `http://127.0.0.1:5173/`. Build produksi dengan `npm run build`, lalu pratinjau dengan `npm run preview`.

Prototype ini belum terhubung ke LLM atau run live. Chat terhubung ke backend F4a: jalankan `omni-web` (default `http://127.0.0.1:8765`), dan Vite mem-proxy `/api` ke sana. Tanpa backend, chat menampilkan pesan fallback. Balasan backend deterministik (offline), tanpa panggilan LLM. JSX meng-escape konten secara default, tanpa `eval` atau injeksi HTML mentah. Server development diikat ke `127.0.0.1`.

## English

The M4 interface prototype uses Preact, Vite, and TypeScript. The sidebar stays fixed while the main content scrolls. The panel button closes and restores it, with keyboard, Escape, mobile backdrop, and reduced-motion support.

```bash
npm ci
npm run dev
```

Open `http://127.0.0.1:5173/`. Run `npm run build` for production and `npm run preview` to preview it.

This prototype is not connected to an LLM or a live run. Chat is connected to the F4a backend: run `omni-web` (default `http://127.0.0.1:8765`) and Vite proxies `/api` to it. Without a backend, chat shows a fallback message. Backend replies are deterministic (offline) with no LLM calls. JSX escapes content by default, with no `eval` or raw HTML injection. The development server binds to `127.0.0.1`.
