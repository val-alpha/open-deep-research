import { useEffect, useRef, useState } from 'preact/hooks';

type IconName = 'logo' | 'chat' | 'runs' | 'figure' | 'graph' | 'sidebar' | 'file' | 'send';
type TabName = 'summary' | 'figure' | 'graph';
type RunStatus = 'done' | 'running' | 'failed';
type Run = { id: string; title: string; mode: string; status: RunStatus; quality: string };
type Message = { id: number; author: 'user' | 'agent'; text: string };
type AnchorRef = { current: HTMLAnchorElement | null };
type ButtonRef = { current: HTMLButtonElement | null };

const runs: Run[] = [
  { id: 'bert-journal', title: 'BERT systematic review', mode: 'Journal', status: 'done', quality: '0.93' },
  { id: 'agents-report', title: 'AI agents report', mode: 'Report', status: 'running', quality: '-' },
  { id: 'bert-paper', title: 'BERT paper', mode: 'Paper', status: 'failed', quality: '-' },
];
const statusLabels: Record<RunStatus, string> = { done: 'Selesai', running: 'Berjalan', failed: 'Gagal' };
const tabs: { id: TabName; label: string }[] = [
  { id: 'summary', label: 'Ringkasan' },
  { id: 'figure', label: 'Figure' },
  { id: 'graph', label: 'Graph' },
];

function Icon({ name, className = '' }: { name: IconName; className?: string }) {
  return <svg className={`icon ${className}`.trim()} viewBox="0 0 24 24" aria-hidden="true"><use href={`#icon-${name}`} /></svg>;
}

function IconDefs() {
  return (
    <svg width="0" height="0" style={{ position: 'absolute' }} aria-hidden="true">
      <symbol id="icon-logo" viewBox="0 0 24 24"><g fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round"><path d="m5 17 4-6 4 3 6-9" /><circle cx="5" cy="17" r="1.5" /><circle cx="19" cy="5" r="1.5" /></g></symbol>
      <symbol id="icon-chat" viewBox="0 0 24 24"><g fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round"><path d="M4 5h16v11H9l-5 4v-4H4V5Z" /><path d="M8 9h8M8 12h5" /><circle cx="18" cy="4" r="1.5" fill="currentColor" stroke="none" /></g></symbol>
      <symbol id="icon-runs" viewBox="0 0 24 24"><g fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round"><rect x="4" y="4" width="6" height="6" rx="1.5" /><rect x="14" y="4" width="6" height="6" rx="1.5" /><rect x="4" y="14" width="6" height="6" rx="1.5" /><rect x="14" y="14" width="6" height="6" rx="1.5" /></g></symbol>
      <symbol id="icon-figure" viewBox="0 0 24 24"><g fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round"><path d="M4 20V4m0 16h16" /><path d="m7 16 4-5 4 3 5-8" /><circle cx="7" cy="16" r="1.5" fill="currentColor" stroke="none" /><circle cx="20" cy="6" r="1.5" fill="currentColor" stroke="none" /></g></symbol>
      <symbol id="icon-graph" viewBox="0 0 24 24"><g fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round"><circle cx="6" cy="6" r="2.5" /><circle cx="18" cy="6" r="2.5" /><circle cx="12" cy="18" r="2.5" /><path d="m8 7 2 8m6-8-2 8M8.5 6h7" /></g></symbol>
      <symbol id="icon-sidebar" viewBox="0 0 24 24"><rect x="3" y="3" width="18" height="18" rx="4" fill="currentColor" /><path d="M9 4v16" stroke="var(--icon-cutout, #FFFFFF)" strokeWidth="2" /><rect x="10" y="5" width="10" height="14" rx="2" fill="var(--icon-cutout, #FFFFFF)" /><rect x="4.5" y="5" width="3" height="14" rx="1" fill="var(--icon-cutout, #FFFFFF)" /></symbol>
      <symbol id="icon-file" viewBox="0 0 24 24"><g fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round"><path d="M6 3h8l4 4v14H6V3Z" /><path d="M14 3v5h4M9 13h6M9 17h4" /></g></symbol>
      <symbol id="icon-send" viewBox="0 0 24 24"><g fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round"><path d="m4 4 17 8-17 8 3-8-3-8Z" /><path d="M7 12h14" /></g></symbol>
    </svg>
  );
}

function Sidebar({ open, firstLinkRef, onNavigate, onToggle, toggleRef }: { open: boolean; firstLinkRef: AnchorRef; onNavigate: () => void; onToggle: () => void; toggleRef: ButtonRef }) {
  const links: { href: string; label: string; icon: IconName; current?: boolean }[] = [
    { href: '#chat', label: 'Chat agent', icon: 'chat', current: true },
    { href: '#runs', label: 'Runs', icon: 'runs' },
    { href: '#figure', label: 'Figure Studio', icon: 'figure' },
    { href: '#graph', label: 'Graph editor', icon: 'graph' },
  ];
  return (
    <aside className="sidebar" id="app-sidebar" aria-label="Navigasi utama" aria-hidden={!open} hidden={!open}>
      <div className="brand">
        <span className="brand-mark" aria-hidden="true"><Icon name="logo" /></span>
        <span>OmniResearch</span>
      </div>
      <button ref={toggleRef} className="icon-button sidebar-toggle" type="button" aria-expanded={open} aria-controls="app-sidebar" aria-label="Tutup sidebar" title="Tutup sidebar" onClick={onToggle}>
        <Icon name="sidebar" /><span>Tutup sidebar</span>
      </button>
      <nav className="nav" aria-label="Area kerja">
        {links.map((link, index) => (
          <a key={link.href} href={link.href} ref={index === 0 ? firstLinkRef : undefined} aria-current={link.current ? 'page' : undefined} onClick={onNavigate}>
            <Icon name={link.icon} />
            {link.label}
          </a>
        ))}
      </nav>
      <p className="sidebar-note">Preact M4 dengan backend F4a. Balasan chat deterministik, tanpa LLM live.</p>
    </aside>
  );
}

function Tabs({ active, onChange }: { active: TabName; onChange: (tab: TabName) => void }) {
  const refs = useRef<(HTMLButtonElement | null)[]>([]);
  const onKeyDown = (event: KeyboardEvent, index: number) => {
    if (event.key !== 'ArrowRight' && event.key !== 'ArrowLeft') return;
    event.preventDefault();
    const next = event.key === 'ArrowRight' ? (index + 1) % tabs.length : (index - 1 + tabs.length) % tabs.length;
    onChange(tabs[next].id);
    refs.current[next]?.focus();
  };
  return (
    <div className="tabs" role="tablist" aria-label="Detail run">
      {tabs.map((tab, index) => (
        <button
          key={tab.id}
          ref={(node) => { refs.current[index] = node; }}
          className="tab"
          id={`tab-${tab.id}`}
          role="tab"
          type="button"
          aria-selected={active === tab.id}
          aria-controls={`panel-${tab.id}`}
          tabIndex={active === tab.id ? 0 : -1}
          onClick={() => onChange(tab.id)}
          onKeyDown={(event) => onKeyDown(event, index)}
        >{tab.label}</button>
      ))}
    </div>
  );
}

function RunTable({ items }: { items: Run[] }) {
  if (items.length === 0) return <p className="muted">Belum ada run yang cocok dengan filter.</p>;
  return (
    <div className="table-wrap">
      <table className="data-table">
        <thead><tr><th>Run</th><th>Mode</th><th>Status</th><th>Quality</th></tr></thead>
        <tbody>
          {items.map((run) => (
            <tr key={run.id}>
              <td data-label="Run">{run.title}</td>
              <td data-label="Mode">{run.mode}</td>
              <td data-label="Status"><span className={`status ${run.status === 'done' ? 'success' : run.status === 'failed' ? 'failed' : ''}`}>{statusLabels[run.status]}</span></td>
              <td data-label="Quality">{run.quality}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function ChatPanel() {
  const [messages, setMessages] = useState<Message[]>([
    { id: 1, author: 'user', text: 'Buat systematic review BERT.' },
    { id: 2, author: 'agent', text: 'Retrieval dan verifikasi selesai. Satu sumber memenuhi gate quality.' },
  ]);
  const [draft, setDraft] = useState('');
  const [busy, setBusy] = useState(false);
  const formRef = useRef<HTMLFormElement>(null);
  const listRef = useRef<HTMLDivElement>(null);
  const nextId = useRef(3);

  useEffect(() => {
    const list = listRef.current;
    if (!list) return;
    const reduced = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    list.scrollTo({ top: list.scrollHeight, behavior: reduced ? 'auto' : 'smooth' });
  }, [messages]);

  const submitMessage = async (event: Event) => {
    event.preventDefault();
    const text = draft.trim();
    if (!text || busy) return;
    const userMessage: Message = { id: nextId.current++, author: 'user', text };
    setMessages((current) => [...current, userMessage]);
    setDraft('');
    setBusy(true);
    try {
      const response = await fetch('/api/chat', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ message: text }),
      });
      if (!response.ok) throw new Error(`backend status ${response.status}`);
      const data = (await response.json()) as { reply?: string };
      const reply = typeof data.reply === 'string' && data.reply ? data.reply : 'Backend membalas dengan jawaban kosong.';
      setMessages((current) => [...current, { id: nextId.current++, author: 'agent', text: reply }]);
    } catch {
      setMessages((current) => [...current, {
        id: nextId.current++,
        author: 'agent',
        text: 'Prototype: backend F4a tidak terjangkau. Jalankan omni-web untuk menghubungkan chat.',
      }]);
    } finally {
      setBusy(false);
    }
  };

  const onKeyDown = (event: KeyboardEvent) => {
    if (event.key !== 'Enter' || event.shiftKey || event.ctrlKey || event.metaKey || event.altKey) return;
    event.preventDefault();
    if (event.isComposing || event.keyCode === 229 || event.repeat) return;
    formRef.current?.requestSubmit();
  };

  return (
    <>
      <div className="message-list" id="message-list" ref={listRef} aria-live="polite" aria-relevant="additions">
        {messages.map((message) => (
          <div className={`message ${message.author === 'user' ? 'user' : ''}`} key={message.id}>
            <strong>{message.author === 'user' ? 'Anda' : 'Agent'}:</strong> {message.text}
          </div>
        ))}
      </div>
      <div className="artifacts" aria-label="Artefak run">
        <a className="artifact" href="#pdf"><Icon name="file" />PDF</a>
        <a className="artifact" href="#docx"><Icon name="file" />DOCX</a>
        <a className="artifact" href="#pptx"><Icon name="file" />PPTX</a>
      </div>
      <form className="composer" ref={formRef} onSubmit={submitMessage}>
        <label for="chat-input">Pesan untuk agent</label>
        <textarea id="chat-input" rows={2} value={draft} placeholder="Tulis permintaan riset Anda" onInput={(event) => setDraft(event.currentTarget.value)} onKeyDown={onKeyDown} />
        <div className="composer-footer">
          <p className="form-hint">Enter untuk kirim, Shift+Enter untuk baris baru.</p>
          <button className="primary-action" type="submit" disabled={busy}>{busy ? 'Mengirim...' : 'Kirim'} <Icon name="send" /></button>
        </div>
      </form>
    </>
  );
}

function FigurePanel({ runs }: { runs: Run[] }) {
  const [svg, setSvg] = useState<string | null>(null);
  const [meta, setMeta] = useState<string | null>(null);
  const [table, setTable] = useState<{ headers: string[]; rows: string[][] } | null>(null);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const doneRuns = runs.filter((run) => run.status === 'done');
  const figureRun = runs.find((run) => run.id === selectedId) ?? doneRuns[0] ?? runs[0];

  useEffect(() => {
    if (!figureRun) return;
    let cancelled = false;
    fetch(`/api/runs/${figureRun.id}/figure/json`)
      .then((response) => (response.ok ? response.json() : null))
      .then((data: { caption?: string } | null) => {
        if (!cancelled && data && typeof data.caption === 'string') setMeta(data.caption);
      })
      .catch(() => undefined);
    fetch(`/api/runs/${figureRun.id}/figure/svg`)
      .then((response) => (response.ok ? response.text() : null))
      .then((text: string | null) => {
        if (!cancelled && text && text.includes('<svg')) setSvg(text);
      })
      .catch(() => undefined);
    fetch(`/api/runs/${figureRun.id}/figure/table-csv`)
      .then((response) => (response.ok ? response.text() : null))
      .then((text: string | null) => {
        if (cancelled || !text || !text.trim()) return;
        const lines = text.trim().split(/\r?\n/);
        if (lines.length < 2) return;
        const splitRow = (line: string) => line.split(',').map((cell) => cell.trim());
        setTable({ headers: splitRow(lines[0]), rows: lines.slice(1).map(splitRow) });
      })
      .catch(() => undefined);
    return () => {
      cancelled = true;
    };
  }, [figureRun?.id]);

  if (svg) {
    return (
      <>
        <h3>Figure dari run</h3>
        {doneRuns.length > 1 && (
          <label className="muted">
            Run:{' '}
            <select value={figureRun?.id ?? ''} onChange={(event) => setSelectedId((event.target as HTMLSelectElement).value)}>
              {doneRuns.map((run) => (
                <option key={run.id} value={run.id}>{run.id}</option>
              ))}
            </select>
          </label>
        )}
        <div className="figure-frame" dangerouslySetInnerHTML={{ __html: svg }} />
        {meta && <p className="muted">{meta}</p>}
        {table && (
          <table className="data-table">
            <thead><tr>{table.headers.map((header) => <th key={header}>{header}</th>)}</tr></thead>
            <tbody>
              {table.rows.map((row, index) => (
                <tr key={index}>{row.map((cell, cellIndex) => <td key={cellIndex} data-label={table.headers[cellIndex]}>{cell}</td>)}</tr>
              ))}
            </tbody>
          </table>
        )}
        <p className="muted">SVG dan tabel dari artefak run {figureRun?.id}. Ukuran asli dipertahankan.</p>
      </>
    );
  }
  return (
    <>
      <h3>Figure dari data run</h3>
      <svg className="chart" viewBox="0 0 480 220" role="img" aria-labelledby="figure-title figure-desc">
        <title id="figure-title">Contoh tren quality run</title>
        <desc id="figure-desc">Garis naik dari 0.70 ke 0.93 sepanjang empat tahap.</desc>
        <path d="M40 20V180H450" fill="none" stroke="#475569" strokeWidth="2" />
        <path d="m60 150 100-45 100-25 110-35" fill="none" stroke="#1E40AF" strokeWidth="4" strokeLinecap="round" strokeLinejoin="round" />
        <g fill="#D97706"><circle cx="60" cy="150" r="6" /><circle cx="160" cy="105" r="6" /><circle cx="260" cy="80" r="6" /><circle cx="370" cy="45" r="6" /></g>
      </svg>
      <table className="data-table"><thead><tr><th>Tahap</th><th>Quality</th></tr></thead><tbody><tr><td data-label="Tahap">S3</td><td data-label="Quality">0.70</td></tr><tr><td data-label="Tahap">S7</td><td data-label="Quality">0.80</td></tr><tr><td data-label="Tahap">S11</td><td data-label="Quality">0.88</td></tr><tr><td data-label="Tahap">S15</td><td data-label="Quality">0.93</td></tr></tbody></table>
      <p className="muted">Demo: jalankan omni-web --runs-dir untuk menampilkan figure run selesai terbaru.</p>
    </>
  );
}

function GraphPanel({ runs }: { runs: Run[] }) {
  const doneRuns = runs.filter((run) => run.status === 'done');
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const graphRun = runs.find((run) => run.id === selectedId) ?? doneRuns[0] ?? runs[0];
  type GraphNode = { id: string; label: string; kind: string; passed?: boolean };
  type GraphEdge = { from: string; to: string; kind?: string };
  type GraphData = {
    nodes?: GraphNode[];
    edges?: GraphEdge[];
    counts?: { sections?: number; sources?: number; gates?: number; gates_passed?: number; edges?: number };
  };
  const [graph, setGraph] = useState<GraphData | null>(null);

  useEffect(() => {
    if (!graphRun) return;
    let cancelled = false;
    fetch(`/api/runs/${graphRun.id}/graph`)
      .then((response) => (response.ok ? response.json() : null))
      .then((data: GraphData | null) => {
        if (!cancelled && data && Array.isArray(data.nodes) && data.nodes.length > 0) setGraph(data);
      })
      .catch(() => undefined);
    return () => {
      cancelled = true;
    };
  }, [graphRun?.id]);

  if (graph) {
    const nodes = graph.nodes ?? [];
    const edges = graph.edges ?? [];
    const width = 480;
    const height = 220;
    const positions = new Map<string, { x: number; y: number }>();
    nodes.forEach((node, index) => {
      const column = node.kind === 'topic' ? 2 : node.kind === 'section' ? 0 : node.kind === 'gate' ? 3 : 4;
      const row = index % 5;
      positions.set(node.id, { x: 60 + column * 90, y: 30 + row * 40 });
    });
    return (
      <>
        <h3>Graph dari run</h3>
        {doneRuns.length > 1 && (
          <label className="muted">
            Run:{' '}
            <select value={graphRun?.id ?? ''} onChange={(event) => setSelectedId((event.target as HTMLSelectElement).value)}>
              {doneRuns.map((run) => (
                <option key={run.id} value={run.id}>{run.id}</option>
              ))}
            </select>
          </label>
        )}
        <svg className="chart" viewBox={`0 0 ${width} ${height}`} role="img" aria-labelledby="graph-title graph-desc">
          <title id="graph-title">Research graph run {graphRun?.id}</title>
          <desc id="graph-desc">{nodes.length} node dan {edges.length} edge dari artefak run.</desc>
          {edges.map((edge, index) => {
            const from = positions.get(edge.from);
            const to = positions.get(edge.to);
            if (!from || !to) return null;
            return <path key={index} d={`M${from.x} ${from.y}L${to.x} ${to.y}`} fill="none" stroke="#3B82F6" strokeWidth="2" />;
          })}
          {nodes.map((node) => {
            const position = positions.get(node.id);
            if (!position) return null;
            const radius = node.kind === 'topic' ? 24 : 18;
            const stroke = node.kind === 'gate' ? (node.passed ? '#059669' : '#DC2626') : '#1E40AF';
            return (
              <g key={node.id}>
                <circle cx={position.x} cy={position.y} r={radius} fill="#FFFFFF" stroke={stroke} strokeWidth="3" />
                <text x={position.x} y={position.y + 4} fill="#1E3A8A" fontFamily="sans-serif" fontSize="9" textAnchor="middle">
                  {node.label.length > 14 ? `${node.label.slice(0, 13)}…` : node.label}
                </text>
              </g>
            );
          })}
        </svg>
        {graph.counts && (
          <p className="muted">
            {graph.counts.sections ?? 0} section, {graph.counts.sources ?? 0} sumber, {graph.counts.gates_passed ?? 0}/{graph.counts.gates ?? 0} gate lulus, {graph.counts.edges ?? 0} edge dari run {graphRun?.id}.
          </p>
        )}
        <p className="muted">Node dapat diatur dengan kontrol tombol pada implementasi F4. Drag tidak menjadi satu-satunya cara berinteraksi.</p>
      </>
    );
  }
  return (
    <>
      <h3>Graph editor</h3>
      <svg className="chart" viewBox="0 0 480 220" role="img" aria-labelledby="graph-title graph-desc">
        <title id="graph-title">Contoh research graph</title>
        <desc id="graph-desc">Dua node sumber terhubung ke satu node sintesis.</desc>
        <path d="M120 60 240 110 360 60M240 110v70" fill="none" stroke="#3B82F6" strokeWidth="3" />
        <g fill="#FFFFFF" stroke="#1E40AF" strokeWidth="3"><circle cx="120" cy="60" r="28" /><circle cx="360" cy="60" r="28" /><circle cx="240" cy="110" r="32" /><circle cx="240" cy="180" r="24" /></g>
        <g fill="#1E3A8A" fontFamily="sans-serif" fontSize="12" textAnchor="middle"><text x="120" y="64">Sumber A</text><text x="360" y="64">Sumber B</text><text x="240" y="114">Sintesis</text><text x="240" y="184">Audit</text></g>
      </svg>
      <p className="muted">Node dapat diatur dengan kontrol tombol pada implementasi F4. Drag tidak menjadi satu-satunya cara berinteraksi.</p>
      <p className="prototype-note">Jalankan omni-web --runs-dir untuk graph dari run aktual.</p>
    </>
  );
}

function RunDetailPanel({ runs }: { runs: Run[] }) {
  const target = runs.find((run) => run.status === 'done') ?? runs[0];
  type Detail = {
    title?: string; mode?: string; status?: string; quality?: string;
    gates?: Record<string, { passed?: boolean; failures?: string[] }> | null;
    quality_detail?: { aggregate?: number; passed?: boolean; threshold?: number } | null;
  };
  const [detail, setDetail] = useState<Detail | null>(null);

  useEffect(() => {
    if (!target) return;
    let cancelled = false;
    fetch(`/api/runs/${target.id}/detail`)
      .then((response) => (response.ok ? response.json() : null))
      .then((data: Detail | null) => {
        if (!cancelled && data) setDetail(data);
      })
      .catch(() => undefined);
    return () => {
      cancelled = true;
    };
  }, [target?.id]);

  const gateEntries = detail?.gates ? Object.entries(detail.gates) : [];
  const passedCount = gateEntries.filter(([, gate]) => gate.passed).length;
  return (
    <aside className="card" aria-labelledby="detail-title">
      <h2 id="detail-title">Detail run</h2>
      {detail ? (
        <>
          <p><strong>{detail.title ?? target?.title}</strong></p>
          <p className="muted">Mode {detail.mode ?? '-'}<br />Status {detail.status ?? '-'}<br />Quality {detail.quality ?? '-'}</p>
          <h3>Audit</h3>
          {gateEntries.length > 0 ? (
            <ul className="gate-list">
              {gateEntries.map(([name, gate]) => (
                <li key={name}>
                  <span className={`status ${gate.passed ? 'success' : 'failed'}`}>{gate.passed ? 'Lulus' : 'Gagal'}</span> {name}
                  {!gate.passed && Array.isArray(gate.failures) && gate.failures.length > 0 && (
                    <span className="muted"> ({gate.failures.join(', ')})</span>
                  )}
                </li>
              ))}
            </ul>
          ) : (
            <p className="muted">Tidak ada data gate.</p>
          )}
          {passedCount > 0 && <p className="muted">{passedCount} dari {gateEntries.length} gate lulus.</p>}
          {detail.quality_detail && typeof detail.quality_detail.aggregate === 'number' && (
            <p className="muted">Quality {detail.quality_detail.aggregate.toFixed(2)} (threshold {detail.quality_detail.threshold ?? '-'}).</p>
          )}
        </>
      ) : (
        <>
          <p><strong>BERT systematic review</strong></p>
          <p className="muted">Mode journal<br />Status selesai<br />6 gate lulus</p>
          <h3>Audit</h3>
          <p>Citation, numeric, claim evidence, result fitness, PRISMA, dan quality.</p>
          <p className="prototype-note">Jalankan omni-web --runs-dir untuk detail run aktual.</p>
        </>
      )}
    </aside>
  );
}

export default function App() {
  const [open, setOpen] = useState(() => !window.matchMedia('(max-width: 767px)').matches);
  const [isMobile, setIsMobile] = useState(() => window.matchMedia('(max-width: 767px)').matches);
  const [activeTab, setActiveTab] = useState<TabName>('summary');
  const [remoteRuns, setRemoteRuns] = useState<Run[]>([]);
  const [query, setQuery] = useState('');
  const [status, setStatus] = useState<'all' | RunStatus>('all');
  const toggleRef = useRef<HTMLButtonElement>(null);
  const firstLinkRef = useRef<HTMLAnchorElement>(null);
  const previousOpen = useRef(open);

  useEffect(() => {
    const media = window.matchMedia('(max-width: 767px)');
    const update = (event: MediaQueryListEvent) => {
      setIsMobile(event.matches);
      setOpen(!event.matches);
    };
    media.addEventListener('change', update);
    return () => media.removeEventListener('change', update);
  }, []);

  useEffect(() => {
    if (open && !previousOpen.current) {
      if (isMobile) firstLinkRef.current?.focus();
      else toggleRef.current?.focus();
    }
    if (!open && previousOpen.current) toggleRef.current?.focus();
    previousOpen.current = open;
  }, [open, isMobile]);

  useEffect(() => {
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === 'Escape' && open && isMobile) setOpen(false);
    };
    document.addEventListener('keydown', onKeyDown);
    return () => document.removeEventListener('keydown', onKeyDown);
  }, [open, isMobile]);

  useEffect(() => {
    let cancelled = false;
    fetch('/api/runs')
      .then((response) => (response.ok ? response.json() : null))
      .then((data: { runs?: Array<{ id: string; title?: string; mode?: string; status?: string; quality?: string }> } | null) => {
        if (cancelled || !data || !Array.isArray(data.runs)) return;
        const mapped: Run[] = data.runs
          .filter((run) => typeof run?.id === 'string' && run.id && (run.status === 'done' || run.status === 'running' || run.status === 'failed'))
          .map((run) => ({
            id: run.id,
            title: typeof run.title === 'string' && run.title ? run.title : run.id,
            mode: typeof run.mode === 'string' && run.mode ? run.mode : 'report',
            status: run.status as RunStatus,
            quality: typeof run.quality === 'string' ? run.quality : '-',
          }));
        if (mapped.length > 0) setRemoteRuns(mapped);
      })
      .catch(() => undefined);
    return () => {
      cancelled = true;
    };
  }, []);

  const closeSidebar = () => setOpen(false);
  const toggleSidebar = () => {
    if (open) closeSidebar();
    else setOpen(true);
  };
  const filteredRuns = remoteRuns.length > 0 ? remoteRuns.filter((run) => {
    const matchesQuery = run.title.toLowerCase().includes(query.trim().toLowerCase());
    const matchesStatus = status === 'all' || run.status === status;
    return matchesQuery && matchesStatus;
  }) : runs.filter((run) => {
    const matchesQuery = run.title.toLowerCase().includes(query.trim().toLowerCase());
    const matchesStatus = status === 'all' || run.status === status;
    return matchesQuery && matchesStatus;
  });

  return (
    <>
      <IconDefs />
      <a className="skip-link" href="#main-content">Lewati ke konten utama</a>
      <div className={`app ${open ? '' : 'sidebar-collapsed'}`}>
        <Sidebar open={open} firstLinkRef={firstLinkRef} onNavigate={() => { if (isMobile) setOpen(false); }} onToggle={toggleSidebar} toggleRef={toggleRef} />
        {open && isMobile && <button className="backdrop" aria-label="Tutup sidebar" onClick={closeSidebar} />}
        <main className="main" id="main-content">
          <header className="topbar">
            <div>
              <span className="eyebrow">M4 / Research workbench</span>
              <h1>Research workspace</h1>
              <p>Pantau chat, progres run, dan artefak dalam satu tempat.</p>
            </div>
            {!open && (
              <button ref={toggleRef} className="icon-button" type="button" aria-expanded={false} aria-controls="app-sidebar" aria-label="Buka sidebar" title="Buka sidebar" onClick={toggleSidebar}>
                <Icon name="sidebar" />
                <span>Buka sidebar</span>
              </button>
            )}
          </header>

          <section className="kpis" aria-label="Ringkasan run">
            <div className="card"><span className="muted">Run aktif</span><strong className="metric">03</strong><span className="muted">2 berjalan, 1 antre</span></div>
            <div className="card"><span className="muted">Sumber terverifikasi</span><strong className="metric">28</strong><span className="muted">Dari 32 kandidat</span></div>
            <div className="card"><span className="muted">Quality jurnal</span><strong className="metric">0.93</strong><span className="muted">Threshold 0.60</span></div>
          </section>

          <section className="card" id="runs" aria-labelledby="runs-title">
            <h2 id="runs-title">Filter dan run</h2>
            <div className="filters">
              <label>Cari run<input type="search" value={query} placeholder="Nama atau topik" onInput={(event) => setQuery(event.currentTarget.value)} /></label>
              <label>Status
                <select value={status} onChange={(event) => setStatus(event.currentTarget.value as 'all' | RunStatus)}>
                  <option value="all">Semua status</option><option value="running">Berjalan</option><option value="done">Selesai</option><option value="failed">Gagal</option>
                </select>
              </label>
            </div>
            <RunTable items={filteredRuns} />
          </section>

          <div className="detail-grid">
            <section className="card" id="chat" aria-labelledby="chat-title">
              <h2 id="chat-title">Chat agent</h2>
              <Tabs active={activeTab} onChange={setActiveTab} />
              <div id="panel-summary" role="tabpanel" aria-labelledby="tab-summary" hidden={activeTab !== 'summary'}><ChatPanel /></div>
              <div id="panel-figure" role="tabpanel" aria-labelledby="tab-figure" hidden={activeTab !== 'figure'}><FigurePanel runs={remoteRuns} /></div>
              <div id="panel-graph" role="tabpanel" aria-labelledby="tab-graph" hidden={activeTab !== 'graph'}><GraphPanel runs={remoteRuns} /></div>
            </section>
            <RunDetailPanel runs={remoteRuns} />
          </div>
          <p className="prototype-note">Chat, daftar run, detail, dan graph terhubung ke backend F4a/F4b/F4d/F4e (offline, deterministik). Jalankan omni-web --runs-dir untuk run aktual. Belum ada LLM live atau run live.</p>
        </main>
      </div>
    </>
  );
}
