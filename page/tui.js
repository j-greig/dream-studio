// A page that is a text screen. Positions and sizes are in cells (8 x 16 px). See tui.css.
const T = {
  CW: 8, CH: 16,
  el(tag, cls, html) { const e = document.createElement(tag); if (cls) e.className = cls; if (html !== undefined) e.innerHTML = html; return e; },
  esc(s) { return String(s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c])); },
  put(e, x, y, w, h) { Object.assign(e.style, { left: x * 8 + 'px', top: y * 16 + 'px', width: w * 8 + 'px', height: h * 16 + 'px' }); return e; },
  size() { return [Math.floor(document.documentElement.clientWidth / 8), Math.floor(innerHeight / 16)]; },

  // [html] with ~k~ round a hot letter: "~D~ream"
  hot(s) { return T.esc(s).replace(/~(.)~/g, '<b class="key">$1</b>'); },
  len(html) { const d = T.el('i'); d.innerHTML = html; return [...d.textContent].length; },

  // A frame in box characters. title: html. right: html set into the top line at its right end. low: the same in the bottom line.
  frame(w, h, title = '', { double = true, right = '', low = '', grip = false, joinTop = false, joinLow = false } = {}) {
    const [a, b, c, d, z, v] = double ? '╔╗╚╝═║' : '┌┐└┘─│', n = k => z.repeat(Math.max(0, k));
    const [j, k] = double ? '╠╣' : '├┤';
    const t = title ? `<span class="t"> ${title} </span>` : '', r = right ? right + z : '';
    const top = (joinTop ? j : a) + z + t + n(w - 3 - T.len(t) - T.len(r)) + r + (joinTop ? k : b);
    const mid = v + ' '.repeat(w - 2) + v + '\n';
    const l = low ? z + low : '';
    return top + '\n' + mid.repeat(h - 2) + (joinLow ? j : c) + l + (grip ? n(w - 3 - T.len(l)) + '─┘' : n(w - 2 - T.len(l)) + (joinLow ? k : d));      // a single corner: it can be sized
  },
  // Lay a window: its frame is redrawn, what is inside it stays.
  win(e, x, y, w, h, title, how) {
    if (!e.querySelector(':scope > .fr')) { e.classList.add('win'); e.prepend(T.el('div', 'fr')); if (!e.querySelector(':scope > .in')) e.append(T.el('div', 'in')); }
    T.put(e, x, y, w, h);
    const f = T.frame(w, h, title, how), fr = e.querySelector(':scope > .fr');
    if (fr.dataset.f !== f) { fr.innerHTML = f; fr.dataset.f = f; }
    return e;
  },

  // Let a window be held: by its top line to move it, by its lower right corner to size it. move(x, y) and size(w, h) get cells, front() a press anywhere.
  hold(e, { move, size, front, done = () => {} }) {
    const spot = ev => { const r = e.getBoundingClientRect(), x = Math.floor((ev.clientX - r.left) / 8), y = Math.floor((ev.clientY - r.top) / 16), w = Math.round(r.width / 8), h = Math.round(r.height / 16);
      return ev.target !== e ? '' : y === 0 && move ? 'move' : size && y === h - 1 && x >= w - 3 ? 'size' : ''; };
    let from = null;
    e.addEventListener('pointerdown', ev => { front && front(); const how = !ev.button && spot(ev); if (!how) return; ev.preventDefault(); e.setPointerCapture(ev.pointerId);
      const s = e.style; from = { how, X: ev.pageX, Y: ev.pageY, a: parseInt(how === 'move' ? s.left : s.width) / 8, b: parseInt(how === 'move' ? s.top : s.height) / 16 }; });
    e.addEventListener('pointermove', ev => { if (!from) { const h = spot(ev); e.style.cursor = h === 'move' ? 'grab' : h ? 'nwse-resize' : ''; return; }
      e.style.cursor = from.how === 'move' ? 'grabbing' : 'nwse-resize'; (from.how === 'move' ? move : size)(from.a + Math.round((ev.pageX - from.X) / 8), from.b + Math.round((ev.pageY - from.Y) / 16)); });
    for (const k of ['pointerup', 'pointercancel']) e.addEventListener(k, () => { if (from) { from = null; e.style.cursor = ''; done(); } });
  },

  // ◄▒▒▒■▒▒▒► a slider of w cells; set(value) while it is dragged, done(value) at the end
  slider(w, lo, hi, get, set, done, step = .01) {
    const e = T.el('span', 'b'); let drag = false;
    const n = w - 2;
    e.draw = v => { const i = Math.round(((v ?? get()) - lo) / (hi - lo) * (n - 1)); e.textContent = '◄' + '▒'.repeat(Math.max(0, i)) + '■' + '▒'.repeat(Math.max(0, n - 1 - i)) + '►'; };
    const at = ev => { const c = Math.floor((ev.clientX - e.getBoundingClientRect().left) / 8), s = Math.max(step, (hi - lo) / 20);
      const v = c <= 0 ? get() - s : c >= w - 1 ? get() + s : lo + (c - 1) / (n - 1) * (hi - lo); return Math.round(Math.round(Math.min(hi, Math.max(lo, v)) / step) * step * 100) / 100; };
    e.onpointerdown = ev => { drag = true; e.setPointerCapture(ev.pointerId); e.v = at(ev); set(e.v); e.draw(e.v); };
    e.onpointermove = ev => { if (drag) { const c = Math.floor((ev.clientX - e.getBoundingClientRect().left) / 8); if (c > 0 && c < w - 1) { e.v = at(ev); set(e.v); e.draw(e.v); } } };
    e.onpointerup = e.onpointercancel = () => { if (drag) { drag = false; done(e.v); } };
    e.dragging = () => drag;
    e.style.touchAction = 'none'; e.draw(); return e;
  },

  // items: [label, key, action] or null for a line. at: cells.
  menu(items, x, y, close) {
    document.querySelectorAll('.menu').forEach(m => m.remove());
    const w = Math.max(...items.filter(Boolean).map(i => T.len(T.hot(i[0])) + (i[1] || '').length + 3)) + 2, m = T.el('div', 'menu');
    m.append(T.el('div', 'row', '┌' + '─'.repeat(w - 2) + '┐'));
    for (const i of items) {
      if (!i) { m.append(T.el('div', 'row', '├' + '─'.repeat(w - 2) + '┤')); continue; }
      const h = T.hot(i[0]), b = T.el('button', '', '│ ' + h + ' '.repeat(w - 4 - T.len(h) - (i[1] || '').length) + T.esc(i[1] || '') + ' │');
      b.onclick = ev => { ev.stopPropagation(); gone(); i[2](); }; m.append(b);
    }
    m.append(T.el('div', 'row', '└' + '─'.repeat(w - 2) + '┘'));
    const [C, R] = T.size();
    T.put(m, Math.max(0, Math.min(x, C - w)), Math.max(0, Math.min(y, R - items.length - 2)), w, items.length + 2); document.body.append(m);
    const gone = () => { m.remove(); removeEventListener('pointerdown', off, true); removeEventListener('keydown', key, true); close && close(); };
    const off = ev => { if (!m.contains(ev.target)) gone(); };
    const key = ev => { const all = [...m.querySelectorAll('button')], k = all.indexOf(document.activeElement);
      if (ev.key === 'Escape') { ev.stopPropagation(); gone(); }
      else if (ev.key === 'ArrowDown' || ev.key === 'ArrowUp') { ev.preventDefault(); all[(k + (ev.key === 'ArrowDown' ? 1 : all.length - 1)) % all.length].focus(); } };
    addEventListener('pointerdown', off, true); addEventListener('keydown', key, true);
    return m;
  },

  // A dialog in the middle of the screen. fill(inside, close) puts things in it.
  dialog(title, w, h, fill) {
    const o = T.el('div', 'over'), [C, R] = T.size(), d = T.el('div'), s = T.el('div', 'shade');
    w = Math.min(w, C); h = Math.min(h, R);
    const x = Math.floor((C - w) / 2), y = Math.max(0, Math.floor((R - h) / 3));
    const close = () => { o.remove(); removeEventListener('keydown', key, true); };
    const key = ev => { if (ev.key === 'Escape') { ev.stopPropagation(); close(); } };
    o.append(T.put(s, x + 2, y + 1, w, h), d); T.win(d, x, y, w, h, T.esc(title)); document.body.append(o);
    o.onpointerdown = ev => { if (ev.target === o) close(); }; addEventListener('keydown', key, true);
    T.hold(d, { move: (x, y) => { T.put(d, Math.max(0, Math.min(C - w, x)), Math.max(0, Math.min(R - 1, y)), w, h); s.remove(); } });
    fill(d.querySelector('.in'), close); return close;
  },
  // A green push button with its shadow, two rows tall
  push(label, act) { const h = T.hot(label), b = T.el('button', 'push', '  ' + h + '  '); b.onclick = act; return b; },

  // Every box that is off the lattice: run it in the console, or from a test.
  check() {
    const bad = [], fam = getComputedStyle(document.body).fontSize;
    for (const e of document.querySelectorAll('body *')) {
      const r = e.getBoundingClientRect(); if (!r.width || !r.height || e.closest('script,style')) continue;
      const x = r.left + scrollX, y = r.top + (getComputedStyle(e).position === 'fixed' || e.closest('.bar,.menu,.over') ? 0 : scrollY), off = v => Math.abs(v - Math.round(v)) > .02;
      const low = e.closest('.bar.low'), why = [];
      if (off(x / 8)) why.push('left ' + x); if (!low && off(y / 16)) why.push('top ' + y);
      if (!e.matches('.bar,.over,.wall') && off(r.width / 8)) why.push('width ' + r.width); if (!e.matches('.over,.wall') && off(r.height / 16)) why.push('height ' + r.height);
      if (getComputedStyle(e).fontSize !== fam) why.push('font size');
      if (why.length) bad.push((e.className || e.tagName) + ' "' + e.textContent.slice(0, 20) + '": ' + why.join(', '));
    }
    return bad;
  }
};
