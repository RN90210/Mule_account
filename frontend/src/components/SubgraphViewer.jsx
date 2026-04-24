import CytoscapeComponent from 'react-cytoscapejs';
import { useRef, useCallback } from 'react';

const NODE_STYLES = {
  mule:    { bg: '#06b6d4', border: '#06b6d4', size: 55, shape: 'ellipse' },
  account: { bg: 'transparent', border: '#06b6d4', size: 40, shape: 'ellipse' },
  bank:    { bg: '#8b5cf6', border: '#8b5cf6', size: 45, shape: 'ellipse' },
  entity:  { bg: '#f97316', border: '#f97316', size: 45, shape: 'ellipse' },
};

function buildElements(nodes = [], edges = []) {
  const cyNodes = nodes.map(n => ({
    data: {
      id: n.id,
      label: n.label,
      type: n.type,
      score: n.score,
      bank: n.bank,
    },
  }));

  const cyEdges = edges.map((e, i) => ({
    data: {
      id: `e-${i}`,
      source: e.source,
      target: e.target,
      label: e.label || '',
      amount: e.amount,
    },
  }));

  return [...cyNodes, ...cyEdges];
}

const stylesheet = [
  // — Default node style
  {
    selector: 'node',
    style: {
      label: 'data(label)',
      'text-valign': 'bottom',
      'text-halign': 'center',
      'font-size': '10px',
      'font-family': 'Inter, sans-serif',
      'font-weight': 500,
      color: '#94a3b8',
      'text-margin-y': 8,
      'background-opacity': 0.9,
      'border-width': 2,
      'overlay-padding': '6px',
      'transition-property': 'border-color, background-color, width, height',
      'transition-duration': '0.2s',
    },
  },
  // — Mule nodes
  {
    selector: 'node[type="mule"]',
    style: {
      'background-color': NODE_STYLES.mule.bg,
      'border-color': NODE_STYLES.mule.border,
      width: NODE_STYLES.mule.size,
      height: NODE_STYLES.mule.size,
      'font-size': '11px',
      'font-weight': 700,
      color: '#06b6d4',
    },
  },
  // — Connected accounts
  {
    selector: 'node[type="account"]',
    style: {
      'background-color': 'rgba(6, 182, 212, 0.1)',
      'border-color': NODE_STYLES.account.border,
      width: NODE_STYLES.account.size,
      height: NODE_STYLES.account.size,
      'border-width': 2,
    },
  },
  // — Bank nodes
  {
    selector: 'node[type="bank"]',
    style: {
      'background-color': NODE_STYLES.bank.bg,
      'border-color': NODE_STYLES.bank.border,
      width: NODE_STYLES.bank.size,
      height: NODE_STYLES.bank.size,
    },
  },
  // — Entity nodes
  {
    selector: 'node[type="entity"]',
    style: {
      'background-color': NODE_STYLES.entity.bg,
      'border-color': NODE_STYLES.entity.border,
      width: NODE_STYLES.entity.size,
      height: NODE_STYLES.entity.size,
    },
  },
  // — Selected / hovered
  {
    selector: 'node:selected',
    style: {
      'border-width': 4,
      'border-color': '#f1f5f9',
      'overlay-color': '#06b6d4',
      'overlay-opacity': 0.1,
    },
  },
  // — Edges
  {
    selector: 'edge',
    style: {
      width: 1.5,
      'line-color': 'rgba(148, 163, 184, 0.25)',
      'target-arrow-color': 'rgba(148, 163, 184, 0.4)',
      'target-arrow-shape': 'triangle',
      'arrow-scale': 0.8,
      'curve-style': 'bezier',
      label: 'data(label)',
      'font-size': '9px',
      'font-family': 'Inter, sans-serif',
      color: 'rgba(148, 163, 184, 0.5)',
      'text-rotation': 'autorotate',
      'text-margin-y': -10,
    },
  },
  {
    selector: 'edge:selected',
    style: {
      width: 2.5,
      'line-color': '#06b6d4',
      'target-arrow-color': '#06b6d4',
    },
  },
];

const layout = {
  name: 'cose',
  animate: true,
  animationDuration: 800,
  padding: 50,
  nodeRepulsion: () => 8000,
  idealEdgeLength: () => 120,
  nodeOverlap: 20,
  gravity: 0.5,
};

export default function SubgraphViewer({ nodes, edges, onNodeClick }) {
  const cyRef = useRef(null);

  const handleCyReady = useCallback((cy) => {
    cyRef.current = cy;
    cy.on('tap', 'node', (evt) => {
      const node = evt.target.data();
      if (onNodeClick) onNodeClick(node);
    });
  }, [onNodeClick]);

  const elements = buildElements(nodes, edges);

  if (!elements.length) {
    return (
      <div className="cytoscape-container flex items-center justify-center text-[var(--color-text-muted)]">
        No graph data available
      </div>
    );
  }

  return (
    <CytoscapeComponent
      elements={elements}
      stylesheet={stylesheet}
      layout={layout}
      className="cytoscape-container"
      cy={handleCyReady}
    />
  );
}
