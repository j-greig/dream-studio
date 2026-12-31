// The desk: Python in a worker, so the page never waits for it. It keeps the sketch, the canvas and the dreams, and hands the dreaming to dreamer.js.
import { python } from './where.js';
const dreamer = new Worker(new URL('dreamer.js', import.meta.url), { type: 'module' }), note = words => postMessage({ note: words });
let py, desk, looks, due = 0, kept = Promise.resolve();

const out = { page: s => postMessage({ heard: s }), dreamer: m => { const b = m.toJs(); dreamer.postMessage(b, [b.buffer]); }, later: (n, ms) => setTimeout(() => desk.rung(n), ms) };
const sync = load => new Promise(r => py.FS.syncfs(load, e => r(!e)));                       // the desk is kept in this browser (IndexedDB), nowhere else
function keep() { clearTimeout(due); due = setTimeout(() => { kept = kept.then(async () => { try { desk.put_away(); await sync(false); } catch (e) { console.warn('the desk could not be kept', e); } }); }, 1500); }

const waiting = [];                                                 // what the dreamer says before the desk is there
dreamer.onmessage = ev => { if (ev.data.note !== undefined) return note(ev.data.note); if (ev.data.broken) return postMessage(ev.data); if (!desk) return waiting.push(ev.data); desk.got(py.toPy(ev.data)); keep(); };
dreamer.onerror = ev => postMessage({ broken: ev.message || 'the dreamer could not start' });

const ready = (async () => {
  py = await python(['numpy', 'pillow'], note);
  py.FS.mkdirTree('/keep'); try { py.FS.mount(py.FS.filesystems.IDBFS, {}, '/keep'); await sync(true); } catch { }
  const here = py.pyimport('here'); desk = here.Here(py.toPy ? out : out);
  postMessage({ about: here.about() }); desk.tell(); note('');
  for (const m of waiting.splice(0)) desk.got(py.toPy(m));
})().catch(e => postMessage({ broken: e.message }));

let turn = ready;
onmessage = ev => { const { id, verb, args } = ev.data; turn = turn.then(async () => {
  try {
    if (verb === 'forget') { clearTimeout(due); await kept; desk.forget(); await sync(false); return postMessage({ id, ok: true }); }
    if (verb === 'picture' && args.source && !looks) { await py.loadPackage('opencv-python', { messageCallback() { } }).catch(() => { }); looks = true; }      // only for finding a face
    const a = py.toPy(args); let r = desk.call(verb, a); a.destroy();
    let file; if (['save', 'film', 'monodraw'].includes(verb)) { const t = desk.file(r), [name, raw] = t; r = name; file = { name, raw: raw.toJs() }; raw.destroy(); t.destroy(); }
    if (r?.toJs) { const v = r.toJs({ dict_converter: Object.fromEntries }); r.destroy(); r = v; }
    postMessage({ id, ok: r, file }); if (!['state', 'papers', 'look', 'saved'].includes(verb)) keep();
  } catch (e) { const l = String(e.message).trim().split('\n').pop(); postMessage({ id, error: l.replace(/^\w+(Error|Exception): /, '') }); }
}); };
