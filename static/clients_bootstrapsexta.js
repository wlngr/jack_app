// clients_bootstrap.js (v4) — paging + robust filter detection
(function () {
  const PAGE_SIZE = 1000; // server-friendly chunk size

  function safe(txt){ return (txt || '').toString().replace(/</g,'&lt;').replace(/>/g,'&gt;'); }
  function qs(sel){ return document.querySelector(sel); }
  function qsa(sel){ return Array.from(document.querySelectorAll(sel)); }

  function pickCompanyName(c){
    const priority = [
      'Company Name','Company','Customer Name','Customer',
      'Business Name','Business','Store Name','Store',
      'Account Name','Account','Client Name','Client',
      'Outlet','Shop','Name'
    ];
    for (const k of priority){
      const v = c?.[k];
      if (v && String(v).trim() && !/^(customer|company|client)$/i.test(String(v).trim())) return String(v).trim();
    }
    for (const k of Object.keys(c||{})){
      const lk = k.toLowerCase();
      if ((lk.includes('company') || lk.includes('customer')) && lk.includes('name')){
        const v = c[k];
        if (v && String(v).trim()) return String(v).trim();
      }
      if (lk === 'company' || lk === 'customer'){
        const v = c[k];
        if (v && String(v).trim()) return String(v).trim();
      }
    }
    if (c?.Email) return c.Email;
    if (c?.Phone) return c.Phone;
    if (c?.['C. Code']) return 'Code ' + c['C. Code'];
    return 'Customer';
  }

  // --- robust checkbox finder by label text / attributes ---
  function findCheckbox(matchers){
    const boxes = qsa('input[type="checkbox"]');
    for (const input of boxes){
      const label = input.closest('label') || input.parentElement;
      const around = [
        input.getAttribute('name'),
        input.id,
        input.getAttribute('aria-label'),
        input.getAttribute('title'),
        label && label.textContent,
        input.nextSibling && input.nextSibling.textContent
      ].filter(Boolean).join(' ').toLowerCase();

      for (const m of matchers){
        if (around.includes(m)) return input;
      }
    }
    return null;
  }

  function buildParams(offset) {
    const p = new URLSearchParams();
    p.set('limit', String(PAGE_SIZE));
    p.set('offset', String(offset || 0));

    // text search
    const q = qs('input[placeholder*="company i"], input[placeholder*="company / city"], input[placeholder*="search"], input[name="search"]');
    if (q && q.value) p.set('search', q.value.trim());

    // state (first <select> on page or one with 'states' text)
    let state = qs('select');
    if (state && state.value && !/all states/i.test(state.value)) p.set('state', state.value);

    // checkboxes (very tolerant)
    const only     = findCheckbox(['only customers','only customer','somente','apenas']);
    const mail     = findCheckbox(['mailchimp']);
    const closed   = findCheckbox(['closed','fechado','fechados']);
    const inactive = findCheckbox(['inactive','inativo']);
    const dup      = findCheckbox(['duplicate','duplicado','duplicata']);

    if (only && only.checked)       p.set('only_customers', 'true');
    if (mail && mail.checked)       p.set('exclude_mailchimp', 'true');
    if (closed && closed.checked)   p.set('exclude_closed', 'true');
    if (inactive && inactive.checked) p.set('exclude_inactive', 'true');
    if (dup && dup.checked)         p.set('exclude_duplicate', 'true');

    // keywords field
    const hideKw = qs('input[placeholder*="keywords"], input[name="exclude_keywords"]');
    if (hideKw && hideKw.value) p.set('exclude_keywords', hideKw.value.trim());

    return p;
  }

  function normalize(data){
    const items = Array.isArray(data) ? data : (data.items || []);
    const total = Array.isArray(data) ? data.length : (typeof data.count === 'number' ? data.count : items.length);
    return {items, total};
  }

  function createCard(c){
    const a = document.createElement('a');
    a.href = '/client/' + encodeURIComponent(c.id);
    a.style.cssText = 'display:block;border:1px solid #e6e6e6;border-radius:10px;padding:12px;background:#fff;text-decoration:none;color:inherit;';
    const company = pickCompanyName(c);
    const cityState = [c.City, c.State].filter(Boolean).join(', ');
    a.innerHTML = `<div style="font-weight:700;margin-bottom:4px;">${safe(company)}</div>
                   <div style="opacity:.8;font-size:13px;margin-bottom:6px;">${safe(cityState)}</div>
                   <div style="font-size:13px;">${safe(c.Phone||'')}</div>
                   <div style="font-size:13px;word-break:break-all;">${safe(c.Email||'')}</div>`;
    return a;
  }

  async function fetchPage(offset){
    const url = '/api/clients?' + buildParams(offset).toString();
    console.log('clients_bootstrap v4 → GET', url);
    const res = await fetch(url);
    return normalize(await res.json());
  }

  async function loadAll(){
    const host = document.getElementById('clients-root') 
                 || document.body.appendChild(Object.assign(document.createElement('div'), {id: 'clients-root'}));
    host.style.cssText = 'max-width:1150px;margin:10px auto;';

    const header = document.createElement('div');
    header.style.cssText = 'margin:8px 0 12px 0;font-weight:600;';
    header.textContent = 'Visible customers: loading…';

    const grid = document.createElement('div');
    grid.style.cssText = 'display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:12px;';

    host.replaceChildren(header, grid);

    let offset = 0;
    let total = 0;
    let shown = 0;

    // primeira página
    let page = await fetchPage(offset);
    total = page.total;
    page.items.forEach(c => grid.appendChild(createCard(c)));
    shown += page.items.length;
    header.textContent = `Visible customers: ${shown} of ${total}`;

    // demais páginas
    while (shown < total && page.items.length > 0){
      offset += PAGE_SIZE;
      page = await fetchPage(offset);
      if (page.items.length === 0) break;
      page.items.forEach(c => grid.appendChild(createCard(c)));
      shown += page.items.length;
      header.textContent = `Visible customers: ${shown} of ${total}`;
      await new Promise(r => setTimeout(r, 10));
    }
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', loadAll);
  } else {
    loadAll();
  }
})();
