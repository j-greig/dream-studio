// The nets, in a worker of their own. The desk (desk.js) asks what a net sees and what it says; nothing else happens here. On the graphics chip when there is a
// good one, otherwise on the processor. ?one: with a single thread, for a browser that could not manage more. ?light: a phone, which holds one net at a time.
import { ORT } from './where.js';
const has = w => new URLSearchParams(location.search).has(w), ONE = has('one'), LIGHT = has('light');
// Safari 26 fills its memory while it compiles the graphics-chip version of the library, until the page dies (webkit.org/b/304810): the processor there, and on
// every iPhone and iPad. Safari 27 on a Mac was seen to manage, and twice as fast.
const UA = navigator.userAgent, SAFARI = /AppleWebKit/.test(UA) && !/Chrom(e|ium)\//.test(UA) && (LIGHT || !(+UA.match(/Version\/(\d+)/)?.[1] >= 27));
const note = words => postMessage({ note: words }), nets = {}, seen = {}; let ort, chip = false;

// A file with the bytes counted aloud, kept in this browser so it is fetched once
async function fetched(name, words) {
  const url = new URL('/nets/' + name, location.origin).href; let store; try { await caches.delete('nets-1'); store = await caches.open('nets-2'); const had = await store.match(url); if (had) return new Uint8Array(await had.arrayBuffer()); } catch { }
  const r = await fetch(url); if (!r.ok) throw Error(`${name}: ${r.status}`);
  const all = +r.headers.get('content-length') || 0, parts = [], from = r.body.getReader(); let n = 0;
  for (;;) { const { done, value } = await from.read(); if (done) break; parts.push(value); n += value.length; if (words) note(`${words}, ${(n / 1e6).toFixed(0)}${all > n ? ' of ' + (all / 1e6).toFixed(0) : ''} MB`); }
  const b = new Uint8Array(n); let at = 0; for (const p of parts) { b.set(p, at); at += p.length; }
  try { await store?.put(url, new Response(b)); } catch { } return b;
}
async function drop(name) { const n = await nets[name]?.catch(() => { }); seen[name]?.dispose(); delete seen[name]; delete nets[name]; await n?.a.release(); await n?.b.release(); }
async function net(name) {
  if (LIGHT) for (const k in nets) if (k !== name) await drop(k);
  return nets[name] ??= (async () => {
    const how = (f, out) => ort.InferenceSession.create(f, { executionProviders: chip ? ['webgpu', 'wasm'] : ['wasm'], logSeverityLevel: 3, ...(out ? { preferredOutputLocation: out } : {}) });
    let a = await fetched(name + '.onnx', `fetching the ${name} net`); const b = await fetched(name + '.ch.onnx'); note(`waking the ${name} net`);
    const s = { a: await how(a, chip ? { x: 'gpu-buffer', col: 'cpu' } : undefined) }; a = null; s.b = await how(b); note(''); return s;
  })().catch(e => { delete nets[name]; throw e; });
}
const screen = a => new ort.Tensor('int64', a, [1, 50, 80]);
async function ask(what, name, x, y, at) {
  const n = await net(name);
  if (what === 'see') { const r = await n.a.run({ c: screen(x), k: screen(y) }); seen[name]?.dispose(); seen[name] = r.x; return r.col.data; }
  return (await n.b.run({ x: seen[name], k: screen(y), at: new ort.Tensor('int64', at, [at.length]) })).ch.data;
}
// Some graphics chips are only software: slower than the processor by far. The first look also warms the chip up.
async function quick(name) {
  note('warming up'); let t = 0; try { for (let i = 0; i < 2; i++) { t = performance.now(); await ask('see', name, new BigInt64Array(4000), new BigInt64Array(4000)); t = performance.now() - t; if (t > 8000) break; } } catch (e) { console.warn('the graphics chip would not', e); t = 1e9; }
  note(''); if (t > 700) { await drop(name); chip = false; }
}
const short = e => String(e?.message || e).trim().split('\n').pop().slice(0, 200);
let turn = (async () => {
  const gpu = SAFARI || ONE ? null : await navigator.gpu?.requestAdapter().catch(() => null); chip = !!gpu && !gpu.isFallbackAdapter && !gpu.info?.isFallbackAdapter;
  note('fetching the engine'); ort = await import(ORT + (chip ? 'ort.webgpu.min.mjs' : 'ort.wasm.min.mjs')); ort.env.wasm.wasmPaths = ORT;
  ort.env.wasm.numThreads = !ONE && self.crossOriginIsolated ? Math.min(LIGHT ? 4 : 8, navigator.hardwareConcurrency || 1) : 1;
  const first = LIGHT ? ['small'] : ['desks', 'bigger'];
  if (chip) await quick(first[0]); for (const n of first) await net(n);
  await ask('see', first[0], new BigInt64Array(4000), new BigInt64Array(4000));                          // so that `ready` is true
  postMessage({ ready: chip ? 'chip' : ort.env.wasm.numThreads });
})(); turn.catch(e => postMessage({ broken: short(e) }));
onmessage = ({ data: { id, q } }) => { turn = turn.catch(() => { }).then(async () => { try { const a = (await ask(...q)).slice(); postMessage({ id, a }, [a.buffer]); } catch (e) { postMessage({ id, error: short(e) }); } }); };
