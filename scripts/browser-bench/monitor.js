(function(){
  if (window.__mon) return;
  const KEEP = 3;
  const m = window.__mon = {lagMax:0, lagOver100:0, lagOver500:0, ticks:0, frames:0, frameGapMax:0, frameGapOver100:0, longest:[], marks:{}, start:performance.now()};
  m.mark = (name) => { m.marks[name] = performance.now(); };
  const near = (from, to) => performance.getEntriesByType('resource')
    .filter((e) => e.responseEnd >= from && e.responseEnd <= to)
    .map((e) => new URL(e.name).pathname);
  const keep = (lag, at) => {
    if (m.longest.length === KEEP && lag <= m.longest[KEEP - 1].lag) return;
    m.longest.push({lag, at, fetched: near(at - lag - 100, at)});
    m.longest.sort((a, b) => b.lag - a.lag);
    m.longest.length = Math.min(m.longest.length, KEEP);
  };
  let last = performance.now();
  setInterval(()=>{ const now=performance.now(); const lag=now-last-25; last=now; m.ticks++;
    if(lag>m.lagMax) m.lagMax=Math.round(lag); if(lag>100) m.lagOver100++; if(lag>500) m.lagOver500++; keep(Math.round(lag), now); },25);
  let lf = performance.now();
  (function raf(){ const n=performance.now(); const g=n-lf; lf=n; m.frames++; if(g>m.frameGapMax) m.frameGapMax=Math.round(g); if(g>100) m.frameGapOver100++; requestAnimationFrame(raf); })();
})();
