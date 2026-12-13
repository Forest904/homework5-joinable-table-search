import {icon, iconButton, node} from './ui.js';

const colors = {table: '#646ba6', source: '#646ba6', link: '#18788d', header: '#94613a'};
const nodeKinds = {table: 'Tabella', article: 'Articolo', header: 'Intestazione'};
const halfWidth = 75;
const halfHeight = 24;

export function graphControls(camera, fullscreen) {
  return node('div', {class: 'graph-controls'},
    iconButton('minus', 'Riduci grafo', () => camera.zoom(.8)),
    iconButton('plus', 'Ingrandisci grafo', () => camera.zoom(1.25)),
    iconButton('expand', 'Adatta grafo alla vista', camera.fit),
    fullscreen && iconButton('fullscreen', 'Grafo a schermo intero', fullscreen));
}

export function graphStage(onNode, overviewSize) {
  const stage = node('div', {class: 'graph-stage', tabindex: '0',
    'aria-label': 'Grafo. Usa le frecce per spostarti e i tasti più o meno per lo zoom.'});
  const canvas = node('canvas', {'aria-hidden': 'true'});
  const scene = node('div', {class: 'graph-scene'});
  stage.append(canvas, scene);
  const buttons = new Map();
  let graph = new Map();
  let edges = [];
  let scale = 1;
  let shiftX = 0;
  let shiftY = 0;
  let width = 0;
  let height = 0;
  let drag = null;
  let frame = 0;

  function draw() {
    frame = 0;
    const dpr = devicePixelRatio || 1;
    if (canvas.width !== Math.round(width * dpr) || canvas.height !== Math.round(height * dpr)) {
      canvas.width = Math.round(width * dpr);
      canvas.height = Math.round(height * dpr);
    }
    const ctx = canvas.getContext('2d');
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.clearRect(0, 0, width, height);
    ctx.translate(shiftX, shiftY);
    ctx.scale(scale, scale);
    ctx.lineWidth = 1.5;
    ctx.globalAlpha = .62;
    for (const {from, to, type} of edges) {
      const origin = graph.get(from);
      const target = graph.get(to);
      const dx = target.x - origin.x;
      const dy = target.y - origin.y;
      const horizontal = Math.abs(dx) / halfWidth >= Math.abs(dy) / halfHeight;
      const nx = horizontal ? Math.sign(dx) : 0;
      const ny = horizontal ? 0 : Math.sign(dy);
      const x1 = origin.x + nx * halfWidth;
      const y1 = origin.y + ny * halfHeight;
      const x2 = target.x - nx * halfWidth;
      const y2 = target.y - ny * halfHeight;
      const bend = horizontal ? Math.abs(x2 - x1) / 2 : Math.abs(y2 - y1) / 2;
      ctx.strokeStyle = ctx.fillStyle = colors[type];
      ctx.setLineDash(type === 'header' ? [4, 5] : []);
      ctx.beginPath();
      ctx.moveTo(x1, y1);
      ctx.bezierCurveTo(x1 + nx * bend, y1 + ny * bend, x2 - nx * bend, y2 - ny * bend, x2, y2);
      ctx.stroke();
      if (type === 'link') {
        ctx.beginPath();
        ctx.moveTo(x2, y2);
        ctx.lineTo(x2 - 8 * nx + 4 * ny, y2 - 8 * ny - 4 * nx);
        ctx.lineTo(x2 - 8 * nx - 4 * ny, y2 - 8 * ny + 4 * nx);
        ctx.fill();
      }
    }
  }

  function transform() {
    scene.style.transform = `translate(${shiftX}px,${shiftY}px) scale(${scale})`;
    if (!frame) frame = requestAnimationFrame(draw);
  }

  function fit() {
    if (!graph.size || !stage.clientWidth || !stage.clientHeight) return;
    const xs = [...graph.values()].map(entry => entry.x);
    const ys = [...graph.values()].map(entry => entry.y);
    const left = overviewSize ? 0 : Math.min(...xs) - halfWidth - 26;
    const right = overviewSize?.width ?? Math.max(...xs) + halfWidth + 26;
    const top = overviewSize ? 0 : Math.min(...ys) - halfHeight - 22;
    const bottom = overviewSize?.height ?? Math.max(...ys) + halfHeight + 22;
    scale = Math.min(1, width / (right - left), height / (bottom - top));
    shiftX = (width - (left + right) * scale) / 2;
    shiftY = (height - (top + bottom) * scale) / 2;
    transform();
  }

  function zoom(factor) {
    const next = Math.max(Math.min(.18, scale), Math.min(2.4, scale * factor));
    shiftX = width / 2 - (width / 2 - shiftX) * next / scale;
    shiftY = height / 2 - (height / 2 - shiftY) * next / scale;
    scale = next;
    transform();
  }

  function update(nodes, relations, active, {interactive = false} = {}) {
    graph = nodes;
    edges = relations;
    for (const [key, button] of buttons) {
      if (!nodes.has(key)) {
        button.remove();
        buttons.delete(key);
      }
    }
    for (const [key, entry] of nodes) {
      let button = buttons.get(key);
      if (!button) {
        const description = [nodeKinds[entry.kind], entry.label, entry.detail].filter(Boolean).join(' · ');
        button = node('button', {type: 'button', title: description, 'aria-label': interactive ? description : null,
          'data-node-kind': entry.kind, 'data-node-id': entry.id, onclick: () => onNode(key),
          onfocus: event => {
            if (!event.currentTarget.matches(':focus-visible')) return;
            const {x, y} = graph.get(key);
            const screenX = x * scale + shiftX;
            const screenY = y * scale + shiftY;
            if (screenX < halfWidth * scale || screenX > width - halfWidth * scale ||
                screenY < halfHeight * scale || screenY > height - halfHeight * scale) {
              shiftX = width / 2 - x * scale;
              shiftY = height / 2 - y * scale;
              transform();
            }
          }},
        icon(entry.kind === 'table' ? 'grid' : 'graph', 16), node('span', {}, entry.label));
        buttons.set(key, button);
        scene.append(button);
      }
      button.className = `graph-node ${entry.type}${key === active ? ' focus' : ''}`;
      if (interactive) button.setAttribute('aria-pressed', String(key === active));
      button.style.left = `${entry.x}px`;
      button.style.top = `${entry.y}px`;
    }
    transform();
  }

  const resize = new ResizeObserver(() => {
    const first = !width || !height;
    const oldWidth = width;
    const oldHeight = height;
    width = stage.clientWidth;
    height = stage.clientHeight;
    if (first) fit();
    else {
      shiftX += (width - oldWidth) / 2;
      shiftY += (height - oldHeight) / 2;
      transform();
    }
  });
  resize.observe(stage);
  stage.addEventListener('pointerdown', event => {
    if (event.button !== 0 || event.target.closest('button')) return;
    drag = [event.clientX - shiftX, event.clientY - shiftY];
    stage.setPointerCapture(event.pointerId);
    stage.classList.add('dragging');
  });
  stage.addEventListener('pointermove', event => {
    if (!drag) return;
    [shiftX, shiftY] = [event.clientX - drag[0], event.clientY - drag[1]];
    transform();
  });
  for (const event of ['pointerup', 'pointercancel', 'lostpointercapture']) stage.addEventListener(event, () => {
    drag = null;
    stage.classList.remove('dragging');
  });
  stage.addEventListener('keydown', event => {
    if (event.target !== stage) return;
    const shifts = {ArrowLeft: [40, 0], ArrowRight: [-40, 0], ArrowUp: [0, 40], ArrowDown: [0, -40]};
    if (shifts[event.key]) {
      shiftX += shifts[event.key][0];
      shiftY += shifts[event.key][1];
      transform();
    } else if (['+', '='].includes(event.key)) zoom(1.25);
    else if (event.key === '-') zoom(.8);
    else return;
    event.preventDefault();
  });
  return {stage, update, fit, zoom,
    center: () => ({x: (width / 2 - shiftX) / scale, y: (height / 2 - shiftY) / scale}),
    dispose() { resize.disconnect(); cancelAnimationFrame(frame); }};
}
