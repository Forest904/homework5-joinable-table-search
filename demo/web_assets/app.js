import {api, dimensions, empty, header, icon, iconButton, message, node, number, overlay, percent, seconds, title} from './ui.js';
import {tableViewport} from './table.js';
import {graphChooser, graphView} from './graph.js';

const main = document.querySelector('#content');
const topbar = document.querySelector('#topbar');
const announcement = document.querySelector('#announcement');
const selections = new Map();
const views = new Set();
const homeCache = new Map();
const caps = {missing: 'mancante', incompatible: 'incompatibile', unavailable: 'temporaneamente indisponibile'};
const capabilityLabels = {browse: 'Catalogo', lexical: 'Ricerca testuale', exact: 'Ricerca esatta', kg: 'Grafo dei metadati'};
const maxColumns = 32;
const selectionTip = 'Tieni premuto Ctrl (Cmd su Mac) per selezionare più colonne.';
let state;
let mode = 'catalog';
let limit = 12;
let useGraph = true;
let graphHeaders = false;
let cartExpanded = true;
let busy = false;
let requestVersion = 0;
let renderController;
let matchController;
let lastResult = readSession('mentor.lastResult');
let searchValue = '';
let selectionBar;
let modes;
let searchButton;
let searchField;

function readSession(key) {
  try { return JSON.parse(sessionStorage.getItem(key)); } catch { return null; }
}

function saveSession(key, data) {
  try { sessionStorage.setItem(key, JSON.stringify(data)); } catch { /* The current page remains usable. */ }
}

function deleteSession(key) {
  try { sessionStorage.removeItem(key); } catch { /* Storage may be disabled. */ }
}

function showNotice(text, type = 'notice', retry) {
  const notice = message(text, type);
  if (retry) notice.append(node('button', {class: 'text-button notice-retry', type: 'button', onclick: retry}, 'Riprova'));
  document.querySelector('#page-notice')?.replaceChildren(notice);
}
function path() { return location.pathname; }
function params() { return new URLSearchParams(location.search); }
function resultId() { return params().get('id') || lastResult; }
function currentResult() {
  const result = inMemoryResults.get(resultId()) ?? readSession(`mentor.result.${resultId()}`);
  return result?.snapshot === state?.snapshot ? result : null;
}
const inMemoryResults = new Map();

function reportedError(error) {
  if (error.name === 'AbortError') return;
  if (error.code === 'stale_snapshot') {
    closeDialogs();
    refresh({stale: true});
  } else showNotice(error.message, 'error');
}

function navigate(url, {replace = false} = {}) {
  if (busy) cancelMatches();
  closeDialogs();
  const old = history.state ?? {};
  if (!replace) history.replaceState({...old, scroll: window.scrollY}, '');
  history[replace ? 'replaceState' : 'pushState']({}, '', url);
  window.scrollTo(0, 0);
  render();
  if (path() === '/stato') refresh();
  main.focus({preventScroll: true});
}

function closeDialogs() {
  [...document.querySelectorAll('dialog[open]')].reverse().forEach(dialog => dialog.close());
}

function cancelMatches() {
  requestVersion++;
  matchController?.abort();
  matchController = null;
  busy = false;
  if (selectionBar) document.querySelector('#page-notice')?.replaceChildren();
}

function link(label, url, symbol, current) {
  return node('a', {href: url, 'aria-current': current ? 'page' : null, onclick: event => {
    if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey || event.button) return;
    event.preventDefault();
    navigate(url);
  }}, symbol && icon(symbol, 17), label);
}

function countSelection() {
  return [...selections.values()].reduce((total, item) => total + (item.all ? item.eligible - (item.excluded?.length ?? 0) : item.columns.length), 0);
}

function changeMode(value) {
  mode = value;
  if (modes) modes.value = value;
  updateSelection();
}

function selected(table, column) {
  const group = selections.get(table.table_id);
  if (!column) return !group?.all ? false : group.excluded?.length ? 'mixed' : true;
  return Boolean(group && (group.all ? column.distinct_count && !group.excluded?.includes(column.column_id) :
    group.columns.some(item => item.column_id === column.column_id)));
}

function selectColumn(table, column, event) {
  if (!column.distinct_count) {
    showNotice(`${header(column)} in ${title(table)} non contiene valori dati validi.`, 'error');
    return;
  }
  if (busy) cancelMatches();
  let group = selections.get(table.table_id);
  if (!(event.ctrlKey || event.metaKey)) {
    const same = countSelection() === 1 && selected(table, column) && !group?.all;
    selections.clear();
    if (!same) selections.set(table.table_id, {table, columns: [column]});
  } else if (group?.all) {
    const excluded = new Set(group.excluded ?? []);
    if (excluded.has(column.column_id)) excluded.delete(column.column_id);
    else excluded.add(column.column_id);
    if (excluded.size === group.eligible) selections.delete(table.table_id);
    else selections.set(table.table_id, {...group, excluded: [...excluded]});
  } else {
    group ??= {table, columns: []};
    group.columns = group.columns.some(item => item.column_id === column.column_id) ?
      group.columns.filter(item => item.column_id !== column.column_id) : [...group.columns, column];
    if (group.columns.length) selections.set(table.table_id, group);
    else selections.delete(table.table_id);
  }
  changeMode('exact');
}

async function selectAll(table, event) {
  if (busy) cancelMatches();
  const group = selections.get(table.table_id);
  if (group?.all) {
    if (group.excluded?.length) selections.set(table.table_id, {...group, excluded: []});
    else selections.delete(table.table_id);
    changeMode('exact');
    return;
  }
  const snapshot = state.snapshot;
  const keep = event.ctrlKey || event.metaKey;
  const previous = selectionRevision;
  try {
    const data = await api('table', {params: {snapshot, table_id: table.table_id, column_limit: 1}});
    if (snapshot !== state.snapshot || previous !== selectionRevision) return;
    const eligible = data.table.searchable_count;
    if (!eligible) { showNotice('Questa tabella non contiene colonne con valori validi.'); return; }
    if (!keep) selections.clear();
    selections.set(table.table_id, {table, all: true, eligible});
    changeMode('exact');
  } catch (error) { reportedError(error); }
}

let selectionRevision = 0;
let lastAnnouncedCount = 0;
function renderCart(amount, exactReady) {
  selectionBar.hidden = amount === 0;
  if (!amount) {
    selectionBar.replaceChildren();
    cartExpanded = true;
    return;
  }

  const toggle = node('button', {class: 'cart-toggle', type: 'button',
    title: cartExpanded ? 'Comprimi selezione verso destra' : 'Apri selezione',
    'aria-expanded': String(cartExpanded), 'aria-controls': 'selection-cart-body', onclick: () => {
      cartExpanded = !cartExpanded;
      updateSelection();
      selectionBar.querySelector('.cart-toggle').focus();
    }}, icon('select', 16), node('span', {}, 'Selezione'), icon('chevronRight', 16));
  function remove(table, column) {
    if (busy) cancelMatches();
    const group = selections.get(table.table_id);
    if (column && group.columns.length > 1) {
      group.columns = group.columns.filter(item => item.column_id !== column.column_id);
    } else selections.delete(table.table_id);
    updateSelection();
    (selectionBar.querySelector('.cart-remove') ?? selectionBar.querySelector('.cart-toggle') ?? searchField).focus();
  }
  const groups = [...selections.values()].map(({table, all, columns, excluded}) => {
    const rows = all ? [null] : columns;
    return node('li', {class: 'cart-group'}, node('strong', {class: 'cart-source'}, title(table)),
      node('ul', {}, rows.map(column => {
        const label = column ? header(column) : excluded?.length ? 'Tutta la tabella, con eccezioni' : 'Tutta la tabella';
        return node('li', {}, node('span', {}, label), iconButton('close', `Rimuovi ${label} da ${title(table)}`,
          () => remove(table, column), {class: 'icon-button cart-remove'}));
      })));
  });
  const clear = iconButton('trash', 'Svuota selezione', () => {
    if (busy) cancelMatches();
    selections.clear();
    updateSelection();
    searchField.focus();
  }, {class: 'icon-button cart-clear'});
  const singleColumn = amount === 1 && [...selections.values()][0].columns?.[0];
  const body = node('div', {id: 'selection-cart-body', class: 'cart-body', hidden: !cartExpanded},
    node('ul', {class: 'cart-list'}, groups),
    amount > maxColumns && message(`La ricerca interattiva accetta fino a ${maxColumns} colonne con dati. Restringi la selezione.`, 'error'),
    amount <= maxColumns && !exactReady && message(state?.capability_details?.exact?.action ||
      'La ricerca esatta è indisponibile per questa generazione.'),
    singleColumn && node('button', {class: 'button primary cart-column-action', type: 'button',
      disabled: busy || !exactReady, onclick: () => submitMatches(singleColumn)}, 'Trova colonne per un join'),
    node('div', {class: 'cart-actions'}, clear, node('button', {class: `button ${singleColumn ? 'secondary' : 'primary'}`, type: 'button',
      disabled: busy || amount > maxColumns || !exactReady, onclick: () => submitMatches()},
    busy ? 'Ricerca in corso…' : 'Cerca tabelle per corrispondenze')));
  selectionBar.replaceChildren(toggle, body);
}

function updateSelection() {
  selectionRevision++;
  const amount = countSelection();
  const exactReady = state?.capabilities.exact === 'ready';
  if (searchButton) {
    const exact = mode === 'exact' && path() !== '/grafo';
    const buttonLabel = exact ? 'Avvia la ricerca di corrispondenze' : 'Cerca';
    searchButton.disabled = busy || (exact && (!amount || amount > maxColumns || !exactReady));
    searchButton.title = buttonLabel;
    searchButton.setAttribute('aria-label', buttonLabel);
  }
  for (const view of views) if (view.isConnected) view.refreshSelection?.();
  if (!selectionBar || path() === '/grafo') return;
  const countText = `${number.format(amount)} ${amount === 1 ? 'colonna selezionata' : 'colonne selezionate'}`;
  if (amount !== lastAnnouncedCount) {
    lastAnnouncedCount = amount;
    announcement.textContent = countText;
  }
  renderCart(amount, exactReady);
  if (state?.snapshot) saveSession('mentor.selection', {snapshot: state.snapshot, items: [...selections], cartExpanded});
}

function viewport(groups, viewportMode, label, snapshot = state.snapshot) {
  return tableViewport({groups, snapshot, mode: viewportMode, label, selection: selected, onColumn: selectColumn,
    onAll: selectAll, onSubmit: submitMatches, onStale: reportedError});
}

function expand(groups, titleText, subtitle, trigger, snapshot = state.snapshot) {
  const grid = tableViewport({groups, snapshot, label: titleText, resizable: true, onStale: reportedError});
  const dialog = overlay(titleText, subtitle, node('div', {class: 'table-overlay-body'}, grid), trigger, 'table-overlay');
  dialog.addEventListener('close', () => grid.dispose());
}

function searchHeader() {
  const graphPage = path() === '/grafo';
  const statusPage = path() === '/stato';
  searchField = node('input', {type: 'search', name: 'q', maxlength: 500, autocomplete: 'off', value: searchValue,
    'aria-label': graphPage ? 'Trova una tabella nel grafo' : 'Cerca tabelle',
    placeholder: graphPage ? 'Trova una tabella nel grafo…' : 'Cerca tabelle per nome o argomento…', oninput: event => {
      searchValue = event.target.value;
      if (!graphPage && mode !== 'catalog') changeMode('catalog');
    }});
  searchButton = iconButton('search', 'Cerca', null, {type: 'submit'});
  const form = node('form', {class: 'search-form', role: 'search', onsubmit: event => {
    event.preventDefault();
    if (!graphPage && mode === 'exact') submitMatches();
    else submitText(graphPage);
  }}, searchField, searchButton);
  modes = node('select', {'aria-label': 'Modalità di ricerca', onchange: event => changeMode(event.target.value)},
    node('option', {value: 'catalog'}, 'Catalogo testuale'), node('option', {value: 'exact'}, 'Corrispondenze esatte'));
  modes.value = mode;
  const limits = node('select', {'aria-label': 'Numero di tabelle', onchange: event => { limit = Number(event.target.value); }},
    [6, 12, 25].map(size => node('option', {value: size}, size.toString())));
  limits.value = limit;
  const menu = node('div', {class: 'filter-menu', id: 'filter-menu', hidden: true},
    node('h2', {}, 'Filtri di ricerca'), node('label', {}, 'Modalità', modes), node('label', {}, 'Risultati da mostrare', limits));
  const toggle = iconButton('filters', 'Filtri', () => {
    menu.hidden = !menu.hidden;
    toggle.setAttribute('aria-expanded', String(!menu.hidden));
    if (!menu.hidden) modes.focus();
  }, {'aria-controls': menu.id, 'aria-expanded': 'false'});
  const filters = node('div', {class: 'filters', onkeydown: event => {
    if (event.key === 'Escape' && !menu.hidden) { menu.hidden = true; toggle.setAttribute('aria-expanded', 'false'); toggle.focus(); }
  }, onfocusout: event => {
    if (!event.currentTarget.contains(event.relatedTarget) && !menu.hidden) { menu.hidden = true; toggle.setAttribute('aria-expanded', 'false'); }
  }}, toggle, menu);
  const brand = link('', '/', null, false);
  brand.className = 'brand';
  brand.setAttribute('aria-label', 'Source Discovery · Home');
  brand.append(node('span', {class: 'brand-mark'}, icon('logo', 22)), node('span', {}, 'Source Discovery'));
  topbar.replaceChildren(node('div', {class: 'topbar-inner'}, brand,
    node('div', {class: 'search-controls', hidden: statusPage}, form, !graphPage && filters),
    node('nav', {'aria-label': 'Navigazione principale'}, link('Home', '/', 'home', path() === '/'),
      link('Risultati', lastResult ? `/risultati?id=${encodeURIComponent(lastResult)}` : '/risultati', 'results', path() === '/risultati'),
      link('Grafo', '/grafo', 'graph', graphPage), link('Stato', '/stato', null, statusPage))));
}

function heading(name, description, meta) {
  return node('header', {class: 'page-heading'}, node('div', {}, node('h1', {}, name), node('p', {}, description)), meta);
}

function resultMeta(data) {
  const count = data.kind === 'exact' ? (data.total === 1 ? 'colonna trovata' : 'colonne trovate') :
    (data.total === 1 ? 'tabella trovata' : 'tabelle trovate');
  return node('div', {class: 'result-meta', 'aria-live': 'polite'}, icon('clock', 16),
    `${number.format(data.total)} ${count} in ${seconds.format(data.elapsed_ms / 1000)} s` +
    (data.total > data.items.length ? ` · prime ${number.format(data.items.length)}` : ''));
}

function matchDetails(item, result) {
  const reused = new Set(item.matches.map(match => match.target.column_id)).size < item.matches.length;
  const details = node('details', {class: 'match-details'}, node('summary', {}, 'Colonne abbinate', icon('chevron', 15)));
  const lines = item.matches.map(match => {
    const group = result.query.find(source => source.table.table_id === match.source_table_id);
    const examples = node('div', {class: 'match-examples'});
    const check = node('button', {type: 'button', class: 'text-button', onclick: async () => {
      check.disabled = true;
      try {
        const evidence = await api('matches/evidence', {params: {snapshot: result.snapshot,
          source_column_id: match.source.column_id, target_column_id: match.target.column_id}});
        examples.replaceChildren(node('small', {}, `Condivisi: ${evidence.shared.join(', ') || '—'}`),
          node('small', {}, `Assenti: ${evidence.missing.join(', ') || '—'}`));
        check.remove();
      } catch (error) { check.disabled = false; examples.replaceChildren(message(error.message, 'error')); reportedError(error); }
    }}, 'Esempi');
    return node('li', {}, node('small', {}, title(group.table)), node('div', {}, header(match.source), icon('arrow', 13), header(match.target)),
      node('small', {}, `${number.format(match.overlap)} / ${number.format(match.query_distinct)} valori distinti`), check, examples);
  });
  details.append(node('ul', {class: 'match-list'}, lines));
  if (reused) details.append(message('Una colonna candidata contribuisce a più abbinamenti.'));
  if (item.header_hints.length) details.append(node('p', {class: 'muted'}, `Intestazioni uguali: ${item.header_hints.map(header).join(', ')}`));
  return details;
}

function exactDetails(hit, result) {
  return node('footer', {class: 'card-footer exact-evidence'},
    node('div', {class: 'card-score'}, node('strong', {}, number.format(hit.overlap)),
      node('span', {}, `su ${number.format(result.query_distinct)} valori distinti · ${header(hit)}`)),
    node('p', {}, node('strong', {}, 'Condivisi '), hit.shared.join(', ') || '—'),
    node('p', {}, node('strong', {}, 'Assenti '), hit.missing.join(', ') || '—'));
}

function catalogEvidence(item) {
  const text = Object.values(item.evidence || {}).flat()[0];
  const graph = item.kg;
  const safe = text && new DOMParser().parseFromString(text, 'text/html').body.textContent;
  return [safe && node('p', {class: 'catalog-evidence', title: safe}, safe), Boolean(graph?.relations?.length) &&
    node('details', {class: 'match-details'}, node('summary', {}, `Grafo · posizione testuale ${graph.lexical_rank}`),
      node('p', {class: 'muted'}, `Bonus ${number.format(graph.bonus)}`),
      node('ul', {class: 'match-list'}, graph.relations.map(relation => node('li', {},
        `${({article_link: 'Link verso un articolo', shared_article: 'Stesso articolo', shared_header: 'Intestazione condivisa'})[relation.type]} · ` +
        `${relation.header ?? relation.node} · riferimento ${relation.reference_table_id}`))))];
}

function card(item, result, exactHit) {
  const grid = viewport([{table: item}], 'select', title(item));
  views.add(grid);
  return node('article', {class: 'table-card'}, node('header', {class: 'table-card-header'},
    item.rank && node('span', {class: 'rank', 'aria-label': `Posizione ${item.rank}`}, `#${item.rank}`),
    node('div', {class: 'table-title'}, node('h2', {title: title(item)}, title(item)), node('p', {}, dimensions(item))),
    node('div', {class: 'card-actions'}, iconButton('graph', `Apri nel grafo · ${title(item)}`, () => goGraph(item.table_id)),
      iconButton('expand', `Espandi tabella · ${title(item)}`, event => expand([{table: item}], title(item), dimensions(item), event.currentTarget)))),
  grid, exactHit ? exactDetails(exactHit, result) : result ? node('footer', {class: 'card-footer'},
    node('div', {class: 'card-score'}, node('strong', {}, percent.format(item.coverage)),
      node('span', {}, `copertura media · ${item.matches.length}/${result.query_columns} colonne`)),
    matchDetails(item, result)) :
    node('div', {class: 'card-evidence'}, catalogEvidence(item)));
}

function grid(items, result) {
  return node('div', {class: 'card-grid'}, items.map((item, index) => result?.kind === 'exact' ?
    card({...item.table, rank: index + 1}, result, item) : card(item, result)));
}

function queryPanel(result) {
  const groups = result.query;
  const projection = viewport(groups, 'query', 'Colonne della query', result.snapshot);
  views.add(projection);
  return node('aside', {class: 'query-panel'}, node('header', {class: 'query-header'}, node('div', {}, node('h2', {}, 'Query di partenza'),
    node('p', {}, `${number.format(result.query_columns)} ${result.query_columns === 1 ? 'colonna' : 'colonne'} · ` +
      `${number.format(groups.length)} ${groups.length === 1 ? 'tabella' : 'tabelle'}`)),
  iconButton('expand', 'Espandi tabella della query', event => expand(groups, 'Colonne della query',
    'Righe di esempio indipendenti per fonte', event.currentTarget, result.snapshot))),
  projection, node('p', {class: 'query-caption'}, 'Righe di esempio indipendenti per fonte.'),
  result.skipped_columns > 0 && node('p', {class: 'query-caption'}, `${number.format(result.skipped_columns)} colonne senza dati escluse.`));
}

function submitText(graphPage) {
  const q = searchField.value.trim();
  if (graphPage && !q) { navigate('/grafo'); return; }
  const query = new URLSearchParams(q ? {q} : {});
  if (!graphPage && limit !== 12) query.set('limite', limit);
  if (!graphPage && !useGraph) query.set('kg', 'false');
  navigate(`${graphPage ? '/grafo' : '/'}${query.size ? `?${query}` : ''}`);
}

async function submitMatches(exactColumn = null) {
  const amount = countSelection();
  if (!amount || amount > maxColumns || busy || state?.capabilities.exact !== 'ready') return;
  const version = ++requestVersion;
  matchController = new AbortController();
  busy = true;
  updateSelection();
  showNotice(exactColumn ? 'Ricerca delle colonne in corso…' : 'Ricerca delle tabelle in corso…');
  const snapshot = state.snapshot;
  try {
    const body = exactColumn ? {snapshot, column_id: exactColumn.column_id, k: limit} :
      {snapshot, limit, selections: [...selections.values()].map(group => ({
        table_id: group.table.table_id,
        ...(group.all ? {all: true, exclude: group.excluded ?? []} : {columns: group.columns.map(column => column.column_id)}),
      }))};
    const data = await api(exactColumn ? 'exact' : 'matches', {signal: matchController.signal, body});
    if (version !== requestVersion || snapshot !== state.snapshot) return;
    const result = {...data, kind: exactColumn ? 'exact' : 'matches'};
    lastResult = crypto.randomUUID();
    const ids = readSession('mentor.resultIds') || [];
    ids.unshift(lastResult);
    while (ids.length > 6) { const old = ids.pop(); deleteSession(`mentor.result.${old}`); inMemoryResults.delete(old); }
    inMemoryResults.set(lastResult, result);
    saveSession('mentor.resultIds', ids);
    saveSession(`mentor.result.${lastResult}`, result);
    saveSession('mentor.lastResult', lastResult);
    selections.clear();
    searchValue = '';
    navigate(`/risultati?id=${encodeURIComponent(lastResult)}`);
  } catch (error) {
    if (version === requestVersion) {
      if (error.code === 'empty_column' || error.code === 'stale_snapshot') reportedError(error);
      else if (error.name !== 'AbortError') showNotice(error.message, 'error', () => submitMatches(exactColumn));
    }
  }
  finally { if (version === requestVersion) { busy = false; updateSelection(); } }
}

function goGraph(tableId) { navigate(`/grafo?${new URLSearchParams({tabella: tableId})}`); }

async function renderGraph(content, signal) {
  const tableId = params().get('tabella');
  const q = params().get('q');
  if (state.capabilities.kg !== 'ready') {
    content.replaceChildren(empty('Grafo indisponibile', 'Il grafo della generazione attiva è ' + (caps[state.capabilities.kg] ?? 'indisponibile') + '.',
      node('button', {class: 'button secondary', type: 'button', onclick: () => refresh()}, 'Riprova')));
    return;
  }
  const snapshot = state.snapshot;
  if (q) {
    const results = await api('home', {params: {snapshot, q, kg: false, limit: 8, stats: true}, signal});
    if (signal.aborted) return;
    const comparable = value => value.replaceAll('_', ' ').trim().replace(/\s+/g, ' ').toLowerCase();
    const named = results.items.filter(item => comparable(title(item)) === comparable(q));
    if (named.length === 1 || results.items.length === 1) {
      const match = named[0] ?? results.items[0];
      navigate(`/grafo?${new URLSearchParams({tabella: match.table_id})}`, {replace: true});
    } else content.replaceChildren(graphChooser(results.items, goGraph));
    return;
  }
  const example = tableId || (await api('home', {params: {snapshot, limit: 1, stats: true}, signal})).items[0]?.table_id;
  if (!example) { content.replaceChildren(empty('Il catalogo è vuoto', 'Attiva una generazione che contenga tabelle.')); return; }
  const data = await api('graph', {params: {snapshot, table_id: example, headers: graphHeaders}, signal});
  if (signal.aborted) return;
  const view = graphView({data, includeHeaders: graphHeaders, onFocus: goGraph, onError: reportedError,
    onHeaders: checked => { graphHeaders = checked; render(); },
    onExpand: (table, trigger) => expand([{table}], title(table), dimensions(table), trigger, snapshot)});
  views.add(view);
  content.replaceChildren(view);
}

function statusPanel() {
  const refreshButton = node('button', {class: 'button secondary', type: 'button', onclick: () => refresh()}, 'Aggiorna stato');
  if (state?.connectionError) {
    return empty('Connessione all’API indisponibile', state.action, refreshButton);
  }
  if (!state) return message('Verifica dei servizi…');
  return node('section', {class: 'status-panel', 'aria-label': 'Capacità della generazione'},
    node('div', {class: 'status-heading'}, node('p', {}, state.snapshot ?
      `${state.snapshot} · ${({full: 'Corpus completo', sample: 'Campione', fixture: 'Fixture'})[state.scope] ?? state.scope}` :
      'Generazione da attivare'), refreshButton),
    node('dl', {}, Object.entries(capabilityLabels).map(([role, label]) => {
      const current = state.capabilities[role];
      const detail = state.capability_details?.[role];
      const value = current === 'ready' ? 'Disponibile' : caps[current] ?? 'Indisponibile';
      return node('div', {class: 'status-row'}, node('dt', {}, label), node('dd', {},
        node('strong', {class: current === 'ready' ? 'status-ready' : 'status-problem'}, value),
        detail?.prerequisite && node('span', {}, detail.prerequisite),
        current !== 'ready' && detail?.action && node('p', {}, detail.action)));
    })));
}

function catalogOrder() {
  return node('div', {class: 'catalog-order', role: 'group', 'aria-label': 'Ordine dei risultati'},
    [[false, 'Ordine testuale'], [true, 'Con grafo']].map(([kg, label]) => node('button', {
      class: 'button secondary', type: 'button', 'aria-pressed': String(kg === useGraph), onclick: () => {
        if (kg === useGraph) return;
        const query = params();
        if (kg) query.delete('kg');
        else query.set('kg', 'false');
        navigate(`/?${query}`);
        document.querySelector('.catalog-order button[aria-pressed="true"]')?.focus();
      },
    }, label)));
}

async function render() {
  renderController?.abort();
  renderController = new AbortController();
  const {signal} = renderController;
  for (const view of views) view.dispose?.();
  views.clear();
  selectionBar = null;
  searchValue = params().get('q') || '';
  document.title = path() === '/grafo' ? 'Knowledge Graph · Source Discovery' :
    path() === '/risultati' ? 'Risultati · Source Discovery' :
    path() === '/stato' ? 'Stato · Source Discovery' : 'Source Discovery';
  if (path() === '/') {
    const requested = Number(params().get('limite'));
    limit = [6, 12, 25].includes(requested) ? requested : 12;
    if (params().has('q')) { useGraph = params().get('kg') !== 'false'; mode = 'catalog'; }
  }
  searchHeader();
  const notice = node('div', {id: 'page-notice'});
  const intro = node('div');
  const content = node('div', {class: 'page-content'});
  if (path() === '/stato') {
    main.replaceChildren(notice, heading('Stato del sistema', 'Disponibilità dei servizi per la generazione attiva.'), statusPanel());
    return;
  }
  if (state?.snapshot && path() !== '/grafo') {
    selectionBar = node('aside', {class: 'selection-cart', 'aria-label': 'Selezione per la ricerca', hidden: true});
    main.replaceChildren(notice, intro, node('div', {class: 'browse-layout'}, content, selectionBar));
    updateSelection();
  } else main.replaceChildren(notice, content);
  if (!state?.snapshot) {
    content.append(empty(state?.connectionError ? 'Connessione all’API indisponibile' : 'Catalogo indisponibile',
      state?.action || 'Avvia Explorer e attiva una generazione.',
      node('button', {class: 'button secondary', type: 'button', onclick: () => refresh()}, 'Riprova')));
    return;
  }
  if (path() === '/risultati') {
    const result = currentResult();
    if (!result) { content.append(empty('Nessuna ricerca avviata', 'Scegli una o più colonne dalla Home per trovare corrispondenze.',
      link('Esplora il catalogo', '/', 'arrow', false))); return; }
    intro.append(heading(result.kind === 'exact' ? 'Colonne per il join' : 'Tabelle per corrispondenze',
      result.kind === 'exact' ? 'Ordinate per numero di valori distinti condivisi.' :
        'Ordinate per copertura media delle colonne selezionate.', resultMeta(result)));
    content.append(node('div', {class: 'results-layout'}, queryPanel(result), result.items.length ? grid(result.items, result) :
        empty('Nessuna corrispondenza', 'Prova a selezionare altre colonne nel catalogo.', link('Torna alla Home', '/', 'arrow', false))));
    return;
  }
  if (path() === '/grafo') {
    content.append(heading('Knowledge Graph', 'Esplora i collegamenti osservati tra tabelle, articoli e intestazioni.'));
    const graphBody = node('div', {}, message('Caricamento del grafo…'));
    content.append(graphBody);
    try { await renderGraph(graphBody, signal); }
    catch (error) {
      if (signal.aborted) return;
      graphBody.replaceChildren(empty('Impossibile aprire il grafo', error.message,
        node('button', {class: 'button secondary', type: 'button', onclick: () => navigate('/grafo')}, 'Apri l’esempio')));
      reportedError(error);
    }
    return;
  }
  const q = searchValue;
  const subtitle = q ? `Ricerca: ${q}` : selectionTip;
  const snapshot = state.snapshot;
  const lookup = JSON.stringify([snapshot, q, limit, useGraph]);
  const pageTitle = q ? 'Tabelle trovate' : 'Esplora il catalogo';
  intro.append(heading(pageTitle, subtitle));
  if (q) intro.append(catalogOrder());
  content.append(message('Caricamento delle tabelle…'));
  try {
    const data = homeCache.get(lookup) || await api('home', {params: {snapshot, q, limit, stats: true, kg: useGraph}, signal});
    if (signal.aborted) return;
    if (homeCache.size > 12) homeCache.delete(homeCache.keys().next().value);
    if (!q) homeCache.set(lookup, data);
    const meta = q ? resultMeta(data) : state.scope !== 'full' &&
      node('span', {class: 'scope'}, state.scope === 'sample' ? 'Campione' : 'Fixture');
    intro.firstElementChild.replaceWith(heading(pageTitle, subtitle, meta));
    if (q && useGraph && caps[data.kg]) intro.append(message(`Grafo ${caps[data.kg]}. Le tabelle seguono l’ordine testuale.`));
    content.replaceChildren(data.items.length ? grid(data.items) : empty(q ? 'Nessuna tabella trovata' : 'Catalogo vuoto',
      q ? 'Prova un nome, un’intestazione o un argomento diverso.' : 'Attiva una generazione che contenga tabelle.'));
    updateSelection();
  } catch (error) {
    if (signal.aborted) return;
    content.replaceChildren(empty(q ? 'Ricerca testuale indisponibile' : 'Catalogo indisponibile', error.message,
      node('div', {class: 'catalog-actions'},
        node('button', {class: 'button secondary', type: 'button', onclick: () => refresh()}, 'Riprova'),
        q && link('Sfoglia il catalogo', '/', 'grid', false))));
    if (error.code === 'stale_snapshot') reportedError(error);
  }
}

let startup = true;
let refreshing = false;
let staleRequested = false;
let knownSnapshot;
async function refresh({stale = false} = {}) {
  if (refreshing) {
    staleRequested ||= stale;
    return;
  }
  refreshing = true;
  try {
    const next = await api('status');
    if (next.api_version !== 2) throw new Error('Aggiorna l’API con il launcher dell’Explorer.');
    const changed = knownSnapshot !== undefined && next.snapshot !== knownSnapshot;
    if (stale || changed) {
      closeDialogs();
      selections.clear(); homeCache.clear(); lastResult = null; cancelMatches();
      (readSession('mentor.resultIds') || []).forEach(id => deleteSession(`mentor.result.${id}`));
      inMemoryResults.clear();
      deleteSession('mentor.resultIds');
      deleteSession('mentor.selection'); deleteSession('mentor.lastResult');
    } else if (startup) {
      const saved = readSession('mentor.selection');
      if (saved?.snapshot === next.snapshot) {
        saved.items.forEach(([id, group]) => selections.set(id, group));
        cartExpanded = saved.cartExpanded ?? true;
      }
      mode = selections.size ? 'exact' : 'catalog';
    }
    state = next;
    knownSnapshot = next.snapshot;
    startup = false;
    render();
    if (stale || changed) showNotice('Il catalogo è cambiato. Seleziona di nuovo le colonne sullo snapshot attivo.');
  } catch (error) {
    state = {snapshot: null, capabilities: {}, action: error.message, connectionError: true};
    render();
  } finally {
    refreshing = false;
    if (staleRequested) {
      staleRequested = false;
      refresh({stale: true});
    }
  }
}

window.addEventListener('popstate', () => {
  if (busy) cancelMatches();
  closeDialogs();
  render();
  requestAnimationFrame(() => window.scrollTo(0, history.state?.scroll || 0));
});
searchHeader();
main.append(message('Apertura del catalogo…'));
refresh();
