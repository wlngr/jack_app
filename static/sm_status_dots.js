/* sm_status_dots v3.2 — larger & brighter colors; Sales Manager (Home) only */
(function(){
  try {
    const p = location.pathname;
    if (p === '/planner' || p.startsWith('/calls')) return; // don't run on planner/calls

    // Inject CSS variables + rules (one-time)
    if (!document.getElementById('sm-status-dots-css')) {
      const css = document.createElement('style');
      css.id = 'sm-status-dots-css';
      css.textContent = [
        ':root{',
        '  --sm-dot-size:14px;',
        '  --sm-dot-green:#10a44c;',   /* brighter green */
        '  --sm-dot-yellow:#f6c700;',  /* vivid yellow (less orange) */
        '  --sm-dot-red:#d13b2f;',
        '}',
        '.status-dot{display:inline-block;',
        '  width:var(--sm-dot-size); height:var(--sm-dot-size);',
        '  border-radius:50%; vertical-align:middle; margin-right:6px;',
        '  box-shadow:0 0 0 1px rgba(0,0,0,.15) inset, 0 0 0 1px rgba(0,0,0,.05);',
        '}',
        '.status-dot.green{background:var(--sm-dot-green)}',
        '.status-dot.yellow{background:var(--sm-dot-yellow)}',
        '.status-dot.red{background:var(--sm-dot-red)}'
      ].join('');
      document.head.appendChild(css);
    }

    function computeStatus(nextStr){
      if(!nextStr) return 'yellow';
      const s = String(nextStr).trim().replace(' ', 'T');
      const d = new Date(s);
      if (isNaN(d.getTime())) return 'yellow';
      const now = new Date();
      const today = new Date(now.getFullYear(), now.getMonth(), now.getDate());
      const target = new Date(d.getFullYear(), d.getMonth(), d.getDate());
      if (target < today) return 'red';
      if (+target === +today) return 'yellow';
      return 'green';
    }

    function selectValueNodes(){
      const nodes = new Set();
      // KV cards
      document.querySelectorAll('.kv .k').forEach(k=>{
        if (/next\s*call/i.test((k.textContent||''))) {
          const v = k.parentElement && k.parentElement.querySelector('.v');
          if (v) nodes.add(v);
        }
      });
      // Tables
      document.querySelectorAll('table').forEach(tb=>{
        if (!tb.tHead || !tb.tBodies.length) return;
        const ths = Array.from(tb.tHead.querySelectorAll('th'));
        const idx = ths.findIndex(th => /next\s*call/i.test((th.textContent||'')));
        if (idx < 0) return;
        Array.from(tb.tBodies[0].rows).forEach(tr=>{
          const td = tr.cells[idx];
          if (td) nodes.add(td);
        });
      });
      // Common direct selectors
      document.querySelectorAll(
        'td.next-call, td[data-col="next_call"], td[data-col="Next Call"], ' +
        '[class*="next-call"], [data-col*="next"][data-col*="call"]'
      ).forEach(v=>nodes.add(v));
      return Array.from(nodes);
    }

    function paintOnce(){
      const nodes = selectValueNodes();
      let painted = 0;
      nodes.forEach(v=>{
        if (v.dataset.dot === '1') return;
        const raw = (v.textContent||'').trim();
        const color = computeStatus(raw);
        v.innerHTML = `<span class="status-dot ${color}"></span>${raw||''}`;
        v.dataset.dot = '1';
        painted++;
      });
      console.log('sm_status_dots v3.2: painted', painted, 'nodes; path=', location.pathname);
    }

    function schedulePaint(){
      paintOnce();
      setTimeout(paintOnce, 200);
      setTimeout(paintOnce, 600);
      setTimeout(paintOnce, 1200);
    }

    if (document.readyState === 'loading') {
      document.addEventListener('DOMContentLoaded', schedulePaint);
    } else {
      schedulePaint();
    }
    new MutationObserver(() => paintOnce()).observe(document.body, { childList: true, subtree: true });
  } catch(e) {
    console.warn('sm_status_dots error', e);
  }
})();