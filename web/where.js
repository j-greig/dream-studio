// Where the two big libraries come from. Both are free software: Pyodide (Python for the browser) and ONNX Runtime Web (which runs the nets).
export const PYODIDE = 'https://cdn.jsdelivr.net/pyodide/v314.0.8/full/', ORT = 'https://cdn.jsdelivr.net/npm/onnxruntime-web@1.31.1/dist/';
const HERE = new URL('./', import.meta.url);
// Python with the studio's own code in it
export async function python(packages, note) {
  note('fetching Python');
  const { loadPyodide } = await import(PYODIDE + 'pyodide.mjs'), py = await loadPyodide({ indexURL: PYODIDE });
  await py.loadPackage(packages, { messageCallback() { } });
  py.FS.mkdirTree('/app/studio'); py.FS.mkdirTree('/app/page'); py.FS.mkdirTree('/app/nets');
  const text = async (from, to) => { const r = await fetch(new URL(from, HERE)); if (!r.ok) throw Error(from + ': ' + r.status); py.FS.writeFile(to, await r.text()); };
  await Promise.all([...['colours', 'engine', 'faces', 'fit', 'here', 'monodraw', 'serve', 'think'].map(f => text(`studio/${f}.py`, `/app/studio/${f}.py`)), text('atlas.json', '/app/page/atlas.json'),
    ...['desks', 'beings', 'bigger', 'small'].map(n => text(`nets/${n}.json`, `/app/nets/${n}.json`))]);
  py.runPython("import sys, os; sys.path.insert(0, '/app/studio'); os.environ['DREAMS'] = '/keep'");
  return py;
}
