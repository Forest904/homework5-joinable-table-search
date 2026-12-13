import {graphControls, graphStage} from './graph-stage.js';
import {api, dimensions, icon, node, number, overlay, title} from './ui.js';

const MAX_NODES = 60;
const TRAIL_LENGTH = 12;
export const nodeKey = (kind, id) => JSON.stringify([kind, id]);

function expandPosition(origin, nodes, center) {
  for (let ring = 1; ; ring++) {
    let best;
    let distance = Infinity;
    for (let row = -ring; row <= ring; row++) {
      for (let column = -ring; column <= ring; column++) {
        if (Math.max(Math.abs(row), Math.abs(column)) !== ring) continue;
        const x = origin.x + column * 195;
        const y = origin.y + row * 74;
        const score = Math.hypot(center.x - x, center.y - y);
        if (score < distance && ![...nodes.values()].some(entry => Math.abs(entry.x - x) < 169 && Math.abs(entry.y - y) < 58)) {
          best = {x, y};
          distance = score;
        }
      }
    }
    if (best) return best;
  }
}

function neighbors(edges) {
  const adjacent = new Map();
  for (const {from, to} of edges.values()) {
    if (!adjacent.has(from)) adjacent.set(from, new Set());
    if (!adjacent.has(to)) adjacent.set(to, new Set());
    adjacent.get(from).add(to);
    adjacent.get(to).add(from);
  }
  return adjacent;
}

function pathTo(from, to, adjacent) {
  const before = new Map([[from, null]]);
  const queue = [from];
  for (const key of queue) {
    if (key === to) break;
    for (const other of adjacent.get(key) ?? []) {
      if (before.has(other)) continue;
      before.set(other, key);
      queue.push(other);
    }
  }
  if (!before.has(to)) return [];
  const path = [];
  for (let key = to; key !== from; key = before.get(key)) path.unshift(key);
  return path;
}

export function openGraphExplorer({data, network, includeHeaders, legend, trigger, onError}) {
  const initial = network(data);
  const nodes = initial.nodes;
  const edges = new Map(initial.edges.map(edge => [edgeKey(edge), edge]));
  const pages = new Map();
  let active = initial.root;
  let trail = [active];
  let pending;
  let limited = false;
  let closed = false;

  const camera = graphStage(activate);
  const status = node('span', {class: 'graph-explore-status', role: 'status'});
  const label = node('strong', {class: 'graph-explore-label'});
  const action = node('span', {class: 'graph-explore-action'});
  const limitNotice = node('span', {class: 'graph-limit', hidden: true}, 'Vista limitata ai rami più recenti.');

  function edgeKey({from, to, type}) { return JSON.stringify([from, to, type]); }

  function show(text, nextAction = null, error = false) {
    label.textContent = nodes.get(active).label;
    status.textContent = text;
    status.classList.toggle('graph-explore-error', error);
    action.replaceChildren(...(nextAction ? [nextAction] : []));
    limitNotice.hidden = !limited;
  }

  function trim(keepNearby) {
    if (nodes.size <= MAX_NODES) return;
    limited = true;
    const adjacent = neighbors(edges);
    const keep = new Set([active, ...trail, ...keepNearby]);
    // Keep the most recent branches reachable from the active neighborhood and traversal.
    const newest = [...nodes.keys()].reverse();
    for (const key of keep) {
      if (keep.size === MAX_NODES) break;
      for (const candidate of newest) {
        if (adjacent.get(key)?.has(candidate)) keep.add(candidate);
        if (keep.size === MAX_NODES) break;
      }
    }
    for (const key of nodes.keys()) {
      if (!keep.has(key)) {
        nodes.delete(key);
        pages.delete(key);
      }
    }
    for (const [key, {from, to}] of edges) if (!nodes.has(from) || !nodes.has(to)) edges.delete(key);
  }

  function merge(newNodes, newEdges) {
    const origin = nodes.get(active);
    const center = camera.center();
    for (const [key, entry] of newNodes) {
      const current = nodes.get(key);
      nodes.delete(key);
      nodes.set(key, current ?? {...entry, ...expandPosition(origin, nodes, center)});
    }
    for (const edge of newEdges) edges.set(edgeKey(edge), edge);
    trim(newNodes.keys());
    camera.update(nodes, [...edges.values()], active, {interactive: true});
  }

  function tableStatus(result) {
    const links = result.article || result.links.length || result.headers.length;
    if (!links) return 'Nessun collegamento per questa tabella.';
    if (result.more_links || result.more_headers) return 'Mostrato un sottoinsieme dei collegamenti disponibili.';
    return 'Intorno della tabella disponibile.';
  }

  async function activate(key) {
    const entry = nodes.get(key);
    if (!entry || closed) return;
    if (key !== active) {
      const steps = pathTo(active, key, neighbors(edges));
      trail = steps.length ? [...trail, ...steps].slice(-TRAIL_LENGTH) : [key];
      active = key;
    }
    pending?.abort();
    camera.update(nodes, [...edges.values()], active, {interactive: true});
    if (entry.kind === 'header') {
      show(`${number.format(entry.degree)} tabelle condividono questa intestazione.`);
      return;
    }
    const offset = pages.get(key);
    if (entry.kind === 'article' && offset === null) {
      const reload = node('button', {class: 'button secondary', type: 'button', onclick: () => {
        pages.delete(key);
        activate(key);
      }}, 'Rivedi le tabelle');
      show('Tutte le tabelle dell’articolo sono state caricate.', reload);
      return;
    }
    const controller = new AbortController();
    pending = controller;
    const {signal} = controller;
    show(entry.kind === 'table' ? 'Caricamento dei collegamenti…' : 'Caricamento delle tabelle…');
    try {
      if (entry.kind === 'table') {
        const result = await api('graph', {params: {snapshot: data.snapshot, table_id: entry.id, headers: includeHeaders}, signal});
        if (signal.aborted) return;
        const next = network(result);
        merge(next.nodes, next.edges);
        show(tableStatus(result));
      } else {
        const result = await api('graph/article', {params: {snapshot: data.snapshot, article: entry.id, offset: offset ?? 0}, signal});
        if (signal.aborted) return;
        pages.set(key, result.more ? (offset ?? 0) + result.items.length : null);
        const related = new Map(result.items.map(table => [nodeKey('table', table.table_id),
          {kind: 'table', type: 'table', id: table.table_id, label: title(table), detail: dimensions(table)}]));
        merge(related, [...related.keys()].map(to => ({from: key, to, type: 'table'})));
        const more = result.more && node('button', {class: 'button secondary', type: 'button', onclick: () => activate(key)}, 'Altre tabelle');
        show(result.more ? 'L’articolo contiene altre tabelle.' : result.items.length ?
          'Tutte le tabelle dell’articolo sono state caricate.' : 'Nessuna tabella disponibile per questo articolo.', more);
      }
    } catch (error) {
      if (signal.aborted) return;
      const retry = node('button', {class: 'button secondary', type: 'button', onclick: () => activate(key)}, 'Riprova');
      show(error.message, retry, true);
      if (error.code === 'stale_snapshot') onError(error);
    }
  }

  camera.update(nodes, [...edges.values()], active, {interactive: true});
  show(tableStatus(data));
  const body = node('section', {class: 'graph-explore'},
    node('div', {class: 'graph-toolbar'}, legend(), graphControls(camera)),
    node('div', {class: 'graph-explore-summary'}, icon('graph', 16), label, status, action, limitNotice), camera.stage);
  const dialog = overlay('Knowledge Graph', null, body, trigger, 'graph-overlay');
  dialog.addEventListener('close', () => {
    closed = true;
    pending?.abort();
    camera.dispose();
  });
  return dialog;
}
