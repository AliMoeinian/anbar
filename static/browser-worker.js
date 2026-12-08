// Run the unmodified Python engine in a worker, without a backend or CDN.
import {loadPyodide} from "./pyodide/pyodide.mjs";

// A dedicated-worker fetch adapter for the single compressed wasm asset.
// The interpreter itself is unchanged; other requests use native fetch.
const nativeFetch = self.fetch.bind(self);
const wasmURL = new URL("./pyodide/pyodide.asm.wasm", import.meta.url).href;
if (typeof DecompressionStream === "function") {
  self.fetch = async (input, options) => {
    const url = typeof input === "string" ? new URL(input, self.location.href).href : input.url || input.href;
    if (url !== wasmURL) return nativeFetch(input, options);
    const compressed = await nativeFetch(wasmURL + ".gz", options);
    if (!compressed.ok || !compressed.body) return nativeFetch(input, options);
    return new Response(compressed.body.pipeThrough(new DecompressionStream("gzip")), {
      headers: {"Content-Type": "application/wasm"}
    });
  };
}

let ready;
async function runtime() {
  if (!ready) ready = (async () => {
    const pyodide = await loadPyodide({indexURL: new URL("./pyodide/", import.meta.url).href});
    const response = await fetch(new URL("inventory.py", import.meta.url));
    if (!response.ok) throw new Error("Python source unavailable");
    pyodide.FS.writeFile("inventory.py", await response.text());
    pyodide.runPython(`
import json
from inventory import solve, InputError

def calculate_json(payload):
    try:
        return json.dumps(solve(json.loads(payload)), ensure_ascii=False, allow_nan=False)
    except InputError as error:
        return json.dumps({"error": str(error)}, ensure_ascii=False)
`);
    self.postMessage({type:"ready"});
    return pyodide;
  })();
  return ready;
}

// Serialize calls so temporary Python globals cannot cross between requests.
let queue = Promise.resolve();
self.addEventListener("message", ({data: {id, input, type}}) => {
  queue = queue.then(async () => {
    try {
      const pyodide = await runtime();
      if (type === "warmup") return;
      pyodide.globals.set("input_json", JSON.stringify(input));
      let output;
      try { output = pyodide.runPython("calculate_json(input_json)"); }
      finally { pyodide.globals.delete("input_json"); }
      self.postMessage({id, result: JSON.parse(output)});
    } catch (_) {
      ready = undefined;
      if (type !== "warmup") self.postMessage({id, result: {error: "محاسبه انجام نشد. صفحه را تازه کنید و دوباره امتحان کنید."}});
    }
  });
});
