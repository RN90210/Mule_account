import { useState, useMemo } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import CytoscapeComponent from 'react-cytoscapejs';

/* ─── Mock graph data generator ─────────────────────────────────── */
const RISK_COLOR = { high: '#ef4444', medium: '#f59e0b', low: '#22c55e' };

const ACCOUNT_META = {
  'ACC-0042': { name: 'Priya Sharma', risk: 'high', score: 0.94, txCount: 847, flagged: 312, network: 'Cluster A' },
  'ACC-0091': { name: 'Rahul Verma', risk: 'high', score: 0.88, txCount: 1203, flagged: 891, network: 'Cluster A' },
  'ACC-0218': { name: 'Devika Nair', risk: 'high', score: 0.83, txCount: 562, flagged: 241, network: 'Cluster C' },
  'ACC-0157': { name: 'Ankit Patel', risk: 'medium', score: 0.61, txCount: 423, flagged: 89, network: 'Cluster B' },
  'ACC-0330': { name: 'Meena Joshi', risk: 'medium', score: 0.57, txCount: 289, flagged: 54, network: 'Cluster B' },
  'ACC-0401': { name: 'Kiran Reddy', risk: 'medium', score: 0.52, txCount: 374, flagged: 62, network: 'Cluster D' },
  'ACC-0499': { name: 'Sanjay Kumar', risk: 'medium', score: 0.49, txCount: 191, flagged: 28, network: 'Cluster A' },
  'ACC-0544': { name: 'Lakshmi Iyer', risk: 'low', score: 0.22, txCount: 103, flagged: 4, network: 'Cluster E' },
  'ACC-0612': { name: 'Arun Pillai', risk: 'low', score: 0.17, txCount: 78, flagged: 2, network: 'Cluster D' },
  'ACC-0789': { name: 'Sunita Desai', risk: 'low', score: 0.11, txCount: 55, flagged: 1, network: 'Cluster F' },
  'ACC-0831': { name: 'Vijay Menon', risk: 'low', score: 0.09, txCount: 42, flagged: 0, network: 'Cluster E' },
  'ACC-0944': { name: 'Pooja Singh', risk: 'low', score: 0.06, txCount: 29, flagged: 0, network: 'Cluster F' },
};

function buildGraph(focusId) {
  const meta = ACCOUNT_META[focusId];
  if (!meta) return { nodes: [], edges: [] };

  // Pick some neighbors based on same network cluster
  const allIds = Object.keys(ACCOUNT_META);
  const peers = allIds
    .filter(id => id !== focusId)
    .sort(() => Math.random() - 0.5)
    .slice(0, 6);

  const amounts = ['₹12,400', '₹67,000', '₹8,900', '₹145,000', '₹33,200', '₹5,600'];

  const nodes = [
    {
      data: {
        id: focusId, label: focusId,
        name: meta.name, risk: meta.risk, score: meta.score,
        isFocus: true,
      },
    },
    ...peers.map(id => ({
      data: {
        id, label: id,
        name: ACCOUNT_META[id]?.name ?? id,
        risk: ACCOUNT_META[id]?.risk ?? 'low',
        score: ACCOUNT_META[id]?.score ?? 0.1,
        isFocus: false,
      },
    })),
  ];

  const edges = peers.map((id, i) => ({
    data: {
      id: `e-${i}`,
      source: focusId,
      target: id,
      label: amounts[i % amounts.length],
      weight: Math.floor(Math.random() * 5) + 1,
    },
  }));

  return { nodes, edges };
}

/* ─── Component ──────────────────────────────────────────────────── */
export default function SubgraphPage() {
  const { accountId } = useParams();
  const navigate = useNavigate();
  const [selected, setSelected] = useState(null);

  const meta = ACCOUNT_META[accountId];

  const { nodes, edges } = useMemo(() => buildGraph(accountId), [accountId]);
  const elements = [...nodes, ...edges];

  const cyStylesheet = [
    {
      selector: 'node',
      style: {
        'background-color': 'data(risk)',
        'label': 'data(label)',
        'color': '#f1f5f9',
        'font-size': '9px',
        'font-family': 'monospace',
        'text-valign': 'bottom',
        'text-margin-y': 6,
        'text-outline-width': 0,
        'width': 32,
        'height': 32,
        'border-width': 2,
        'border-color': 'rgba(255,255,255,0.15)',
      },
    },
    {
      selector: 'node[risk = "high"]',
      style: { 'background-color': '#ef4444', 'border-color': 'rgba(239,68,68,0.6)' },
    },
    {
      selector: 'node[risk = "medium"]',
      style: { 'background-color': '#f59e0b', 'border-color': 'rgba(245,158,11,0.6)' },
    },
    {
      selector: 'node[risk = "low"]',
      style: { 'background-color': '#22c55e', 'border-color': 'rgba(34,197,94,0.6)' },
    },
    {
      selector: 'node[?isFocus]',
      style: {
        'width': 48, 'height': 48,
        'border-width': 3,
        'border-color': '#06b6d4',
        'box-shadow': '0 0 16px rgba(6,182,212,0.6)',
      },
    },
    {
      selector: 'node:selected',
      style: {
        'border-width': 3,
        'border-color': '#f1f5f9',
        'overlay-color': '#ffffff',
        'overlay-opacity': 0.05,
      },
    },
    {
      selector: 'edge',
      style: {
        'width': 1.5,
        'line-color': 'rgba(255,255,255,0.12)',
        'target-arrow-color': 'rgba(255,255,255,0.25)',
        'target-arrow-shape': 'triangle',
        'curve-style': 'bezier',
        'label': 'data(label)',
        'font-size': '8px',
        'color': '#64748b',
        'font-family': 'monospace',
        'text-rotation': 'autorotate',
        'text-margin-y': -8,
      },
    },
    {
      selector: 'edge:selected',
      style: {
        'line-color': 'rgba(6,182,212,0.5)',
        'target-arrow-color': '#06b6d4',
      },
    },
  ];

  const layout = {
    name: 'cose',
    animate: true,
    animationDuration: 600,
    nodeRepulsion: 6000,
    idealEdgeLength: 100,
    padding: 40,
  };

  const onCyReady = (cy) => {
    cy.on('tap', 'node', (e) => {
      const node = e.target;
      const id = node.id();
      const d = node.data();
      setSelected({ id, ...d, ...(ACCOUNT_META[id] ?? {}) });
    });
    cy.on('tap', (e) => {
      if (e.target === cy) setSelected(null);
    });
  };

  if (!meta) {
    return (
      <div style={{ ...S.page, display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
        <p style={{ color: '#64748b', fontFamily: 'monospace' }}>Account not found.</p>
      </div>
    );
  }

  const riskColor = RISK_COLOR[meta.risk] ?? '#94a3b8';

  return (
    <div style={S.page}>
      <nav style={S.nav}>
        <div style={S.navInner}>
          <div style={S.navLeft}>
            <button style={S.backBtn} onClick={() => navigate('/dashboard')}>
              <svg width="16" height="16" viewBox="0 0 16 16" fill="none">
                <path d="M10 3L5 8l5 5" stroke="currentColor" strokeWidth="1.5"
                  strokeLinecap="round" strokeLinejoin="round" />
              </svg>
              Dashboard
            </button>
            <div style={S.divider} />
            <div style={S.logo}>
              <span style={S.logoDot} />
              MULE·DETECT
            </div>
          </div>
          <span style={S.navChip}>Subgraph View</span>
        </div>
      </nav>

      <main style={S.main}>
        {/* Page header */}
        <div style={S.pageHead}>
          <div>
            <p style={S.eyebrow}>— ACCOUNT SUBGRAPH ANALYSIS</p>
            <div style={S.titleRow}>
              <h1 style={S.pageTitle}>{accountId}</h1>
              <span style={{
                display: 'inline-flex', alignItems: 'center', gap: 5,
                padding: '4px 12px', borderRadius: 999,
                fontSize: 12, fontWeight: 700,
                letterSpacing: '0.07em', textTransform: 'uppercase',
                background: `${riskColor}18`,
                color: riskColor,
                border: `1px solid ${riskColor}44`,
              }}>
                <span style={{ width: 6, height: 6, borderRadius: '50%', background: riskColor }} />
                {meta.risk} risk
              </span>
            </div>
            <p style={S.pageSub}>{meta.name} · {meta.network}</p>
          </div>
          <div style={S.scoreBlock}>
            <span style={S.scoreLabel}>GNN Risk Score</span>
            <span style={{ ...S.scoreValue, color: riskColor }}>
              {(meta.score * 100).toFixed(0)}
            </span>
            <span style={S.scoreMax}>/100</span>
          </div>
        </div>

        <div style={S.body}>
          {/* Left panel */}
          <div style={S.panel}>
            <div style={S.panelSection}>
              <p style={S.panelTitle}>Account Details</p>
              <div style={S.detailList}>
                {[
                  { label: 'Account ID', value: accountId },
                  { label: 'Holder', value: meta.name },
                  { label: 'Network', value: meta.network },
                  { label: 'Transactions', value: meta.txCount.toLocaleString() },
                  { label: 'Flagged Tx', value: meta.flagged.toLocaleString(), highlight: meta.flagged > 50 },
                  { label: 'Risk Score', value: `${(meta.score * 100).toFixed(1)}`, highlight: meta.score > 0.6 },
                ].map(({ label, value, highlight }) => (
                  <div key={label} style={S.detailRow}>
                    <span style={S.detailKey}>{label}</span>
                    <span style={{
                      ...S.detailVal,
                      color: highlight ? riskColor : '#f1f5f9',
                    }}>{value}</span>
                  </div>
                ))}
              </div>
            </div>

            {/* Selected node */}
            {selected && selected.id !== accountId && (
              <div style={{ ...S.panelSection, borderTop: '1px solid rgba(255,255,255,0.06)' }}>
                <p style={S.panelTitle}>Selected Node</p>
                <div style={S.detailList}>
                  {[
                    { label: 'Account ID', value: selected.id },
                    { label: 'Holder', value: selected.name ?? '—' },
                    { label: 'Risk', value: selected.risk ?? '—' },
                    { label: 'Score', value: selected.score != null ? `${(selected.score * 100).toFixed(1)}` : '—' },
                  ].map(({ label, value }) => (
                    <div key={label} style={S.detailRow}>
                      <span style={S.detailKey}>{label}</span>
                      <span style={S.detailVal}>{value}</span>
                    </div>
                  ))}
                </div>
                <button
                  style={S.viewAccBtn}
                  onClick={() => navigate(`/subgraph/${selected.id}`)}
                >
                  Inspect Account →
                </button>
              </div>
            )}

            {/* Graph legend */}
            <div style={{ ...S.panelSection, borderTop: '1px solid rgba(255,255,255,0.06)' }}>
              <p style={S.panelTitle}>Legend</p>
              <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
                {[
                  { color: '#ef4444', label: 'High risk node' },
                  { color: '#f59e0b', label: 'Medium risk node' },
                  { color: '#22c55e', label: 'Low risk node' },
                  { color: '#06b6d4', label: 'Focus account' },
                ].map(({ color, label }) => (
                  <div key={label} style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
                    <span style={{
                      width: 12, height: 12, borderRadius: '50%',
                      background: color, flexShrink: 0,
                      boxShadow: `0 0 6px ${color}66`,
                    }} />
                    <span style={{ fontSize: 12, color: '#94a3b8' }}>{label}</span>
                  </div>
                ))}
              </div>
            </div>
          </div>

          {/* Graph */}
          <div style={S.graphCard}>
            <div style={S.graphHeader}>
              <p style={S.graphTitle}>Transaction Network</p>
              <span style={S.graphMeta}>
                {nodes.length} nodes · {edges.length} edges · Click a node to inspect
              </span>
            </div>
            <div style={S.cyWrap}>
              <CytoscapeComponent
                elements={elements}
                style={{ width: '100%', height: '100%' }}
                stylesheet={cyStylesheet}
                layout={layout}
                cy={onCyReady}
              />
            </div>
          </div>
        </div>
      </main>
    </div>
  );
}

const S = {
  page: {
    minHeight: '100vh', background: '#0a0e1a', color: '#f1f5f9',
    fontFamily: "'DM Sans', 'Inter', system-ui, sans-serif",
  },
  nav: {
    borderBottom: '1px solid rgba(255,255,255,0.05)',
    padding: '0 32px', height: 60,
    display: 'flex', alignItems: 'center',
    background: 'rgba(10,14,26,0.9)',
    backdropFilter: 'blur(16px)',
    position: 'sticky', top: 0, zIndex: 100,
  },
  navInner: {
    maxWidth: 1280, width: '100%', margin: '0 auto',
    display: 'flex', alignItems: 'center', justifyContent: 'space-between',
  },
  navLeft: { display: 'flex', alignItems: 'center', gap: 16 },
  backBtn: {
    display: 'flex', alignItems: 'center', gap: 6,
    background: 'none', border: '1px solid rgba(255,255,255,0.1)',
    color: '#94a3b8', fontSize: 13, padding: '5px 12px',
    borderRadius: 8, cursor: 'pointer', fontFamily: 'inherit',
  },
  divider: { width: 1, height: 20, background: 'rgba(255,255,255,0.1)' },
  logo: {
    display: 'flex', alignItems: 'center', gap: 8,
    fontFamily: 'monospace', fontWeight: 700,
    fontSize: 13, letterSpacing: '0.12em', color: '#f1f5f9',
  },
  logoDot: {
    display: 'block', width: 7, height: 7, borderRadius: '50%',
    background: '#06b6d4', boxShadow: '0 0 8px #06b6d4',
  },
  navChip: {
    fontSize: 11, color: '#64748b', letterSpacing: '0.06em',
    fontFamily: 'monospace', padding: '3px 10px',
    border: '1px solid rgba(255,255,255,0.07)', borderRadius: 999,
  },
  main: {
    maxWidth: 1280, margin: '0 auto',
    padding: '36px 32px 64px',
    display: 'flex', flexDirection: 'column', gap: 28,
  },
  pageHead: {
    display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start',
  },
  eyebrow: {
    margin: '0 0 8px', fontSize: 11, fontFamily: 'monospace',
    letterSpacing: '0.14em', color: '#06b6d4', fontWeight: 600,
  },
  titleRow: {
    display: 'flex', alignItems: 'center', gap: 14, flexWrap: 'wrap',
    marginBottom: 6,
  },
  pageTitle: {
    margin: 0, fontSize: 30, fontWeight: 800,
    letterSpacing: '-0.02em', fontFamily: 'monospace',
    color: '#f1f5f9',
  },
  pageSub: { margin: 0, fontSize: 14, color: '#64748b' },
  scoreBlock: {
    display: 'flex', flexDirection: 'column', alignItems: 'flex-end',
    gap: 2,
  },
  scoreLabel: { fontSize: 11, color: '#475569', fontFamily: 'monospace', letterSpacing: '0.06em' },
  scoreValue: { fontSize: 56, fontWeight: 900, lineHeight: 1, letterSpacing: '-0.04em' },
  scoreMax: { fontSize: 16, color: '#475569', fontWeight: 500 },
  body: {
    display: 'grid', gridTemplateColumns: '280px 1fr', gap: 20,
    alignItems: 'start',
  },
  panel: {
    background: 'rgba(255,255,255,0.03)',
    border: '1px solid rgba(255,255,255,0.07)',
    borderRadius: 14, overflow: 'hidden',
    display: 'flex', flexDirection: 'column',
  },
  panelSection: { padding: '20px' },
  panelTitle: {
    margin: '0 0 14px', fontSize: 11, fontWeight: 600,
    color: '#475569', letterSpacing: '0.1em',
    textTransform: 'uppercase', fontFamily: 'monospace',
  },
  detailList: { display: 'flex', flexDirection: 'column', gap: 10 },
  detailRow: { display: 'flex', justifyContent: 'space-between', alignItems: 'center' },
  detailKey: { fontSize: 12, color: '#64748b' },
  detailVal: { fontSize: 13, fontFamily: 'monospace', fontWeight: 500 },
  viewAccBtn: {
    marginTop: 14, width: '100%',
    padding: '9px 16px', borderRadius: 8,
    background: 'rgba(6,182,212,0.1)',
    border: '1px solid rgba(6,182,212,0.3)',
    color: '#06b6d4', fontSize: 13, cursor: 'pointer',
    fontFamily: 'inherit', fontWeight: 500,
    transition: 'all 0.2s',
  },
  graphCard: {
    background: 'rgba(255,255,255,0.02)',
    border: '1px solid rgba(255,255,255,0.07)',
    borderRadius: 14, overflow: 'hidden',
    display: 'flex', flexDirection: 'column',
  },
  graphHeader: {
    padding: '16px 20px',
    borderBottom: '1px solid rgba(255,255,255,0.06)',
    display: 'flex', justifyContent: 'space-between', alignItems: 'center',
  },
  graphTitle: {
    margin: 0, fontSize: 13, fontWeight: 600, color: '#94a3b8',
  },
  graphMeta: { fontSize: 11, color: '#475569', fontFamily: 'monospace' },
  cyWrap: {
    width: '100%', height: 520,
    background: 'rgba(0,0,0,0.25)',
  },
};