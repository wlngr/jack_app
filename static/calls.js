// static/calls.js
async function fetchJSON(url, opts={}) {
  const res = await fetch(url, Object.assign({headers: {'Content-Type':'application/json'}}, opts));
  if (!res.ok) throw new Error(await res.text());
  return await res.json();
}

// Index page logic
async function loadList() {
  const listEl = document.getElementById('list');
  if (!listEl) return;
  const qs = new URLSearchParams(window.location.search);
  const status = qs.get('status') || '';
  const priority = qs.get('priority') || '';
  const from_dt = qs.get('from_dt') || '';
  const to_dt = qs.get('to_dt') || '';

  const resp = await fetchJSON(`/calls?${new URLSearchParams({status, priority, from_dt, to_dt})}`);
  listEl.innerHTML = '';
  for (const item of resp) {
    const card = document.createElement('div');
    card.className = 'cp-card';
    const due = item.due_at?.replace('T',' ').slice(0,16);
    card.innerHTML = `
      <h3>${item.title}</h3>
      <div class="badges">
        <span class="badge ${item.priority}">${item.priority}</span>
        <span class="badge">${item.status}</span>
        <span class="badge">${item.recurrence}</span>
      </div>
      <div class="small">Client #${item.client_id} · ${due} (${item.duration_minutes} min)</div>
      <p>${item.notes ?? ''}</p>
      <div class="cp-actions">
        <a href="/calls_ui/detail?id=${item.id}"><button>Open</button></a>
        <button data-id="${item.id}" class="done">Mark Done</button>
        <button data-id="${item.id}" class="del">Delete</button>
      </div>
    `;
    listEl.appendChild(card);
  }

  listEl.addEventListener('click', async (e) => {
    if (e.target.matches('button.done')) {
      const id = e.target.getAttribute('data-id');
      await fetchJSON(`/calls/${id}/status/done`, {method:'POST'});
      location.reload();
    } else if (e.target.matches('button.del')) {
      const id = e.target.getAttribute('data-id');
      if (confirm('Delete this call plan?')) {
        await fetchJSON(`/calls/${id}`, {method:'DELETE'});
        location.reload();
      }
    }
  });
}

function hookFilters() {
  const form = document.getElementById('filters');
  if (!form) return;
  form.addEventListener('submit', (e) => {
    e.preventDefault();
    const data = new FormData(form);
    const params = new URLSearchParams();
    for (const [k,v] of data.entries()) if (v) params.set(k,v);
    window.location.search = params.toString();
  });
}

function hookCreate() {
  const form = document.getElementById('create-form');
  if (!form) return;
  form.addEventListener('submit', async (e) => {
    e.preventDefault();
    const data = Object.fromEntries(new FormData(form).entries());
    if (data.due_at) data.due_at = new Date(data.due_at).toISOString();
    data.client_id = Number(data.client_id);
    data.duration_minutes = Number(data.duration_minutes || 15);
    await fetchJSON('/calls', {method:'POST', body: JSON.stringify(data)});
    window.location = '/calls_ui';
  });
}

// Detail page logic
async function loadDetail() {
  const detailEl = document.getElementById('detail');
  if (!detailEl) return;
  const id = new URLSearchParams(window.location.search).get('id');
  const item = await fetchJSON(`/calls/${id}`);
  const due = item.due_at?.replace('T',' ').slice(0,16);
  detailEl.innerHTML = `
    <div class="cp-card">
      <h3>${item.title}</h3>
      <div class="badges">
        <span class="badge ${item.priority}">${item.priority}</span>
        <span class="badge">${item.status}</span>
        <span class="badge">${item.recurrence}</span>
      </div>
      <div class="small">Client #${item.client_id} · ${due} (${item.duration_minutes} min)</div>
      <p>${item.notes ?? ''}</p>
      <div class="cp-actions">
        <a href="/calls_ui"><button>Back</button></a>
        <button id="btn-done">Mark Done</button>
        <button id="btn-del">Delete</button>
      </div>
    </div>
  `;

  document.getElementById('btn-done').onclick = async () => {
    await fetchJSON(`/calls/${id}/status/done`, {method:'POST'});
    location.reload();
  };
  document.getElementById('btn-del').onclick = async () => {
    if (confirm('Delete this call plan?')) {
      await fetchJSON(`/calls/${id}`, {method:'DELETE'});
      location.href = '/calls_ui';
    }
  };

  const of = document.getElementById('outcome-form');
  of.addEventListener('submit', async (e) => {
    e.preventDefault();
    const payload = Object.fromEntries(new FormData(of).entries());
    await fetchJSON(`/calls/${id}/outcomes`, {method:'POST', body: JSON.stringify(payload)});
    alert('Outcome saved.');
    location.reload();
  });
}

window.addEventListener('DOMContentLoaded', () => {
  loadList(); hookFilters(); hookCreate(); loadDetail();
});