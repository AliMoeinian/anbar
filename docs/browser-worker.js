// Run the unmodified Python engine in a worker, without a backend or CDN.
import {loadPyodide} from "./pyodide/pyodide.mjs";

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
    return pyodide;
  })();
  return ready;
}

// Serialize calls so temporary Python globals cannot cross between requests.
let queue = Promise.resolve();
self.addEventListener("message", ({data: {id, input}}) => {
  queue = queue.then(async () => {
    try {
      const pyodide = await runtime();
      pyodide.globals.set("input_json", JSON.stringify(input));
      let output;
      try { output = pyodide.runPython("calculate_json(input_json)"); }
      finally { pyodide.globals.delete("input_json"); }
      self.postMessage({id, result: JSON.parse(output)});
    } catch (_) {
      ready = undefined;
      self.postMessage({id, result: {error: "محاسبه انجام نشد. صفحه را تازه کنید و دوباره امتحان کنید."}});
    }
  });
});
