# M4 dashboard override

Use the master app-shell pattern with a dense research workspace. The interactive prototype is `web/`, built with Preact, Vite, and TypeScript.

## Sidebar

- The sidebar contains Chat, Runs, Figure Studio, and Graph editor with visible text labels and consistent SVG icons.
- An icon-only panel toggle closes the sidebar and reappears in the top bar to restore it. The button exposes `aria-expanded`, `aria-controls`, `aria-label`, and a matching tooltip.
- On desktop, collapsing the sidebar expands the main workspace without hiding primary content.
- On mobile, the sidebar becomes a drawer with a backdrop. Escape and the backdrop close it, and focus returns to the toggle.
- Do not make dragging the only way to open, close, or move interface elements.

## Workspace

- Keep the KPI strip, filters, run table, chat, and detail panel from the master pattern.
- Use one primary action per view and keep secondary actions subordinate.
- Provide a text alternative for charts and do not rely on color alone for status.
- Preserve visible labels, keyboard focus, reduced-motion support, and responsive layouts at 375, 768, 1024, and 1440 pixels.

This is a static design prototype. It does not implement the F4 backend, LLM provider, or live run connection.
