import { useEffect, useRef, useState, useCallback } from "react";
import { api } from "./api";

/** Run `fn` now and then every `ms`; keeps the latest result. Pauses while the tab is hidden. */
export function usePoll(fn, ms, deps = []) {
  const [data, setData] = useState(null);
  const [error, setError] = useState(null);
  const [loading, setLoading] = useState(true);
  const fnRef = useRef(fn);
  fnRef.current = fn;

  const run = useCallback(async () => {
    try {
      const d = await fnRef.current();
      setData(d);
      setError(null);
    } catch (e) {
      setError(e);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    let alive = true;
    let timer;
    const tick = async () => {
      if (!alive) return;
      if (!document.hidden) await run();
      if (alive) timer = setTimeout(tick, ms);
    };
    setLoading(true);
    tick();
    return () => { alive = false; clearTimeout(timer); };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [ms, ...deps]);

  return { data, error, loading, refresh: run };
}

/**
 * Live order book for one symbol: WebSocket push, with REST polling as the fallback
 * if the socket can't connect (proxies, backend restarts ...).
 */
export function useLiveBook(symbol) {
  const [book, setBook] = useState(null);
  const [mode, setMode] = useState("connecting"); // connecting | ws | poll

  useEffect(() => {
    let ws, pollTimer, closed = false, gotMessage = false;
    setBook(null);
    setMode("connecting");

    const startPolling = () => {
      if (closed || pollTimer) return;
      setMode("poll");
      const poll = async () => {
        try { setBook(await api.getOrderBook(symbol)); } catch { /* keep last book */ }
        if (!closed) pollTimer = setTimeout(poll, 1000);
      };
      poll();
    };

    try {
      ws = new WebSocket(api.streamUrl(symbol));
      ws.onmessage = (ev) => {
        try {
          const msg = JSON.parse(ev.data);
          if (msg.type === "BOOK_UPDATE") { gotMessage = true; setMode("ws"); setBook(msg); }
        } catch { /* ignore malformed frame */ }
      };
      ws.onerror = () => { if (!gotMessage) startPolling(); };
      ws.onclose = () => { if (!closed) startPolling(); };
    } catch { startPolling(); }
    const guard = setTimeout(() => { if (!gotMessage) startPolling(); }, 2500);

    return () => { closed = true; clearTimeout(guard); clearTimeout(pollTimer); if (ws) { ws.onclose = null; ws.close(); } };
  }, [symbol]);

  return { book, mode };
}

export function useSize(ref) {
  const [size, setSize] = useState({ w: 0, h: 0 });
  useEffect(() => {
    if (!ref.current) return;
    const ro = new ResizeObserver(([e]) => setSize({ w: Math.floor(e.contentRect.width), h: Math.floor(e.contentRect.height) }));
    ro.observe(ref.current);
    return () => ro.disconnect();
  }, [ref]);
  return size;
}

/** Smoothly animate a number toward its target (for KPI cards). */
export function useCountUp(target, ms = 700) {
  const [val, setVal] = useState(target ?? 0);
  const from = useRef(target ?? 0);
  useEffect(() => {
    if (target === null || target === undefined) return;
    const start = performance.now();
    const a = from.current;
    let raf;
    const step = (now) => {
      const t = Math.min(1, (now - start) / ms);
      const e = 1 - Math.pow(1 - t, 3);
      const v = a + (target - a) * e;
      setVal(v);
      from.current = v;
      if (t < 1) raf = requestAnimationFrame(step);
    };
    raf = requestAnimationFrame(step);
    return () => cancelAnimationFrame(raf);
  }, [target, ms]);
  return val;
}
