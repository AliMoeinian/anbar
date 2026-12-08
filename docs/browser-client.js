"use strict";

// Loaded only by the static build. The local Python server keeps its API path.
window.inventoryCalculator = (() => {
  let worker = null, nextId = 0;
  const pending = new Map();
  const unavailable = "آماده‌سازی محاسبه انجام نشد. صفحه را تازه کنید و دوباره امتحان کنید.";

  function stop(message) {
    if (worker) worker.terminate();
    worker = null;
    for (const task of pending.values()) {
      clearTimeout(task.timer);
      task.resolve({error: message});
    }
    pending.clear();
  }

  function getWorker() {
    if (worker) return worker;
    worker = new Worker(new URL("browser-worker.js", document.baseURI), {type: "module"});
    worker.addEventListener("message", ({data}) => {
      const task = pending.get(data.id);
      if (!task) return;
      clearTimeout(task.timer);
      pending.delete(data.id);
      task.resolve(data.result);
    });
    worker.addEventListener("error", () => stop(unavailable));
    worker.addEventListener("messageerror", () => stop(unavailable));
    return worker;
  }

  return {
    calculate(input) {
      return new Promise(resolve => {
        const id = ++nextId;
        const timer = setTimeout(() => stop("محاسبه بیش از حد طول کشید. ورودی کوچک‌تری وارد کنید و دوباره امتحان کنید."), 120000);
        pending.set(id, {resolve, timer});
        try { getWorker().postMessage({id, input}); }
        catch (_) { stop(unavailable); }
      });
    }
  };
})();
