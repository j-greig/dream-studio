// The studio's page. It holds no dreams of its own: it draws what the server says (/events) and asks for things with the same verbs as the command line (/api).
const W = 80, H = 50, $ = s => document.querySelector(s), HIDDEN = 0xffff;
const INKS = ['#000000', '#0000aa', '#00aa00', '#00aaaa', '#aa0000', '#aa00aa', '#aa5500', '#aaaaaa', '#555555', '#5555ff', '#55ff55', '#55ffff', '#ff5555', '#ff55ff', '#ffff55', '#ffffff'];
const RGB = new Uint32Array(INKS.map(h => { const n = parseInt(h.slice(1), 16); return (255 << 24 | (n & 255) << 16 | (n & 0xff00) | n >> 16) >>> 0; }));
let S = null, API = null, atlas = {}, tool = 'brush', colour = 12, size = 1, peek = 0, over = null, drag = null, heads = [], note = null, half = false;
const SIZES = [1.1, 2.6, 4.6, 8], cells = [null], stamps = { eye: [7, 2.5], glasses: [18, 4], nose: [4, 5], mouth: [9, 2.5], grin: [10, 3.5] };

// ---- talking to the studio
const FAR = typeof LINK !== 'undefined';                              // on the website the whole studio runs in the page: web/link.js
const WAITS = { picture: 'looking at the picture', doubt: 'asking the net', monodraw: 'drawing it for Monodraw', save: 'saving', film: 'making the film' };
async function ask(verb, args = {}) {
  const t = WAITS[verb] && setTimeout(() => waiting(WAITS[verb]), 150);
  try {
    if (FAR) return await LINK.ask(verb, args);
    const r = await fetch('/api/' + verb, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(args) }), a = await r.json();
    if (!r.ok) throw Error(a.error);
    return a.ok;
  } catch (e) { say(e.message === 'Failed to fetch' ? 'the studio is not running: dream up' : e.message, true); }
  finally { if (t) { clearTimeout(t); waiting(); } }
}
// A box over the canvas while something is being worked on; with no words it goes away
function waiting(words) {
  clearInterval(waiting.t); $('#wait')?.remove(); if (!words) return;
  const e = T.el('div'), w = 34; e.id = 'wait'; $('#canvas .in').append(e); T.win(e, Math.floor(((half ? 40 : 80) - w) / 2), half ? 10 : 22, w, 5, 'One moment');
  let n = 0; const tick = () => { e.querySelector('.in').innerHTML = ' ' + T.esc(words) + '\n\n ' + [...'░'.repeat(30)].map((c, i) => (i - n + 30) % 30 < 6 ? '█' : c).join(''); n++; }; tick(); waiting.t = setInterval(tick, 90);
}
// A picture from outside: sketched, then dreamt straight away
async function dreamOver(source) { waiting(WAITS.picture); if (await ask('picture', { source }) && !S.live) ask('dream'); }
function say(words, bad) { clearTimeout(say.t); note = { words, bad }; status(); say.t = setTimeout(() => { note = null; status(); }, 6000); }
function unpack(b) {
  const s = atob(b), u = Uint8Array.from(s, c => c.charCodeAt(0));
  return { ch: new Uint16Array(u.buffer.slice(0, 8000)), at: u.subarray(8000) };
}

// ---- letters
function screen() { const c = document.createElement('canvas'); c.width = 640; c.height = 800; const x = c.getContext('2d'), im = x.createImageData(640, 800); return { c, x, im, px: new Uint32Array(im.data.buffer) }; }
function draw(s, ch, at) {
  for (let i = 0; i < 4000; i++) {
    const ink = RGB[at[i] & 15], paper = RGB[at[i] >> 4], g = ch[i] === HIDDEN ? atlas[32] : atlas[ch[i]] || atlas[63];
    let p = (i / W | 0) * 16 * 640 + (i % W) * 8;
    for (let r = 0; r < 16; r++, p += 632) for (let b = 128, q = g[r]; b; b >>= 1) s.px[p++] = q & b ? ink : paper;
  }
  s.x.putImageData(s.im, 0, 0);
}
const big = screen(), small = [], DOT = 0xb7;

// What the canvas shows: a peeked dream, or the taken one with the sketch over it
function view() {
  const ch = new Uint16Array(4000), at = new Uint8Array(4000), p = peek && cells[peek];
  if (p) { ch.set(p.ch); at.set(p.at); draw(big, ch, at); return; }
  const base = cells[0], fine = S.fineCells;
  for (let i = 0; i < 4000; i++) {
    const y = i / W | 0, x = i % W, k = S.sketch[y][x], hole = S.hole[y][x] === '#';
    if (base && !hole) { ch[i] = base.ch[i]; at[i] = base.at[i]; }
    else if (!base && fine && fine.ch[i] !== HIDDEN) { ch[i] = fine.ch[i]; at[i] = fine.at[i]; }
    else if (k !== '.') { ch[i] = base ? 0x2591 : 32; at[i] = parseInt(k, 16) << 4 | (parseInt(k, 16) === 8 ? 7 : 8); }
    else { ch[i] = base ? 0x2592 : DOT; at[i] = 8; }
  }
  for (const w of S.words) [...w.text].forEach((c, j) => { const i = w.y * W + w.x + j; if (w.x + j < W) { ch[i] = c.codePointAt(0); at[i] = w.paper << 4 | w.ink; } });
  const mine = i => { ch[i] = tool === 'wipe' ? 0x2592 : tool === 'keep' ? 0x2591 : 32; at[i] = tool === 'wipe' ? 8 : tool === 'keep' ? 7 : colour << 4 | 8; };
  if (drag) {
    if (drag.cells) drag.cells.forEach(mine);
    if (drag.box) { const [a, b, c, d] = boxed(drag.box); for (let y = b; y < d; y++) for (let x = a; x < c; x++) { const i = y * W + x, ed = (y === b || y === d - 1) ? 1 : (x === a || x === c - 1) ? 2 : 0;
      ch[i] = ed === 1 ? (x === a ? (y === b ? 0x250c : 0x2514) : x === c - 1 ? (y === b ? 0x2510 : 0x2518) : 0x2500) : ed === 2 ? 0x2502 : 32; at[i] = colour << 4 | (light(colour) ? 0 : 15); } }
  } else if (over && !S.busy) {
    if ('brush wipe keep'.includes(tool)) round(over, SIZES[size]).forEach(i => { ch[i] = 0x2592; at[i] = (at[i] & 0xf0) | (tool === 'brush' ? colour : 15); });
    else if (stamps[tool]) { const [w, h] = stamps[tool], z = [.6, 1, 1.5, 2.2][size]; for (let i = 0; i < 4000; i++) { const q = ((i % W - over[0]) / w / z) ** 2 + (((i / W | 0) - over[1]) / h / z) ** 2; if (q <= 1) { ch[i] = 0x2591; at[i] = (at[i] & 0xf0) | 15; } } }
    else { const i = over[1] * W + over[0]; at[i] = 0x0f ^ (at[i] & 0xf0 ? 0 : 0xf0) || 0xf0; }
  }
  draw(big, ch, at);
}
const light = c => c === 7 || c > 8;
function round([x, y], r) { const o = []; for (let v = Math.max(0, y - 9); v < Math.min(H, y + 10); v++) for (let u = Math.max(0, x - 9); u < Math.min(W, x + 10); u++) if (Math.hypot(u - x, 2 * (v - y)) <= r) o.push(v * W + u); return o; }
const boxed = ([a, b, c, d]) => [Math.min(a, c), Math.min(b, d), Math.max(a, c) + 1, Math.max(b, d) + 1];
let want = 0; function redraw() { if (!want) want = requestAnimationFrame(() => { want = 0; if (S) view(); }); }

// ---- the canvas under the hand
function cell(ev) { const r = big.c.getBoundingClientRect(); return [Math.floor((ev.clientX - r.left) / r.width * W), Math.floor((ev.clientY - r.top) / r.height * H)].map((v, i) => Math.max(0, Math.min(i ? H - 1 : W - 1, v))); }
function line([a, b], [c, d]) { const n = Math.max(Math.abs(c - a), Math.abs(d - b), 1), o = []; for (let i = 0; i <= n; i++) o.push([Math.round(a + (c - a) * i / n), Math.round(b + (d - b) * i / n)]); return o; }
function hand(c) {
  c.oncontextmenu = ev => { ev.preventDefault(); const [x, y] = cell(ev), k = S.sketch[y][x]; colour = k !== '.' ? parseInt(k, 16) : cells[peek] ? cells[peek].at[y * W + x] >> 4 : colour; tools(); };
  c.onpointerdown = ev => {
    if (ev.button || !S) return; if (peek) { ask('take', { what: String(peek) }); peek = 0; return lay(); }
    ev.preventDefault(); document.activeElement?.blur(); const p = cell(ev); c.setPointerCapture(ev.pointerId);
    if (stamps[tool]) return void ask('stamp', { kind: tool, x: p[0] + .5, y: p[1] + .5, size: [.6, 1, 1.5, 2.2][size] });
    if (tool === 'words') return write(p);
    drag = tool === 'window' ? { box: [...p, ...p] } : { cells: new Set(round(p, SIZES[size])), last: p }; redraw();
  };
  c.onpointermove = ev => {
    over = cell(ev);
    if (drag?.box && !drag.done) drag.box.splice(2, 2, ...over);
    else if (drag?.cells && !drag.done) { for (const p of line(drag.last, over)) round(p, SIZES[size]).forEach(i => drag.cells.add(i)); drag.last = over; }
    status(); redraw();
  };
  c.onpointerleave = () => { over = null; status(); redraw(); };
  c.onpointercancel = () => { drag = null; redraw(); };
  c.onpointerup = async () => {
    const d = drag; if (!d || d.done) return; d.done = true;
    if (d.box) { const b = boxed(d.box); if (b[2] - b[0] < 3 || b[3] - b[1] < 2) { drag = null; return redraw(); }
      return type(b[0] + 2, b[1], Math.max(8, b[2] - b[0] - 4), 'its name, or just Enter', async t => { await ask('window', { colour, at: b, title: t }); if (drag === d) drag = null; redraw(); }); }
    const xy = [...d.cells].map(i => [i % W, i / W | 0]);
    await ask(tool === 'brush' ? 'paint' : tool, tool === 'brush' ? { colour, cells: xy } : { cells: xy }); if (drag === d) drag = null; redraw();
  };
}
const write = ([x, y]) => type(x, y, W - x, 'words, then Enter', t => t && ask('words', { text: t, x, y, paper: String(colour), ink: light(colour) ? 'black' : 'white' }));
// A line to type on, laid over the canvas at a cell
function type(x, y, w, hint, done) {
  const i = document.createElement('input'), box = $('#canvas .in'), k = half ? .5 : 1; w = half ? 38 : Math.min(Math.max(w, 24), W - Math.min(x, W - 24)); x = half ? 1 : Math.min(x, W - 24);
  Object.assign(i.style, { position: 'absolute', left: x * 8 + 'px', top: Math.floor(y * k) * 16 + 'px', width: w * 8 + 'px' }); i.placeholder = hint; i.maxLength = 78; box.append(i); i.focus();
  let once = false; const end = v => { if (once) return; once = true; i.remove(); done(v); };
  i.onkeydown = ev => { ev.stopPropagation(); if (ev.key === 'Enter') end(i.value); if (ev.key === 'Escape') end(''); }; i.onblur = () => end(i.value);
}

// ---- panels
const pad = (s, n) => (s + ' '.repeat(n)).slice(0, n);
function b(label, act, cls = '') { const e = T.el('button', cls, T.hot(label)); e.onclick = act; return e; }
function row(e, y, x = 0) { e.style.position = 'absolute'; e.style.left = x * 8 + 'px'; e.style.top = y * 16 + 'px'; return e; }
const label = (t, y, x = 0, cls = '') => row(T.el('span', 'row ' + cls, T.esc(t)), y, x);
const wipeDesk = () => ask('clear', { what: S.base && S.sketched ? 'sketch' : 'all' });      // your marks first; then everything
function pick(t) { tool = t; tools(); redraw(); if (peek) { peek = 0; lay(); } }

function tools() {
  if (!S) return;
  const o = $('#tools .in'), out = [], wide = narrow; let y = 0, x = 0, foot = 0;
  const group = (t, items) => { if (wide && y + items.length > 11) { x += 14; y = 0; } out.push(label(t, y++, x)); for (const [l, on, act] of items) { const e = b(' ' + l + ' '.repeat(11 - T.len(T.hot(l))), act, on ? 'on' : ''); out.push(row(e, y++, x)); } y++; foot = Math.max(foot, y); };
  group('Draw', [['~b~rush', 'brush'], ['~w~indow', 'window'], ['~t~ype words', 'words']].map(([l, t]) => [l, tool === t, () => pick(t)]));
  group('Dream again', [['wipe ~x~', 'wipe'], ['~k~eep', 'keep']].map(([l, t]) => [l, tool === t, () => pick(t)]).concat([['do~u~bt', false, () => ask('doubt')]]));
  group('A face', [['~e~ye', 'eye'], ['~g~lasses', 'glasses'], ['~n~ose', 'nose'], ['~m~outh', 'mouth'], ['g~r~in', 'grin']].map(([l, t]) => [l, tool === t, () => pick(t)]).concat([['new ~h~ead', false, () => ask('face')]]));
  if (wide) { x += 14; y = 0; }
  out.push(label('Size  [ ]', y++, x)); ['·', '○', '●', '█'].forEach((g, i) => { const e = b(' ' + g + ' ', () => { size = i; tools(); }, 'sw' + (size === i ? ' on' : '')); e.style.setProperty('--v', size === i ? INKS[15] : INKS[7]); e.style.setProperty('--i', INKS[0]); out.push(row(e, y, x + i * 3)); }); y += 2;
  out.push(label('Colour', y++, x));
  for (let i = 0; i < 16; i++) { const e = b(i === colour ? ' ■ ' : '   ', () => { colour = i; if (!['brush', 'window', 'words'].includes(tool)) tool = 'brush'; tools(); redraw(); }, 'sw'); e.title = API.names[i]; e.setAttribute('aria-label', API.names[i]); e.style.setProperty('--v', INKS[i]); e.style.setProperty('--i', light(i) ? INKS[0] : INKS[15]); out.push(row(e, y + (i >> 2), x + (i & 3) * 3)); }
  y += 4; out.push(label(API.names[colour], y, x)); y += 2;
  if (wide) y = Math.max(y, foot);
  const last = [['~z~ undo', S.undo, () => ask('undo')], ['~y~ redo', S.redo, () => ask('redo')], ['~c~lear', 1, () => wipeDesk()], ['~s~ave', S.base, () => save('canvas')]];
  last.forEach(([l, can, act], i) => { const e = b(' ' + l + ' '.repeat(11 - T.len(T.hot(l))), act); e.disabled = !can; out.push(wide ? row(e, 11 + (i >> 1), (i & 1) * 14) : row(e, y++)); });
  o.replaceChildren(...out);
}

const dials = {}, TABS = ['colours', 'net', 'picture', 'earlier'], looks = {}, thumbs = {}; let hint = '', tab = 'colours';
try { tab = localStorage.tab || tab; } catch { }
const tip = (e, words) => { e.onpointerenter = () => { hint = typeof words === 'function' ? words() : words; status(); }; e.onpointerleave = () => { hint = ''; status(); }; return e; };
// A screen as a small picture, 64 x 80: one flat colour a cell
function thumb() { const c = document.createElement('canvas'); c.width = W; c.height = H; c.className = 'thumb'; return c; }
function stain(c, rows, map) { const x = c.getContext('2d'), im = x.createImageData(W, H), px = new Uint32Array(im.data.buffer); for (let i = 0; i < 4000; i++) { const k = rows[i / W | 0][i % W]; px[i] = k === '.' ? 0xff000000 : RGB[map ? parseInt(map[parseInt(k, 16)], 16) : parseInt(k, 16)]; } x.putImageData(im, 0, 0); }
const show = t => { tab = t; try { localStorage.tab = t; } catch { } dialled(); };
function panel() {                                                 // built once; after that only its words change
  const o = $('#dials .in'), go = b('', () => S.busy ? ask('stop') : ask('dream'), 'big'); go.id = 'go'; o.append(row(go, 0));
  o.append(row(Object.assign(b('', () => ask('live', { on: !S.live })), { id: 'live' }), 0, 26), row(Object.assign(T.el('span', 'row'), { id: 'seed' }), 2, 26));
  const count = d => many(S.offers.length + d);
  o.append(label('dream windows', 3, 1), row(tip(b('[-]', () => count(-1)), 'one dream window less'), 3, 16), row(Object.assign(T.el('span', 'row'), { id: 'count' }), 3, 20), row(tip(b('[+]', () => count(1)), 'one more dream window, up to nine'), 3, 22));
  o.append(row(tip(Object.assign(b('', ev => pickOne(ev, API.ways, k => ask('way', { slot: 0, way: k }))), { id: 'ways' }), 'how the dreams treat what you drew; each window has its own in its title'), 4), row(tip(Object.assign(b('', ev => pickOne(ev, { ...API.nets, each: 'a different one in every window' }, k => ask('net', { net: k }))), { id: 'nets' }), 'which net dreams; each window has its own in its title'), 5));
  let x = 0; for (const t of TABS) { const e = b(` ${t} `, () => show(t)); e.dataset.tab = t; o.append(row(e, 6, x)); x += t.length + 2; }
  const page = {}; for (const t of TABS) { const e = page[t] = row(T.el('div'), 8); e.id = 'p-' + t; Object.assign(e.style, { width: '320px', height: '272px' }); o.append(e); }
  const put = (to, name, y, lo, hi, get, send, words, step, live) => { const tell = n => { v.textContent = step ? (n > 0 ? '+' : n < 0 ? '' : ' ') + n : n.toFixed(2); }, v = T.el('span', 'row'), s = T.slider(24, lo, hi, get, n => { tell(n); live && live(n); }, n => send(n), step);
    page[to].append(label(name, y), row(s, y, 8), row(v, y, 34)); for (const e of [s, v]) tip(e, words); dials[name] = { s, v, get, show: tell }; };
  // colours: looks as little pictures, what is on show as one bar, four dials
  let n = 0; for (const k of [...API.looks, 'own']) { const c = thumb(), e = b('', () => ask('colours', { look: k })); e.className = 'look'; e.append(c); e.setAttribute('aria-label', k); page.colours.append(row(e, 5 * (n / 5 | 0), 8 * (n % 5))); looks[k] = { e, c }; tip(e, () => k === 'own' ? 'the colours you took from a dream' : k); n++; }
  page.colours.append(row(tip(b(' s~u~rprise ', () => ask('colours', { surprise: true })), 'colours nobody chose. Press it again for others'), 10), row(tip(b(' from a dream ', ev => pickOne(ev, Object.fromEntries([...S.offers.map((o, i) => o?.cells ? [String(i + 1), 'the colours of dream ' + (i + 1)] : null).filter(Boolean), ...S.past.slice(-9).reverse().map(n => ['#' + n, 'an earlier one'])]), k => ask('colours', { of: k }))), 'use the colours of a dream you like'), 10, 11), row(tip(b(' reset ', () => ask('colours', { look: 'as it is' })), 'the colours it came with'), 10, 26));
  page.colours.append(row(Object.assign(T.el('div'), { id: 'bar' }), 11));
  let y = 13, busy = false, next = null; const turn = async (k, v) => { if (busy) { next = [k, v]; return; } busy = true; await ask('colours', { [k]: v }); busy = false; if (next) { const [a, c] = next; next = null; turn(a, c); } };
  for (const [k, [lo, hi, words]] of Object.entries(API.turns)) put('colours', k, y++, lo, hi, () => S?.colours?.[k] ?? 0, v => turn(k, v), words, 1, v => turn(k, v));
  y = 0; for (const [k, [lo, hi, , words]] of Object.entries(API.dials)) put('net', k, y++, lo, hi, () => S?.dials[k] ?? lo, v => ask('dial', { name: k, value: v }), words);
  page.picture.append(row(Object.assign(b('', picture), { id: 'pic' }), 0), row(b('  from the clip~b~oard', clip), 1));
  const set = (k, v) => S.picture && ask('picture', { ...S.picture_set, [k]: v });
  put('picture', 'detail', 3, 0, 1, () => S?.picture_set.detail ?? 1, v => set('detail', v), 'the picture: all of it at 1.00, or fewer and bigger pieces');
  put('picture', 'zoom', 4, .5, 4, () => S?.picture_set.zoom ?? 1, v => set('zoom', v), 'the picture: how close');
  put('picture', 'across', 5, -1, 1, () => S?.picture_set.dx ?? 0, v => set('dx', v), 'the picture: left or right');
  put('picture', 'down', 6, -1, 1, () => S?.picture_set.dy ?? 0, v => set('dy', v), 'the picture: up or down');
}
// What is on show, dark to light, as wide as there is of it. Click one to turn it into another colour, or drag it onto one.
function bar() {
  const o = $('#bar'), P = S.colours; if (!P) return o.replaceChildren(label('  draw or paste something to colour', 0));
  if (bar.drag !== undefined) return; const order = [0, 1, 8, 4, 5, 6, 9, 2, 3, 12, 13, 7, 10, 11, 14, 15], on = order.filter(c => P.amounts[c] > .003 || P.pins.includes(c));
  const w = Object.fromEntries(on.map(c => [c, 2 + Math.floor(P.amounts[c] * (40 - 2 * on.length))])); let left = 40 - Object.values(w).reduce((a, v) => a + v, 0); for (const c of [...on].sort((a, d) => P.amounts[d] - P.amounts[a])) if (left > 0) { w[c]++; left--; }
  let x = 0; o.replaceChildren(...on.map(c => { const e = T.el('button', 'sw', (P.pins.includes(c) ? ' ■' : '  ').padEnd(w[c])); e.dataset.c = c; e.style.setProperty('--v', INKS[c]); e.style.setProperty('--i', light(c) ? INKS[0] : INKS[15]); e.style.width = w[c] * 8 + 'px'; row(e, 0, x); x += w[c];
    e.setAttribute('aria-label', API.names[c]); tip(e, `${API.names[c]}, ${Math.round(P.amounts[c] * 100)}%: click to turn it into another colour, or drag it onto one`);
    e.onpointerdown = ev => { bar.drag = c; e.setPointerCapture(ev.pointerId); }; e.onpointercancel = () => { bar.drag = undefined; };
    e.onpointerup = ev => { bar.drag = undefined; const t = document.elementFromPoint(ev.clientX, ev.clientY)?.closest('.sw'), names = API.names; const to = t?.dataset.c ?? (t ? names.indexOf(t.getAttribute('aria-label')) : null);
      if (t && t !== e && names[to] && +to !== c) return ask('colours', { swap: names[c] + '=' + names[to] });
      if (t === e) into(e, c); }; return e; }));
}
function into(e, c) {                                               // the sixteen, to choose what this one becomes
  document.querySelectorAll('.menu').forEach(m => m.remove()); const m = T.el('div', 'menu'), r = e.getBoundingClientRect(), pin = S.colours.pins.includes(c), h = pin ? 7 : 6, [C, R] = T.size(), gone = () => { m.remove(); removeEventListener('pointerdown', off, true); }, off = ev => { if (!m.contains(ev.target)) gone(); };
  m.append(label(('┌ ' + API.names[c] + ' becomes ').padEnd(25, '─') + '┐', 0)); for (let y = 1; y < h - 1; y++) m.append(label('│' + ' '.repeat(24) + '│', y)); m.append(label('└' + '─'.repeat(24) + '┘', h - 1));
  for (let i = 0; i < 16; i++) { const q = T.el('button', 'sw', '      '); q.style.setProperty('--v', INKS[i]); q.style.width = '48px'; q.title = API.names[i]; q.setAttribute('aria-label', API.names[i]); q.onclick = () => { gone(); ask('colours', { swap: API.names[c] + '=' + API.names[i] }); }; m.append(row(q, 1 + (i >> 2), 1 + (i & 3) * 6)); }
  if (pin) m.append(row(b(' let it go again', () => { gone(); ask('colours', { free: API.names[c] }); }), 5, 1));
  T.put(m, Math.min(Math.floor(r.left / 8), C - 26), Math.min(Math.round(r.bottom / 16), R - h - 1), 26, h); document.body.append(m); setTimeout(() => addEventListener('pointerdown', off, true));
}
async function earlier() {                                          // the last fifteen dreams as little pictures
  const o = $('#p-earlier'), all = S.past.slice(-15).reverse(), key = all.join() + S.base_id; if (o.dataset.k === key) return; o.dataset.k = key;
  if (!all.length) return o.replaceChildren(label('  every finished dream is kept here', 0));
  o.replaceChildren(...all.map((n, i) => { const c = thumb(), e = b('', () => {}); e.dataset.n = n; e.onpointerdown = ev => e.setPointerCapture(ev.pointerId); e.onpointerup = ev => { const t = document.elementFromPoint(ev.clientX, ev.clientY)?.closest('[data-n]'); if (t === e) ask('take', { what: '#' + n }); else if (t) ask('cross', { a: '#' + n, b: '#' + t.dataset.n }); }; e.onkeydown = ev => { if (ev.key === 'Enter') ask('take', { what: '#' + n }); }; e.className = 'look' + (n === S.base_id ? ' on' : ''); e.append(c); e.setAttribute('aria-label', 'dream ' + n); tip(e, `dream #${n}: click to go on from it, or drag it onto another to cross the two`);
    if (thumbs[n]) stain(c, thumbs[n]); else ask('papers', { what: '#' + n }).then(r => { if (r) stain(c, thumbs[n] = r); }); return row(e, 5 * (i / 5 | 0), 8 * (i % 5)); }));
}
function dialled() {
  const busy = S.busy, mb = loading.match(/\d+ of \d+ MB/), word = !S.ready ? FAR && LINK.dead ? "THE NETS WON'T WAKE" : mb ? 'FETCHING ' + mb[0].toUpperCase() : 'WAKING THE NETS' : busy ? 'STOP' : cells[0] && !S.sketched ? 'DRIFT' : 'DREAM', l = Math.floor((22 - word.length) / 2);
  const go = $('#go'); go.innerHTML = '┌' + '─'.repeat(22) + '┐\n│' + ' '.repeat(l) + word + ' '.repeat(22 - l - word.length) + '│\n└' + '─'.repeat(22) + '┘'; go.className = 'big' + (busy ? ' busy' : ''); go.disabled = !S.ready;
  $('#live').innerHTML = T.hot((S.live ? '[■]' : '[ ]') + ' ~l~ive'); $('#seed').textContent = 'seed ' + S.seed;
  const one = (all, mixed) => new Set(all).size === 1 ? all[0] : mixed;
  $('#count').textContent = S.offers.length; $('#ways').textContent = '▼ every way: ' + pad(one(S.ways, 'mixed'), 26); $('#nets').textContent = '▼ every net: ' + pad(one(S.nets, 'mixed'), 26);
  for (const d of Object.values(dials)) if (!d.s.dragging()) { d.s.draw(); d.show(d.get()); }
  $('#pic').innerHTML = S.picture ? T.esc(pad('▼ ' + S.picture, 40)) : T.hot('▼ ~p~icture: paste one, drop one, or @name');
  for (const t of TABS) { $('#p-' + t).hidden = t !== tab; $(`[data-tab=${t}]`).className = t === tab ? 'on' : ''; }
  if (tab === 'earlier') earlier();
  if (tab === 'colours') { bar(); for (const [n, l] of Object.entries(looks)) { const m = S.colours?.looks[n]; l.e.classList.toggle('on', S.colours?.look === n); if (m) stain(l.c, S.colours.source, m); l.e.hidden = !m; } }
}
function pickOne(ev, all, act) { const r = ev.currentTarget.getBoundingClientRect(); T.menu(Object.entries(all).map(([k, v]) => [pad(k, 9) + v, '', () => act(k)]), Math.floor(r.left / 8), Math.round(r.bottom / 16)); }

function status() {
  if (!S) return; const C = T.size()[0], at = over ? `${over[0]},${over[1]}` : '';
  const going = S.offers.filter(o => o?.state === 'dreaming'), done = going.length ? going.reduce((a, o) => a + (o.at || 0) / o.of, 0) / going.length : 0;
  const w = note ? note.words : S.busy ? `dreaming  ${'█'.repeat(Math.round(done * 20)).padEnd(20, '░')}  ${Math.round(done * 100)}%   Esc stops it` : hint || loading || (peek ? `dream ${peek}: click to go on from it` : S.said || 'draw a rough face, or press H for a head, then D to dream');
  $('#status').innerHTML = (note?.bad ? '<b style="color:var(--c4)">' : '<b>') + ' ' + T.esc(pad(w, C - 9)) + '</b>' + at.padStart(6) + ' ';
}
function offers() {
  for (let i = 1; i <= S.offers.length; i++) {
    const o = S.offers[i - 1], e = $('#o' + i), p = P['o' + i]; if (!p) continue;
    const n = o?.of ? Math.min(12, Math.round((o.at || 0) / o.of * 12)) : 0;
    const tiny = SCALE['o' + i] === .25, acts = '<button data-a="more">[more]</button><button data-a="mono">[mono]</button><button data-a="save">[save]</button>';
    T.win(e, ...p, `<button data-a="shut" aria-label="close window ${i}">[■]</button> <b class="key">${i}</b> <button data-a="how">${(S.ways[i - 1] + (S.nets[i - 1] === 'desks' ? '' : ' ' + S.nets[i - 1])).slice(0, tiny ? 11 : 16)}▼</button>`, { double: peek === i, grip: !narrow, right: o?.state === 'done' && !tiny ? acts : '',
      low: tiny && o?.state === 'done' ? acts : tiny && o?.state === 'dreaming' && o.on ? ' dreaming ' + '█'.repeat(n * 8 / 12 | 0) + '░'.repeat(8 - (n * 8 / 12 | 0)) : !o ? '' : o.state === 'dreaming' && !o.on ? ' waiting its turn ' : o.state === 'dreaming' && !o.at ? ' starting ' + '░'.repeat(12) + ' ' : o.state === 'dreaming' ? ' dreaming ' + '█'.repeat(n) + '░'.repeat(12 - n) + ' ' : o.state === 'done' ? ` #${o.n} ${o.draft ? 'draft ' : ''}` : T.esc(` ${o.state} ${o.why || ''} `).slice(0, 36) });
    e.classList.toggle('hot', peek === i);
  }
  const t = peek ? `dream ${peek}` : cells[0] ? (S.base_id ? `#${S.base_id}` : 'a dream') + (S.sketched ? ' and your marks' : '') : 'your sketch';
  T.win($('#canvas'), ...P.canvas, t, { double: true, grip: !narrow }); $('#canvas').classList.toggle('peek', !!peek);
}

// ---- where things go. P: each window as [x, y, w, h]. SCALE: how large a screen is shown in it. place: what a hand has moved, kept in this browser.
const FIT = { 1: [82, 52], .5: [42, 27], .25: [22, 15] }, SCREENS = ['canvas'], ALL = ['tools', 'canvas', 'dials'], offerIds = () => ALL.filter(id => id[0] === 'o');
let P = {}, SCALE = {}, narrow = false, place = {};
try { place = JSON.parse(localStorage.desk || '{}'); } catch { }
function keepPlace() { try { localStorage.desk = JSON.stringify(place); } catch { } }
const hit = (a, q) => a[0] < q[0] + q[2] && q[0] < a[0] + a[2] && a[1] < q[1] + q[3] && q[1] < a[1] + a[3];
// The first empty place for a w x h window beside what is there: highest, then leftmost. low: the desk's last row.
function gap(taken, w, h, C, low) {
  const xs = [...new Set([0, ...taken.map(q => q[0] + q[2]), ...taken.map(q => q[0])])].sort((a, d) => a - d), ys = [...new Set([1, ...taken.map(q => q[1] + q[3])])].sort((a, d) => a - d);
  for (const y of ys) if (y + h <= low) for (const x of xs) if (x + w <= C && !taken.some(q => hit([x, y, w, h], q))) return [x, y];
}
function plan(C, R) {                                              // the desk before anybody moved anything: every dream in sight, as large as that allows
  const ids = offerIds(), n = ids.length, k = (c, d) => ({ canvas: c, ...Object.fromEntries(ids.map(q => [q, d])) });
  if (C < 98) { const m = Math.max(1, Math.floor(C / 42)), p = { canvas: [0, 1], tools: [0, 28, 42, 15] }; ['dials', ...ids].forEach((q, i) => { p[q] = [i % m * 42, 43 + Math.floor(i / m) * 27]; }); return [p, k(.5, .5)]; }
  const make = (big, d, low, first) => { const p = { tools: [0, 1, 14, big === 1 ? 52 : 42], canvas: [14, 1] }, t = [p.tools, [14, 1, ...FIT[big]]], put = (id, w, h) => { const g = gap(t, w, h, C, low); if (!g) return; p[id] = g; t.push([...g, w, h]); return true; };
    if (first && !put('dials', 42, 27)) return; for (const id of ids) if (!put(id, ...FIT[d])) return; if (!first && !put('dials', 42, 27)) return;
    const over = Math.max(0, Math.floor((C - Math.max(...t.map(q => q[0] + q[2]))) / 2)); for (const q of Object.values(p)) q[0] += over; return [p, k(big, d)]; };
  // a large canvas while the dreams fit beside it (it may run a little below the screen), then a half one
  for (const [big, d, low] of [[1, .5, Math.max(R, 53)], [1, .25, R], [.5, .5, R], [.5, .25, R], [.5, .25, 999]]) { const all = big === 1 && low < 53 ? 53 : low, seen = [make(big, d, all, low === 999), make(big, d, all, true)].find(g => g && (all <= R || Object.entries(g[0]).every(([q, v]) => q === 'tools' || q === 'canvas' || v[1] + (q === 'dials' ? 27 : FIT[d][1]) <= R) || low === 999)); if (seen) return seen; }
}
function lay() {
  if (!S) return; const [C, R] = T.size(), [p, k] = plan(C, R); narrow = C < 98; P = {}; SCALE = {};
  for (const id of ALL) {
    const at = narrow ? {} : place[id] || {}, z = SCALE[id] = at.k || k[id], [w, h] = z ? FIT[z] : p[id].length > 2 ? p[id].slice(2) : FIT[.5];
    P[id] = [Math.max(0, Math.min(C - w, at.x ?? p[id][0])), at.y ?? p[id][1], w, h]; $('#' + id).style.zIndex = id === 'dials' ? 40 : at.z || 0;
  }
  half = SCALE.canvas === .5; $('#canvas').classList.toggle('half', half);
  SCREENS.forEach((id, i) => { const c = i ? small[+id[1] - 1].c : big.c, z = SCALE[id]; c.style.width = 640 * z + 'px'; c.style.height = Math.ceil(50 * z) * 16 + 'px'; });
  const rows = Math.max(R - 1, ...ALL.map(id => P[id][1] + P[id][3])); $('#desk').style.height = rows * 16 + 16 + 'px'; $('#desk').style.width = C * 8 + 'px';
  $('#wall').textContent = Array.from({ length: rows + 1 }, () => '░'.repeat(C)).join('\n');
  T.win($('#tools'), ...P.tools, 'Tools', { double: false }); T.win($('#dials'), ...P.dials, 'Dials', { double: false }); offers(); tools(); dialled(); menubar(); status(); redraw();
}
const set = (id, d) => { if (narrow) return; place[id] = { ...place[id], ...d }; lay(); };
function holds(id) {
  T.hold($('#' + id), {
    front: () => { const top = Math.max(1, ...ALL.filter(q => q !== 'dials').map(q => +$('#' + q).style.zIndex)); if (!narrow && id !== 'dials' && +$('#' + id).style.zIndex < top) { [...ALL].sort((a, b) => $('#' + a).style.zIndex - $('#' + b).style.zIndex).filter(q => q !== id).concat(id).forEach((q, i) => { place[q] = { ...place[q], z: i + 1 }; $('#' + q).style.zIndex = i + 1; }); keepPlace(); } },
    move: (x, y) => set(id, { x: Math.max(0, Math.min(T.size()[0] - P[id][2], x)), y: Math.max(1, Math.min(110, y)) }),
    size: (id === 'canvas' || id[0] === 'o') && (w => { const k = [1, .5, .25].filter(k => id !== 'canvas' || k > .25).sort((a, b) => Math.abs(FIT[a][0] - w) - Math.abs(FIT[b][0] - w))[0]; if (k !== SCALE[id]) set(id, { x: P[id][0], y: P[id][1], k }); }),
    done: keepPlace });
}
// As many dream windows as there are dreams. One that arrives on a desk somebody has arranged takes the first empty place.
function windows(n) {
  while (small.length < n) { const i = small.length, id = 'o' + (i + 1), e = T.el('section', 'offer'), s = screen(); e.id = id; $('#dials').before(e); T.win(e, 0, 0, 10, 4, ''); small.push(s); cells[i + 1] = null; blank(s); e.querySelector('.in').append(s.c);
    s.c.onpointerenter = () => { if (cells[i + 1] && !drag) { peek = i + 1; offers(); status(); redraw(); } }; s.c.onpointerleave = () => { if (peek === i + 1) { peek = 0; offers(); status(); redraw(); } };
    s.c.onclick = () => { if (S.offers[i]?.cells) { ask('take', { what: String(i + 1) }); peek = 0; } };
    e.addEventListener('click', ev => { const t = ev.target.closest('[data-a]'), a = t?.dataset.a; if (a === 'more') ask('more', { slot: i + 1 }); if (a === 'save') save(i + 1); if (a === 'mono') mono(i + 1); if (a === 'shut') shut(i + 1); if (a === 'how') how(t, i + 1); });
    holds(id); }
  const had = offerIds().length; if (n === had) return;
  for (const id of offerIds()) $('#' + id).hidden = +id[1] > n;
  const mine = Array.from({ length: n }, (_, i) => 'o' + (i + 1)); ALL.splice(2, ALL.length - 3, ...mine); SCREENS.splice(1, 9, ...mine); mine.forEach(id => { $('#' + id).hidden = false; });
  for (const id of Object.keys(place)) if (id[0] === 'o' && +id[1] > n) delete place[id];
  if (had && n > had && !narrow && Object.values(place).some(q => q.x !== undefined)) { const [C, R] = T.size(), k = SCALE['o' + had] || .5, t = Object.values(P).slice();
    for (const id of ALL) if (P[id]) place[id] = { ...place[id], x: P[id][0], y: P[id][1], ...(SCALE[id] ? { k: SCALE[id] } : {}) };
    for (let i = had + 1; i <= n; i++) { let g, z; for (z of [k, .25]) if (g = gap(t, ...FIT[z], C, R)) break; g = g || [2 * i, 2 * i]; place['o' + i] = { x: g[0], y: g[1], k: z, z: 30 }; t.push([...g, ...FIT[z]]); } keepPlace(); }
  return true;
}
// So many windows; the new ones dream at once when the others have
async function many(n) { const had = S.offers.length, go = S.offers.some(Boolean); n = Math.max(1, Math.min(9, n)); if (n === had) return say(n === 9 ? 'nine is the most' : 'the last dream window stays'); await ask('panels', { count: n }); if (go) for (let i = had + 1; i <= n; i++) await ask('dream', { slot: i }); }
function shut(i) { const n = S.offers.length; if (n < 2) return say('the last dream window stays'); for (let j = i; j < n; j++) { if (place['o' + (j + 1)]) place['o' + j] = place['o' + (j + 1)]; else delete place['o' + j]; } keepPlace(); peek = 0; ask('panels', { close: i }); }
function how(e, i) { const r = e.getBoundingClientRect(), is = (v, k) => v === k ? '■ ' : '  '; T.menu([['Dream only this ~o~ne', '', () => ask('dream', { slot: i })], ...(cells[i] ? [['~F~ilm of it forming', '', () => film(i)], ['~C~ross it with another', '', () => crossing(i)]] : []), null, ...Object.entries(API.ways).map(([k, v]) => [is(S.ways[i - 1], k) + pad(k, 9) + v, '', () => ask('way', { slot: i, way: k })]), null, ...Object.entries(API.nets).map(([k, v]) => [is(S.nets[i - 1], k) + pad(k, 9) + v, '', () => ask('net', { slot: i, net: k })])], Math.floor(r.left / 8), Math.round(r.bottom / 16)); }
function crossing(a) { const at = P['o' + a] || [30, 2], done = S.offers.map((o, i) => o?.cells ? i + 1 : 0).filter(i => i && i !== a), go = b => ask('cross', { a: String(a), b: String(b) }); if (!done.length && !S.base_id) return say('there is nothing to cross it with yet'); T.menu([...(S.base ? [['with the ~c~anvas', '', () => go('canvas')]] : []), ...done.map(i => [`with dream ~${i}~`, '', () => go(i)])], at[0] + 2, at[1] + 1); }
const tidy = () => { place = {}; keepPlace(); lay(); }, grow = k => { for (const id of offerIds()) place[id] = { ...place[id], k }; keepPlace(); lay(); };
const MENU = { File: () => [['~N~ew, all clear', '', () => ask('clear')], ['~O~pen a saved dream', 'O', openSaved], ['~S~ave the canvas as a PNG', 'S', () => save('canvas')], ['Canvas to ~M~onodraw', '', () => mono('canvas')], ['Cop~y~ the canvas as a picture', '', copy], null, ['~P~icture to dream over', 'P', picture], ['Paste a picture from the clip~b~oard', '', clip], ['Take one with the c~a~mera', 'A', camera], null, ['Every dream as one PNG', '', () => save('all')]],
  Edit: () => [['~U~ndo', 'Z', () => ask('undo')], ['~R~edo', 'Y', () => ask('redo')], null, ['Clear the ~s~ketch only', 'C', () => ask('clear', { what: 'sketch' })]],
  Heads: () => [['somebody ~n~ew', 'H', () => ask('face')], null, ...heads.map(h => [h, '', () => ask('face', { name: h })])],
  Net: () => [['~D~ream', 'D', () => ask('dream')], ['~S~top', 'Esc', () => ask('stop')], ['~L~ive', 'L', () => ask('live', { on: !S.live })], ['One way, a different ~n~et in each', '', compare], ['What does the net do~u~bt?', 'U', () => ask('doubt')], ...S.offers.map((o, i) => o?.cells && [`More like ~${i + 1}~`, '', () => ask('more', { slot: i + 1 })]).filter(Boolean)],
  View: () => [['~O~ne more dream window', '+', () => many(S.offers.length + 1)], ['One ~l~ess', '-', () => many(S.offers.length - 1)], null, ...[3, 4, 6, 9].map(n => [`~${n}~ dream windows`, '', () => many(n)]), null, ['~T~idy up the windows', '', tidy], ['~B~igger dreams', '', () => grow(.5)], ['~S~maller dreams', '', () => grow(.25)], null, ['Drag a title to move, a corner to size', '', () => { }]],
  Colour: () => [['S~u~rprise', 'V', () => ask('colours', { surprise: true })], ['As it ~w~as', '', () => ask('colours', { look: 'as it is' })], null, ...API.looks.slice(1).map(k => [k, '', () => ask('colours', { look: k })])],
  Help: () => [['~K~eys', '?', keys], ...(FAR ? [] : [['~D~rive it from a shell', '', shell]]), ['~A~bout', '', about]] };
function menubar() {
  const m = $('#menu'), C = T.size()[0]; m.replaceChildren(T.el('b', '', ' ')); let x = 1;
  for (const k of ['File', 'Edit', 'Heads', 'Colour', 'Net', 'View', 'Help']) { const e = b(` ~${k[0]}~${k.slice(1)} `, () => T.menu(MENU[k](), at, 1)), at = x; m.append(e); x += k.length + 2; }
  const f = C > 70 ? 'Dream Studio  ༼つ◕‿◕‿⚆༽つ ' : ''; if (f) { const n = [...f].length + 2; m.append(T.el('b', '', ' '.repeat(C - x - n) + f)); }
}
async function save(what) { const p = await ask('save', { what: String(what), show: !FAR }); if (p) say('saved a PNG: ' + p); }
async function film(i) { const p = await ask('film', { what: String(i), show: !FAR }); if (p) say('saved a film: ' + p); }
// The camera, already in the sixteen colours; Space or a click takes it
async function camera() {
  if (document.querySelector('.over')) return; let cam; try { cam = await navigator.mediaDevices.getUserMedia({ video: { width: 1280, height: 720, facingMode: 'user' } }); } catch (e) { return say('no camera: ' + (e.name === 'NotAllowedError' ? 'the browser was told not to' : e.message), true); }
  const v = document.createElement('video'); v.muted = true; v.playsInline = true; v.style.cssText = 'position:fixed;left:0;top:0;width:2px;height:2px;opacity:.01;pointer-events:none'; document.body.append(v); v.srcObject = cam;      // on the page, or an iPhone never fills it
  try { await v.play(); } catch (e) { cam.getTracks().forEach(t => t.stop()); v.remove(); return say('the camera would not start: ' + e.message, true); }
  const c = document.createElement('canvas'), x = c.getContext('2d', { willReadFrequently: true }); c.width = 160; c.height = 100; Object.assign(c.style, { width: '320px', height: '400px', display: 'block', imageRendering: 'pixelated', cursor: 'pointer' });
  const crop = (x, w, h) => { const vw = v.videoWidth, vh = v.videoHeight, k = Math.min(vw, vh * .8); x.save(); x.translate(w, 0); x.scale(-1, 1); x.drawImage(v, (vw - k) / 2, (vh - k / .8) / 2, k, k / .8, 0, 0, w, h); x.restore(); };
  const near = new Uint8Array(4096), rgb = INKS.map(h => [1, 3, 5].map(i => parseInt(h.slice(i, i + 2), 16))); for (let i = 0; i < 4096; i++) { const p = [i >> 8, i >> 4 & 15, i & 15].map(v => v * 17), m = (p[0] + p[1] + p[2]) / 3; let best = 1e9; rgb.forEach((q, n) => { const d = q.reduce((a, v, j) => a + (v - Math.max(0, Math.min(255, m + (p[j] - m) * 1.7))) ** 2 * [3, 4, 2][j], 0); if (d < best) { best = d; near[i] = n; } }); }
  let on = true; const tick = () => { if (!on) return; crop(x, 160, 100); const im = x.getImageData(0, 0, 160, 100), a = im.data, px = new Uint32Array(a.buffer), map = S.colours && S.colours.look !== 'as it is' ? S.colours.looks[S.colours.look] : null;
    for (let i = 0; i < 16000; i++) { const n = near[(a[i * 4] >> 4) << 8 | (a[i * 4 + 1] >> 4) << 4 | a[i * 4 + 2] >> 4]; px[i] = RGB[map ? parseInt(map[n], 16) : n]; } x.putImageData(im, 0, 0); requestAnimationFrame(tick); };
  let close; const stop = () => { on = false; cam.getTracks().forEach(t => t.stop()); v.remove(); removeEventListener('keydown', key, true); }, take = () => { if (!on) return; const f = document.createElement('canvas'); f.width = 800; f.height = 1000; crop(f.getContext('2d'), 800, 1000); stop(); close(); dreamOver(f.toDataURL('image/jpeg', .92)); };
  const key = ev => { if (ev.key === ' ' || ev.key === 'Enter') { ev.preventDefault(); ev.stopPropagation(); take(); } else if (ev.key === 'Escape') stop(); };
  addEventListener('keydown', key, true); close = T.dialog('The camera', 42, 29, o => { o.append(c, row(b(FAR && LINK.phone ? '    take it      ' : '  Space  take it  ', take), 26, 11)); }); c.onclick = take;
  new MutationObserver((_, m) => { if (!c.isConnected) { stop(); m.disconnect(); } }).observe(document.body, { childList: true }); tick();
}
async function compare() { await ask('way', { slot: 0, way: 'close' }); await ask('net', { net: 'each' }); ask('dream'); }
async function mono(what) { const p = await ask('monodraw', { what: String(what), show: !FAR }); if (p) say('drawn for Monodraw: ' + p); }
async function copy() { try { const c = document.createElement('canvas'); c.width = 1280; c.height = 1600; const x = c.getContext('2d'); x.imageSmoothingEnabled = false; x.drawImage(big.c, 0, 0, 1280, 1600);
  await navigator.clipboard.write([new ClipboardItem({ 'image/png': new Promise(r => c.toBlob(r, 'image/png')) })]); say('copied: paste it anywhere'); } catch (e) { say('the browser would not copy it: ' + e.message, true); } }
async function openSaved() { const all = await ask('saved'); if (!all) return; if (!all.length) return say('nothing saved yet');
  T.dialog('Open a saved dream', 60, Math.min(24, all.length + 4), (o, close) => all.slice(0, 20).forEach((n, i) => o.append(row(b(' ' + pad(n, 57), () => { close(); ask('open', { file: n }); }), i + 1)))); }
async function clip() { try { for (const i of await navigator.clipboard.read()) { const k = i.types.find(t => t.startsWith('image/')); if (k) return void bring(await i.getType(k)); if (i.types.includes('text/plain')) { const t = (await (await i.getType('text/plain')).text()).trim(); if (/^(https?:\/\/|@\w)\S*$/.test(t)) return void dreamOver(t); } }
  say('no picture on the clipboard: copy one first', true); } catch (e) { say('the browser kept the clipboard shut: press Cmd V instead', true); } }
function picture() { T.dialog('A picture to dream over', 62, 10, (o, close) => { const i = T.el('input'); i.style.width = '464px'; i.placeholder = 'https://...  or @name  or a file on this computer'; const go = () => { if (i.value.trim()) { const v = i.value.trim(); close(); dreamOver(v); } };
  i.onkeydown = ev => { ev.stopPropagation(); if (ev.key === 'Enter') go(); if (ev.key === 'Escape') close(); };
  o.append(label('Cmd V pastes a copied picture. Or drop one on the page, or:', 1, 1), row(i, 3, 1), row(T.push('Dream over it', go), 5, 1), row(T.push('Clipboard', () => { close(); clip(); }), 5, 20), row(T.push('Choose a file', () => { close(); $('#file').click(); }), 5, 35)); i.focus(); }); }
const lines = (title, w, ls) => T.dialog(title, w, ls.length + 4, o => ls.forEach((l, i) => o.append(label(l, i + 1, 1))));
function keys() { lines('Keys', 72, ['D        dream what you drew', '1 to 9   hold to see that dream large, Enter while held takes it', '+ -      one more dream window, one less', 'click    a dream takes it onto the canvas, to draw on again', '', 'B W T    brush, window (drag a box), type words', 'X K      wipe for the net to dream again, keep as it is',
  'E G N M R   eye, glasses, nose, mouth, grin', 'H        a new head      U   mark what the net doubts', '[ ]      smaller, bigger      right click   pick up a colour', 'V        surprise me with other colours', 'A        take a picture with the camera', 'drag     one earlier dream onto another crosses the two', 'Z Y C S  undo, redo, clear, save', 'L        live: quick drafts while you draw', 'Esc      stop', 'mouse    drag a window by its title, size it by its corner']); }
function about() { lines('About', 72, ['Dream Studio, by James Greig and Wib&Wob.', '', 'Four small neural nets learned from screens of our own films and', 'drawings. Some of those screens hold ASCII art by others, among', 'them Joan Stark (jgs), so a dream can hold a piece of theirs.', '', ...(FAR ? ['The nets run in your browser. Your pictures and your desk stay in it;', 'no server gets them. @name asks unavatar.io for an X picture.'] : ['The nets run on this computer.']), '', 'Letters: GNU Unifont. The code is AGPL 3.0, at', 'github.com/j-greig/dream-studio']); }
function shell() { lines('Drive it from a shell', 66, ['Whatever the page does, the command line does, on this same desk:', '', 'dream help                     every verb', 'dream face archivist', 'dream stamp eye 30 20', 'dream paint pink 10,5,40,20 --shape oval', 'dream picture @name', 'dream colours --look asleep --hue 1 --swap black=pink', 'dream panels 6', 'dream dream --wait', 'dream look all --out all.png', '', 'dream mcp                      the same verbs as MCP tools']); }

// ---- pictures from outside
async function bring(blob) { waiting(WAITS.picture); try { const im = await createImageBitmap(blob), k = Math.min(1, 1000 / Math.max(im.width, im.height)), c = document.createElement('canvas'); c.width = im.width * k; c.height = im.height * k;
  const x = c.getContext('2d'); x.fillStyle = '#fff'; x.fillRect(0, 0, c.width, c.height); x.drawImage(im, 0, 0, c.width, c.height); await dreamOver(c.toDataURL('image/png')); } catch (e) { waiting(); say('that is not a picture I can read', true); } }
$('#file').onchange = ev => { if (ev.target.files[0]) bring(ev.target.files[0]); ev.target.value = ''; };
addEventListener('paste', ev => { const f = [...ev.clipboardData.files].find(f => f.type.startsWith('image/')); if (ev.target.matches?.('input')) { if (!f) return; ev.preventDefault(); document.querySelector('.over')?.remove(); } const t = ev.clipboardData.getData('text').trim(); if (f) bring(f); else if (/^(https?:\/\/|@\w)\S*$/.test(t)) dreamOver(t); });
addEventListener('dragover', ev => ev.preventDefault());
addEventListener('drop', ev => { ev.preventDefault(); const f = ev.dataTransfer.files[0], t = ev.dataTransfer.getData('text/uri-list').split('\n')[0]; if (f) bring(f); else if (t) dreamOver(t); });

// ---- keys
const KEYS = { d: () => S.busy || ask('dream'), b: () => pick('brush'), w: () => pick('window'), t: () => pick('words'), x: () => pick('wipe'), k: () => pick('keep'), u: () => ask('doubt'), e: () => pick('eye'), g: () => pick('glasses'), n: () => pick('nose'), m: () => pick('mouth'), r: () => pick('grin'),
  h: () => ask('face'), v: () => ask('colours', { surprise: true }), z: () => ask('undo'), y: () => ask('redo'), c: () => wipeDesk(), s: () => save('canvas'), l: () => ask('live', { on: !S.live }), p: picture, a: camera, o: () => openSaved(), '?': keys,
  '+': () => many(S.offers.length + 1), '=': () => many(S.offers.length + 1), '-': () => many(S.offers.length - 1), '[': () => { size = Math.max(0, size - 1); tools(); redraw(); }, ']': () => { size = Math.min(3, size + 1); tools(); redraw(); }, Escape: () => S.busy && ask('stop') };
addEventListener('keydown', ev => {
  if (!S || ev.target.matches?.('input') || document.querySelector('.over,.menu')) return;
  if ((ev.metaKey || ev.ctrlKey) && ev.key.toLowerCase() === 'z') { ev.preventDefault(); return void ask(ev.shiftKey ? 'redo' : 'undo'); }
  if (ev.metaKey || ev.ctrlKey || ev.altKey) return;
  if (/^[1-9]$/.test(ev.key)) { if (cells[ev.key] && peek !== +ev.key) { peek = +ev.key; offers(); status(); redraw(); } return; }
  if (ev.key === 'Enter' && peek) { ev.preventDefault(); ask('take', { what: String(peek) }); peek = 0; offers(); return; }
  const f = KEYS[ev.key.length === 1 ? ev.key.toLowerCase() : ev.key]; if (f && !ev.repeat) { ev.preventDefault(); f(); }
});
addEventListener('keyup', ev => { if (peek === +ev.key) { peek = 0; offers(); status(); redraw(); } });
addEventListener('blur', () => { if (peek) { peek = 0; if (S) { offers(); redraw(); } } });
addEventListener('resize', lay);

// ---- start
let loading = '';
// On the website: what is being fetched, in a box until there is a desk, then in the bar at the bottom
function booting() {
  const o = T.el('div'), w = Math.min(50, T.size()[0] - 2); let n = 0, bad = ''; o.id = 'boot'; document.body.append(o); T.win(o, Math.max(0, Math.floor((T.size()[0] - w) / 2)), 8, w, 9, 'Dream Studio');
  const tick = () => { if (S && !bad) { clearInterval(t); return o.remove(); } o.querySelector('.in').textContent = bad ? '\n ' + bad.match(new RegExp(`.{1,${w - 4}}( |$)`, 'g')).join('\n ') : '\n ' + (loading || 'one moment') + '\n\n ' + [...'░'.repeat(w - 4)].map((c, i) => (i - n + w * 9) % (w - 4) < 8 ? '█' : c).join('') + '\n\n It all runs in your browser.\n The first visit fetches ' + (LINK.phone ? 25 : 65) + ' MB.'; n++; }, t = setInterval(tick, 90); tick();
  LINK.note = words => { loading = words; if (S) { status(); if (!S.ready) dialled(); } };
  LINK.broken = words => { LINK.dead = true; if (S) { loading = words; say(words, true); return dialled(); } bad = 'It did not start: ' + words; };
}
const blank = s => draw(s, new Uint16Array(4000).fill(DOT), new Uint8Array(4000).fill(0x18));
function heard(d) {
  if (d.kind === 'place') { if (S && !narrow) { place[d.id] = { ...place[d.id], x: d.x, y: Math.max(1, d.y), ...(d.k ? { k: d.k } : {}) }; keepPlace(); lay(); } return; }
  if (d.kind === 'view') { if (!S) return; if (d.what === 'tidy') tidy(); else if (d.what === 'bigger') grow(.5); else if (d.what === 'smaller') grow(.25); else if (TABS.includes(d.what)) show(d.what); else { peek = +d.what || 0; offers(); status(); redraw(); } return; }
  if (d.kind === 'step') { const o = S?.offers[d.slot]; if (!o || o.n !== d.n) return; o.at = d.at; cells[d.slot + 1] = unpack(d.cells); draw(small[d.slot], cells[d.slot + 1].ch, cells[d.slot + 1].at); offers(); status(); if (peek === d.slot + 1) redraw(); return; }
  const first = !S; if (S && S.build !== d.build) return location.reload(); S = d; cells[0] = d.base ? unpack(d.base) : null; S.fineCells = d.fine ? unpack(d.fine) : null; S.busy = d.offers.some(o => o?.state === 'dreaming'); S.sketched = d.windows.length || d.words.length || d.hole.some(r => r.includes('#')) || d.sketch.some(r => /[^.]/.test(r));
  const moved = windows(d.offers.length); if (peek > d.offers.length) peek = 0;
  d.offers.forEach((o, i) => { if (!o || o.state === 'dreaming' && !o.at && !o.draft) { cells[i + 1] = null; blank(small[i]); if (peek === i + 1) peek = 0; } if (o?.cells) { cells[i + 1] = unpack(o.cells); draw(small[i], cells[i + 1].ch, cells[i + 1].at); } });
  if (first || moved) lay(); else { offers(); tools(); dialled(); status(); redraw(); }
}
(async () => {
  if (FAR) booting();
  const [a, raw] = await Promise.all([FAR ? LINK.about() : fetch('/api').then(r => r.json()), fetch('atlas.json').then(r => r.json()), document.fonts.load('16px Cells')]);
  API = a; heads = a.heads; for (const [k, v] of Object.entries(raw)) atlas[k] = Uint8Array.from(v.match(/../g), h => parseInt(h, 16));
  for (const id of ALL) T.win($('#' + id), 0, 0, 10, 4, '');
  $('#canvas .in').append(big.c); hand(big.c);
  ALL.forEach(holds); panel();
  if (FAR) return LINK.start(heard);
  const ear = new EventSource('/events'); ear.onmessage = ev => heard(JSON.parse(ev.data)); ear.onerror = () => S && say('lost the studio; waiting for it to come back', true);
})();
