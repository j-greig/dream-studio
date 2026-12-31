// How long three dreams take in a real browser: python3 build.py serve &  then  node tests/speed.js  (needs playwright, or playwright-core and Chrome)
let pw; try { pw = require('playwright'); } catch { pw = require('playwright-core'); }
(async () => {
  const proxy = process.env.HTTPS_PROXY && { server: process.env.HTTPS_PROXY, bypass: '127.0.0.1,localhost' }, b = await pw.chromium.launch({ ...(process.env.CHROME ? { channel: 'chrome' } : {}), ...(proxy ? { proxy } : {}) });
  const p = await (await b.newContext({ ignoreHTTPSErrors: !!proxy })).newPage(), t0 = Date.now(), since = t => ((Date.now() - t) / 1000).toFixed(1) + ' s';
  p.on('console', m => console.log('page:', m.text().slice(0, 200))); p.on('pageerror', e => console.log('page error:', e.message));
  await p.goto(process.argv[2] || 'http://127.0.0.1:8590/'); await p.waitForFunction(() => S?.ready, null, { timeout: 240000 });
  console.log('ready after', since(t0), '| graphics chip:', await p.evaluate(async () => { const a = await navigator.gpu?.requestAdapter(); return a ? `${a.info?.vendor} ${a.info?.architecture} ${a.info?.description}` : 'none'; }));
  for (const go of ['first go', 'second go']) { await p.evaluate(async () => { await LINK.ask('face', { name: 'archivist' }); await LINK.ask('dream'); }); const t = Date.now();
    await p.waitForFunction(() => S.offers[0].state !== 'dreaming', null, { timeout: 240000 }); const one = since(t); await p.waitForFunction(() => !S.busy, null, { timeout: 400000 });
    console.log(go, '| first dream', one, '| all three', since(t), '|', await p.evaluate(() => S.offers.map(o => o.state + (o.why ? ' ' + o.why : '')).join(', '))); }
  await b.close();
})();
