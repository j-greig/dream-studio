// The dreamer: the nets, and Python to steer them, in a worker of their own. One dream at a time. On the graphics chip when the browser offers one.
import { python, ORT } from './where.js';
const note = words => postMessage({ note: words }), tick = () => new Promise(r => { const c = new MessageChannel(); c.port1.onmessage = r; c.port2.postMessage(0); });
const nets = {}, seen = {}, todo = []; let py, ort, here, stop = false, busy = false, chip = false, spent = 0;

// A file with the bytes counted aloud, kept in this browser so it is fetched once
async function fetched(name, words) {
  const url = new URL('nets/' + name, import.meta.url).href; let store; try { await caches.delete('nets-1'); store = await caches.open('nets-2'); const had = await store.match(url); if (had) return new Uint8Array(await had.arrayBuffer()); } catch { }
  const r = await fetch(url); if (!r.ok) throw Error(`${name}: ${r.status}`);
  const all = +r.headers.get('content-length') || 0, parts = [], from = r.body.getReader(); let n = 0;
  for (;;) { const { done, value } = await from.read(); if (done) break; parts.push(value); n += value.length; if (words) note(`${words}, ${(n / 1e6).toFixed(0)}${all > n ? ' of ' + (all / 1e6).toFixed(0) : ''} MB`); }
  const b = new Uint8Array(n); let at = 0; for (const p of parts) { b.set(p, at); at += p.length; }
  try { await store?.put(url, new Response(b)); } catch { } return b;
}
async function net(name) {
  return nets[name] ??= (async () => {
    const how = o => ort.InferenceSession.create(o.f, { executionProviders: chip ? ['webgpu', 'wasm'] : ['wasm'], logSeverityLevel: 3, ...(o.out ? { preferredOutputLocation: o.out } : {}) });
    const [a, b] = [await fetched(name + '.onnx', `fetching the ${name} net`), await fetched(name + '.ch.onnx')]; note(`waking the ${name} net`);
    const s = { a: await how({ f: a, out: chip ? { x: 'gpu-buffer', col: 'cpu' } : undefined }), b: await how({ f: b }) }; note(''); return s;
  })().catch(e => { delete nets[name]; throw e; });
}
const screen = a => new ort.Tensor('int64', a, [1, 50, 80]);
async function ask(...q) { const t = performance.now(); try { return await asked(...q); } finally { spent += performance.now() - t; } }
async function asked(what, name, x, y, at) {
  await tick(); const n = await net(name);                          // a tick, so that a stop can come through
  if (what === 'see') { const r = await n.a.run({ c: screen(x), k: screen(y) }); seen[name]?.dispose(); seen[name] = r.x; return [r.x, r.col.data]; }
  return (await n.b.run({ x, k: screen(y), at: new ort.Tensor('int64', at, [at.length]) })).ch.data;
}
async function work() {
  if (busy) return; busy = true;
  while (todo.length) { stop = false; spent = 0; const t = performance.now(), raw = py.toPy(todo.shift()); await here.dreams(raw, ask, m => { const b = m.toJs(); postMessage(b, [b.buffer]); }, () => stop); raw.destroy(); console.debug(`dreamt for ${((performance.now() - t) / 1e3).toFixed(1)} s, ${(spent / 1e3).toFixed(1)} of it in the nets${chip ? ', on the graphics chip' : ''}`); }
  busy = false;
}
// Some graphics chips are only software: slower than the processor by far. The first look also warms the chip up.
async function quick() {
  note('warming up'); let t = 0; try { for (let i = 0; i < 2; i++) { t = performance.now(); await ask('see', 'desks', new BigInt64Array(4000), new BigInt64Array(4000)); t = performance.now() - t; if (t > 8000) break; } } catch (e) { console.warn('the graphics chip would not', e); t = 1e9; }
  note(''); if (t > 700) { chip = false; for (const k in seen) { seen[k].dispose(); delete seen[k]; } (await nets.desks).a.release(); delete nets.desks; await net('desks'); }
}
const STOP = m => m.length < 12;                                     // the desk's None, pickled
onmessage = ev => { if (STOP(ev.data)) { stop = true; return; } todo.push(ev.data); if (here) work(); };

(async () => {
  const gpu = await navigator.gpu?.requestAdapter().catch(() => null); chip = !!gpu && !gpu.isFallbackAdapter && !gpu.info?.isFallbackAdapter;
  ort = await import(ORT + (chip ? 'ort.webgpu.min.mjs' : 'ort.wasm.min.mjs')); ort.env.wasm.wasmPaths = ORT; ort.env.wasm.numThreads = self.crossOriginIsolated ? Math.min(8, navigator.hardwareConcurrency || 1) : 1;
  py = await python(['numpy', 'pillow'], () => { }); here = py.pyimport('here');
  await net('desks'); if (chip) await quick(); await net('bigger');
  const b = py.runPython("import pickle; pickle.dumps(('ready', None, None))"), r = b.toJs(); b.destroy(); postMessage(r); work();
})().catch(e => postMessage({ broken: 'the nets could not be woken: ' + String(e.message).trim().split('\n').pop() }));
