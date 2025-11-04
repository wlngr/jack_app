// clients_bootstrap.js (v5) — paging + robust filters + Apply/Clear + persist
(function () {
  const PAGE_SIZE = 1000;
  const STORE_KEY = 'jack_filters_v5';

  // ---------- utils ----------
  const sleep = (ms) => new Promise(r => setTimeout(r, ms));
  const safe = (txt) => (txt || '').toString().replace(/</g,'&lt;').replace(/>/g,'&gt;');
  const qs = (s, r=document) => r.querySelector(s);
  const qsa = (s, r=document) => Array.from(r.querySelectorAll(s));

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

  function findCheckbox(matchers){
    // prefer inputs with matching name first
    for (const m of matchers){
      const byName = qs(`input[type="checkbox"][name="${m}"]`);
      if (byName) return byName;
    }
    const boxes = qsa('input[type="checkbox"]');
    for (const input of boxes){
      const label = (input.id && qs(`label[for="${input.id}"]`)) || input.closest('label') || input.parentElement;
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

  function controls(){
    const search = qs('input[name="search"]') ||
                   qs('input[placeholder*="company / city"]') ||
                   qs('input[placeholder*="company"], input[placeholder*="search"]');
    const state = qs('select[name="state"]') || qs('select');

    // normalize checkboxes
    const only     = findCheckbox(['only_customers','only customers','only customer','somente','apenas']);
    const mail     = findCheckbox(['exclude_mailchimp','mailchimp']);
    const closed   = findCheckbox(['exclude_closed','closed','fechado','fechados']);
    const inactive = findCheckbox(['exclude_inactive','inactive','inativo']);
    const dup      = findCheckbox(['exclude_duplicate','duplicate','duplicado','duplicata']);

    const keywords = qs('input[name="exclude_keywords"]') ||
                     qs('input[placeholder*="keywords"]');

    // Apply/Clear buttons
    let applyBtn = null, clearBtn = null;
    const btns = qsa('button, input[type="button"], input[type="submit"]');
    btns.forEach(b => {
      const t = (b.value || b.textContent || '').trim().toLowerCase();
      if (!applyBtn && ['apply','aplicar'].includes(t)) applyBtn = b;
      if (!clearBtn && ['clear','limpar'].includes(t)) clearBtn = b;
    });

    const form = search ? search.closest('form') : null;

    return {search, state, only, mail, closed, inactive, dup, keywords, applyBtn, clearBtn, form};
  }

  function readFilters(){
    const c = controls();
    const f = {
      search: c.search?.value?.trim() || '',
      state: (c.state?.value && !/all states/i.test(c.state.value)) ? c.state.value : '',
      only_customers: !!(c.only && c.only.checked),
      exclude_mailchimp: !!(c.mail && c.mail.checked),
      exclude_closed: !!(c.closed && c.closed.checked),
      exclude_inactive: !!(c.inactive && c.inactive.checked),
      exclude_duplicate: !!(c.dup && c.dup.checked),
      exclude_keywords: c.keywords?.value?.trim() || ''
    };
    return f;
  }

  function writeFilters(f){
    const c = controls();
    if (c.search) c.search.value = f.search || '';
    if (c.state && f.state) c.state.value = f.state;
    if (c.only)     c.only.checked = !!f.only_customers;
    if (c.mail)     c.mail.checked = !!f.exclude_mailchimp;
    if (c.closed)   c.closed.checked = !!f.exclude_closed;
    if (c.inactive) c.inactive.checked = !!f.exclude_inactive;
    if (c.dup)      c.dup.checked = !!f.exclude_duplicate;
    if (c.keywords) c.keywords.value = f.exclude_keywords || '';
  }

  function buildParams(offset, f){
    const p = new URLSearchParams();
    p.set('limit', String(PAGE_SIZE));
    p.set('offset', String(offset || 0));

    if (f.search) p.set('search', f.search);
    if (f.state) p.set('state', f.state);
    if (f.only_customers) p.set('only_customers','true');
    if (f.exclude_mailchimp) p.set('exclude_mailchimp','true');
    if (f.exclude_closed) p.set('exclude_closed','true');
    if (f.exclude_inactive) p.set('exclude_inactive','true');
    if (f.exclude_duplicate) p.set('exclude_duplicate','true');
    if (f.exclude_keywords) p.set('exclude_keywords', f.exclude_keywords);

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

  async function fetchPage(offset, f){
    const url = '/api/clients?' + buildParams(offset, f).toString();
    console.log('clients_bootstrap v5 → GET', url);
    const res = await fetch(url);
    return normalize(await res.json());
  }

  // render & load
  const host = document.getElementById('clients-root') 
               || document.body.appendChild(Object.assign(document.createElement('div'), {id: 'clients-root'}));
  host.style.cssText = 'max-width:1150px;margin:10px auto;';

  const header = document.createElement('div');
  header.style.cssText = 'margin:8px 0 12px 0;font-weight:600;';
  const grid = document.createElement('div');
  grid.style.cssText = 'display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:12px;';
  host.replaceChildren(header, grid);

  async function refresh(){
    grid.innerHTML = '';
    header.textContent = 'Visible customers: loading…';

    const f = readFilters();
    localStorage.setItem(STORE_KEY, JSON.stringify(f));

    // primeira página
    let offset = 0;
    let total = 0;
    let shown = 0;

    let page = await fetchPage(offset, f);
    total = page.total;
    page.items.forEach(c => grid.appendChild(createCard(c)));
    shown += page.items.length;
    header.textContent = `Visible customers: ${shown} of ${total}`;

    // demais páginas
    while (shown < total && page.items.length > 0){
      offset += PAGE_SIZE;
      page = await fetchPage(offset, f);
      if (page.items.length === 0) break;
      page.items.forEach(c => grid.appendChild(createCard(c)));
      shown += page.items.length;
      header.textContent = `Visible customers: ${shown} of ${total}`;
      await sleep(10);
    }
  }

  // restaurar filtros salvos (se existirem)
  try {
    const saved = JSON.parse(localStorage.getItem(STORE_KEY) || 'null');
    if (saved) writeFilters(saved);
  } catch(_) {}

  // listeners
  const {applyBtn, clearBtn, form} = controls();

  if (form) {
    form.addEventListener('submit', (e) => {
      e.preventDefault();
      refresh();
    });
  }
  if (applyBtn) applyBtn.addEventListener('click', (e) => { e.preventDefault(); refresh(); });
  if (clearBtn) clearBtn.addEventListener('click', (e) => {
    e.preventDefault();
    // limpar UI e storage e recarregar
    localStorage.removeItem(STORE_KEY);
    const c = controls();
    if (c.search) c.search.value = '';
    if (c.state) c.state.value = c.state.options?.[0]?.value || '';
    ['only','mail','closed','inactive','dup'].forEach(k => { if (c[k]) c[k].checked = false; });
    if (c.keywords) c.keywords.value = '';
    refresh();
  });

  // mudanças rápidas (troca de estado/checkbox) — debounce leve
  let t;
  const onChange = () => { clearTimeout(t); t = setTimeout(refresh, 150); };
  const c = controls();
  [c.search, c.state, c.only, c.mail, c.closed, c.inactive, c.dup, c.keywords]
    .filter(Boolean).forEach(el => el.addEventListener('change', onChange));

  // start
  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', refresh);
  } else {
    refresh();
  }
})();
