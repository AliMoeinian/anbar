"use strict";

// Loaded only by the static build. The local Python server keeps its API path.
window.inventoryCalculator = (() => {
  let worker = null, nextId = 0, isReady = false;
  const pending = new Map();
  const unavailable = "آماده‌سازی محاسبه انجام نشد. صفحه را تازه کنید و دوباره امتحان کنید.";

  function stop(message) {
    if (worker) worker.terminate();
    worker = null;
    isReady = false;
    for (const task of pending.values()) {
      clearTimeout(task.timer);
      task.resolve({error: message});
    }
    pending.clear();
  }

  function getWorker() {
    if (worker) return worker;
    worker = new Worker(new URL("browser-worker.js?v=2", document.baseURI), {type: "module"});
    worker.addEventListener("message", ({data}) => {
      if (data.type === "ready") { isReady = true; return; }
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

  document.addEventListener("DOMContentLoaded", () => {
    document.getElementById("enter").addEventListener("click", () => {
      try { getWorker().postMessage({type:"warmup"}); }
      catch (_) { /* The calculation button can retry initialization. */ }
    }, {once:true});
  }, {once:true});

  return {
    get isReady() { return isReady; },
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
