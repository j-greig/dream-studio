// What the page talks to when there is no studio on this computer: a worker with the same verbs (desk.js).
const LINK = (() => {
  // A phone gets the small net alone. If the page died while the nets were being woken, it says so to itself here and goes more carefully the next time.
  const phone = /iPhone|iPad|iPod|Android/.test(navigator.userAgent) || (/Macintosh/.test(navigator.userAgent) && navigator.maxTouchPoints > 1);
  let died = false; try { died = !!sessionStorage.waking; sessionStorage.waking = 1; } catch { }
  const slept = () => { try { delete sessionStorage.waking; } catch { } }; addEventListener('pagehide', slept);
  const desk = new Worker('desk.js?' + [phone || died ? 'light' : '', died ? 'one' : ''].join('&'), { type: 'module' }), asked = new Map(); let n = 0, hear = null, told, early = [], first = new Promise((yes, no) => { told = { yes, no }; });
  const send = (verb, args) => new Promise((yes, no) => { asked.set(++n, { yes, no }); desk.postMessage({ id: n, verb, args }); });
  desk.onmessage = ({ data: d }) => {
    if (d.about) return told.yes(JSON.parse(d.about));
    if (d.heard) { const m = JSON.parse(d.heard); return hear ? hear(m) : early.push(m); }
    if (d.note !== undefined) return LINK.note?.(d.note);
    if (d.awake) return slept();
    if (d.broken) { slept(); told.no(Error(d.broken)); return LINK.broken?.(d.broken); }
    const a = asked.get(d.id); asked.delete(d.id); if (d.error) return a.no(Error(d.error)); if (d.file) give(d.file); a.yes(d.ok);
  };
  function give({ name, raw }) { const a = document.createElement('a'); a.href = URL.createObjectURL(new Blob([raw])); a.download = name; a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 60000); }
  // A web address or @name is fetched by the visitor's own browser, when that site allows it
  async function picture(source) {
    const url = source[0] === '@' ? 'https://unavatar.io/x/' + encodeURIComponent(source.slice(1)) : source; let r;
    try { r = await fetch(url, { referrerPolicy: 'no-referrer', credentials: 'omit' }); } catch { throw Error('that site keeps its pictures to itself: copy the picture and paste it here'); }
    if (!r.ok) throw Error(r.status === 429 ? 'too many asked for just now: copy the picture and paste it here' : `no picture there (${r.status})`);
    const im = await createImageBitmap(await r.blob()).catch(() => { throw Error('that is not a picture'); }), k = Math.min(1, 1000 / Math.max(im.width, im.height)), c = document.createElement('canvas'); c.width = im.width * k; c.height = im.height * k; c.getContext('2d').drawImage(im, 0, 0, c.width, c.height); return c.toDataURL('image/png');
  }
  return {
    phone,
    about: () => first,
    async ask(verb, args = {}) {
      if (verb === 'picture' && /^(https?:\/\/|@\w)/.test(args.source || '')) args = { ...args, source: await picture(args.source) };
      return send(verb, args);
    },
    start(f) { hear = f; early.splice(0).forEach(f); }
  };
})();
