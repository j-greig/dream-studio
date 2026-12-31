// The desk: Python in a worker, so the page never waits for it. It keeps the sketch, the canvas and the dreams, and steers the nets, which live in dreamer.js.
import { python } from './where.js';
const has = w => new URLSearchParams(location.search).has(w), LIGHT = has('light'), note = words => { last = performance.now(); postMessage({ note: words }); };
let last = 0, py, here, desk, looks, due = 0, kept = Promise.resolve();

const out = { page: s => postMessage({ heard: s }), dreamer: m => { const b = m.toJs(); if (b.length < 12) stop = true; else { todo.push(b); work(); } }, later: (n, ms) => setTimeout(() => desk.rung(n), ms) };
const sync = load => new Promise(r => py.FS.syncfs(load, e => r(!e)));                       // the desk is kept in this browser (IndexedDB), nowhere else
function keep() { clearTimeout(due); due = setTimeout(() => { kept = kept.then(async () => { try { desk.put_away(); await sync(false); } catch (e) { console.warn('the desk could not be kept', e); } }); }, 1500); }

// The nets. If they can't be woken, or go quiet for a minute, they are tried once more with a single thread; after that the page is told.
let nets, woken = false, n = 0, up; const awake = new Promise(r => { up = r; }), asked = new Map(), todo = []; let stop = false, busy = false;
function wake(one) {
  nets = new Worker(new URL(`dreamer.js?${LIGHT ? 'light' : ''}${one ? '&one' : ''}`, import.meta.url), { type: 'module' }); last = performance.now(); const mine = nets;
  const watch = setInterval(() => { if (performance.now() - last > 60000) failed('they took too long'); }, 5000);
  const failed = why => { if (mine !== nets || woken) return; clearInterval(watch); mine.terminate(); console.warn('the nets would not wake:', why); if (one) postMessage({ broken: 'the nets would not wake: ' + why }); else wake(true); };
  mine.onerror = ev => failed(ev.message || 'the worker could not start');
  mine.onmessage = ({ data: d }) => {
    if (d.note !== undefined) return note(d.note); if (d.broken) return failed(d.broken);
    if (d.ready) { woken = true; up(); clearInterval(watch); console.debug('the nets are awake:', d.ready === 'chip' ? 'graphics chip' : d.ready + ' threads'); note(''); postMessage({ awake: true }); return ready.then(() => tell(py.runPython("import pickle; pickle.dumps(('ready', None, None))"))); }
    const a = asked.get(d.id); asked.delete(d.id); if (d.error) a?.no(Error(d.error)); else a?.yes(d.a);
  };
}
const ask = (...q) => awake.then(() => new Promise((yes, no) => { asked.set(++n, { yes, no }); nets.postMessage({ id: n, q }); }));
const tell = m => { desk.got(m); m.destroy?.(); keep(); };
async function work() {
  if (busy) return; busy = true;
  while (todo.length) { stop = false; const t = performance.now(), raw = py.toPy(todo.shift()); await here.dreams(raw, ask, tell, () => stop, LIGHT); raw.destroy(); console.debug(`dreamt for ${((performance.now() - t) / 1e3).toFixed(1)} s`); }
  busy = false;
}

const ready = (async () => {
  py = await python(['numpy', 'pillow'], note);
  py.FS.mkdirTree('/keep'); try { py.FS.mount(py.FS.filesystems.IDBFS, {}, '/keep'); await sync(true); } catch { }
  here = py.pyimport('here'); desk = here.Here(out, LIGHT);
  postMessage({ about: here.about() }); desk.tell(); note('');
  if (LIGHT) wake(has('one'));                                                 // one after the other: a phone has little room
})(); ready.catch(e => postMessage({ broken: e.message })); if (!LIGHT) wake(has('one'));

let turn = ready;
onmessage = ev => { const { id, verb, args } = ev.data; turn = turn.then(async () => {
  try {
    if (verb === 'forget') { clearTimeout(due); await kept; desk.forget(); await sync(false); return postMessage({ id, ok: true }); }
    if (verb === 'picture' && args.source && !looks && !LIGHT) { await py.loadPackage('opencv-python', { messageCallback() { } }).catch(() => { }); looks = true; }      // only for finding a face; too big for a phone
    const a = py.toPy(args); let r = desk.call(verb, a); a.destroy();
    let file; if (['save', 'film', 'monodraw'].includes(verb)) { const t = desk.file(r), [name, raw] = t; r = name; file = { name, raw: raw.toJs() }; raw.destroy(); t.destroy(); }
    if (r?.toJs) { const v = r.toJs({ dict_converter: Object.fromEntries }); r.destroy(); r = v; }
    postMessage({ id, ok: r, file }); if (!['state', 'papers', 'look', 'saved'].includes(verb)) keep();
  } catch (e) { const l = String(e.message).trim().split('\n').pop(); postMessage({ id, error: l.replace(/^\w+(Error|Exception): /, '') }); }
}); };
