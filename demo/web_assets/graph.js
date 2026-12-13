import {graphControls, graphStage} from './graph-stage.js';
import {nodeKey, openGraphExplorer} from './graph-explorer.js';
import {api, dimensions, empty, icon, message, node, number, title} from './ui.js';

const kinds = {focus: 'Tabella selezionata', table: 'Tabella dello stesso articolo', source: 'Articolo di origine',
  link: 'Link uscente', header: 'Intestazione condivisa'};
const readable = value => value.replaceAll('_', ' ');

function layout(data) {
  const left = [data.article && {type: 'source', value: data.article, x: 310, y: 330}].filter(Boolean);
  const focus = {type: 'focus', value: data.table, x: 552, y: 330};
  const at = (index, size, low, high) => size === 1 ? (low + high) / 2 : low + (high - low) * index / (size - 1);
  const peers = data.peers.map((value, i) => ({type: 'table', value, x: 105, y: at(i, data.peers.length, 48, 612)}));
  const links = data.links.map((value, i) => ({type: 'link', value, x: i % 2 ? 995 : 820,
    y: at(Math.floor(i / 2), Math.ceil(data.links.length / 2), 66, 590) + (i % 2 ? 24 : 0)}));
  const headers = data.headers.map((value, i) => ({type: 'header', value, x: i < 4 ? 420 : 625,
    y: i < 4 ? 47 + i * 57 : 425 + (i - 4) * 56}));
  return {nodes: [focus, ...left, ...peers, ...links, ...headers], focus, source: left[0]};
}

function identity({type, value}) {
  const kind = value.table_id ? 'table' : type === 'header' ? 'header' : 'article';
  const id = value.table_id ?? value.id;
  return {kind, id, key: nodeKey(kind, id), label: kind === 'table' ? title(value) : readable(value.label ?? id)};
}

function network(data) {
  const graph = layout(data);
  const nodes = new Map();
  const edges = [];
  const root = identity(graph.focus).key;
  for (const entry of graph.nodes) {
    const {key, ...fields} = identity(entry);
    if (!nodes.has(key)) nodes.set(key, {...fields, x: entry.x, y: entry.y, degree: entry.value.degree,
      detail: fields.kind === 'table' ? dimensions(entry.value) : null,
      type: entry.type === 'focus' ? 'table' : entry.type});
    if (entry === graph.focus) continue;
    if (entry.type === 'source') edges.push({from: key, to: root, type: 'table'});
    else {
      const origin = entry.type === 'table' ? graph.source : graph.focus;
      if (origin) edges.push({from: identity(origin).key, to: key, type: entry.type});
    }
  }
  return {root, nodes, edges};
}

export function graphView({data, includeHeaders, onHeaders, onFocus, onExpand, onError}) {
  const graph = layout(data);
  const inspector = node('section', {class: 'graph-inspector', 'aria-label': 'Dettagli del nodo'});
  let detailVersion = 0;
  let fullscreen;

  async function inspect(entry) {
    const version = ++detailVersion;
    const {type, value} = entry;
    const label = value.table_id ? title(value) : readable(value.label ?? value.id);
    const caption = value.table_id ? dimensions(value) : `${number.format(value.degree)} tabelle nel catalogo` +
      (type === 'link' ? ` · ${number.format(value.count)} link nelle celle` : '');
    inspector.replaceChildren(node('div', {class: 'inspector-title'}, node('span', {class: `legend-dot ${type}`}), kinds[type]),
      node('h3', {}, label), node('p', {class: 'muted'}, caption));
    if (value.table_id) {
      inspector.append(node('button', {class: 'button secondary', type: 'button', onclick: event => onExpand(value, event.currentTarget)},
        icon('expand'), 'Espandi tabella'));
      return;
    }
    if (type === 'header') return;
    const list = node('ul', {class: 'relationship-list'});
    inspector.append(list);
    const more = node('button', {class: 'button secondary', type: 'button', onclick: () => load()}, 'Altre tabelle');
    let offset = 0;
    async function load() {
      more.remove();
      const progress = message('Caricamento delle tabelle…');
      inspector.append(progress);
      try {
        const answer = await api('graph/article', {params: {snapshot: data.snapshot, article: value.id, offset}});
        if (version !== detailVersion) return;
        offset += answer.items.length;
        list.append(...answer.items.map(table => node('li', {}, node('button', {type: 'button', class: 'text-button',
          onclick: () => onFocus(table.table_id)}, title(table), icon('arrow', 15)))));
        if (answer.more) inspector.append(more);
      } catch (error) {
        if (version === detailVersion) inspector.append(message(error.message, 'error'), more);
        onError(error);
      } finally { progress.remove(); }
    }
    await load();
  }

  const actions = graph.nodes.map(entry => {
    const {key, label} = identity(entry);
    const action = () => entry.type === 'table' ? onFocus(entry.value.table_id) : inspect(entry);
    return {key, entry, label, action};
  });
  const plotted = network(data);
  const camera = graphStage(key => actions.find(action => action.key === key)?.action(), {width: 1100, height: 660});
  camera.update(plotted.nodes, plotted.edges, plotted.root);
  inspect(graph.focus);
  const truncated = [data.more_peers && 'tabelle dello stesso articolo', data.more_links && 'link uscenti',
    data.more_headers && 'intestazioni'].filter(Boolean);
  const legend = () => node('div', {class: 'graph-legend'}, ['source', 'link', 'header']
    .filter(kind => kind !== 'header' || includeHeaders).map(kind =>
      node('span', {}, node('i', {class: `legend-dot ${kind}`}), kinds[kind])));
  const view = node('div', {class: 'graph-layout'},
    node('section', {class: 'graph-card'},
      node('div', {class: 'graph-toolbar'}, legend(), graphControls(camera, event => {
        fullscreen = openGraphExplorer({data, network, includeHeaders, legend, trigger: event.currentTarget, onError});
      })), camera.stage),
    node('aside', {class: 'graph-sidebar'},
      node('label', {class: 'check graph-filter'}, node('input', {type: 'checkbox', checked: includeHeaders,
        onchange: event => onHeaders(event.target.checked)}), 'Mostra intestazioni condivise'), inspector,
      node('details', {class: 'graph-relations'}, node('summary', {}, `Relazioni (${actions.length - 1})`),
        truncated.length > 0 && node('p', {class: 'muted'}, `Vista limitata per ${truncated.join(', ')}.`),
        node('ul', {class: 'relationship-list'}, actions.slice(1).map(({entry, label, action}) => node('li', {},
          node('button', {class: 'text-button', type: 'button', onclick: action},
            node('span', {}, label, node('small', {}, kinds[entry.type])), icon('arrow', 16))))),
        actions.length === 1 && message('Nessuna relazione disponibile per questa tabella.'))));
  view.dispose = () => {
    camera.dispose();
    if (fullscreen?.open) fullscreen.close();
    detailVersion++;
  };
  return view;
}

export function graphChooser(items, onFocus) {
  return items.length ? node('section', {class: 'graph-chooser', 'aria-label': 'Tabelle trovate nel grafo'},
    node('h2', {}, 'Scegli una tabella'), node('ul', {class: 'relationship-list'}, items.map(table => node('li', {},
      node('button', {class: 'text-button', type: 'button', onclick: () => onFocus(table.table_id)},
        node('span', {}, title(table), node('small', {}, dimensions(table))), icon('arrow')))))) :
    empty('Nessuna tabella trovata', 'Prova un nome o un argomento diverso.');
}
