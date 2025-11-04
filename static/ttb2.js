
// /static/ttb.js
// Minimal helpers to trigger TTB recalculation, show client insights, and manage orders.

const TTB = (() => {
  const q = (sel, root=document) => root.querySelector(sel);
  const ce = (tag, cls) => { const el = document.createElement(tag); if (cls) el.className = cls; return el; };
  const fmt = (n) => (n == null ? "-" : (Math.round(n * 100) / 100).toString());

  function bindRecalc(buttonSelector, { dbPath = "./clients.db" } = {}) {
    const btn = q(buttonSelector);
    if (!btn) return;
    btn.addEventListener("click", async () => {
      btn.disabled = true;
      const orig = btn.textContent;
      btn.textContent = "Recalculando...";
      try {
        const res = await fetch(`/api/ai/ttb/reindex?db_path=${encodeURIComponent(dbPath)}`, { method: "POST" });
        const j = await res.json();
        alert(`TTB recalculado.\nAtualizados: ${j.updated} / Processados: ${j.total_processed}`);
      } catch (e) {
        console.error(e);
        alert("Erro ao recalcular TTB. Veja o console.");
      } finally {
        btn.disabled = false;
        btn.textContent = orig;
      }
    });
  }

  function statusFrom(metrics, flags, score) {
    if (flags && flags.due_now) return {label: "DUE", cls: "ttb-badge due"};
    if (flags && flags.attention_window) return {label: "ATENÇÃO", cls: "ttb-badge attention"};
    if (score != null && score >= 70) return {label: "DUE", cls: "ttb-badge due"};
    if (score != null && score >= 40) return {label: "ATENÇÃO", cls: "ttb-badge attention"};
    return {label: "OK", cls: "ttb-badge ok"};
  }

  function ensureStyles() {
    if (q("#ttb-styles")) return;
    const st = ce("style"); st.id = "ttb-styles";
    st.textContent = `
    .ttb-box{border:1px solid #ddd;padding:12px;border-radius:10px;margin:10px 0;background:#fff;box-shadow:0 1px 2px rgba(0,0,0,.05)}
    .ttb-box h3{margin:0 0 8px 0;font-size:16px}
    .ttb-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:8px}
    .ttb-item{background:#f8f9fa;border:1px dashed #e3e6ea;padding:8px;border-radius:8px}
    .ttb-item b{display:block;font-size:11px;color:#667}
    .ttb-item span{font-size:14px}
    .ttb-badge{display:inline-block;padding:2px 8px;border-radius:999px;font-size:12px;color:#fff;margin-left:8px}
    .ttb-badge.ok{background:#22c55e}
    .ttb-badge.attention{background:#f59e0b}
    .ttb-badge.due{background:#ef4444}
    .ttb-row{display:flex;align-items:center;gap:8px}
    .ttb-form{display:flex;gap:8px;flex-wrap:wrap;margin:8px 0}
    .ttb-form input{padding:6px 8px;border:1px solid #ccc;border-radius:6px}
    .ttb-form button{padding:6px 10px;border:0;border-radius:6px;background:#0ea5e9;color:#fff;cursor:pointer}
    table.ttb{width:100%;border-collapse:collapse;margin-top:8px}
    table.ttb th, table.ttb td{border:1px solid #eee;padding:6px 8px;font-size:13px}
    table.ttb th{background:#fafafa;text-align:left}
    `;
    document.head.appendChild(st);
  }

  function renderClientInsights(el, data) {
    ensureStyles();
    const { metrics, flags } = data;
    const st = statusFrom(metrics, flags, metrics?.score);
    el.innerHTML = "";
    const box = ce("div", "ttb-box");
    const h = ce("h3");
    h.textContent = "Time to Buy — Insights";
    const badge = ce("span", st.cls); badge.textContent = st.label;
    const row = ce("div", "ttb-row"); row.append(h, badge);
    const grid = ce("div", "ttb-grid");
    const item = (label, val) => { const d = ce("div","ttb-item"); const b = ce("b"); b.textContent = label; const s = ce("span"); s.textContent = fmt(val); d.append(b,s); return d; };
    grid.append(
      item("IPI médio (dias)", metrics?.ipi_days),
      item("IPI desv. (dias)", metrics?.ipi_std),
      item("Consumo/dia", metrics?.consumption_per_day),
      item("Estoque virtual", metrics?.virtual_inventory),
      item("Ponto de pedido", metrics?.reorder_point),
      item("Score", metrics?.score),
    );
    box.append(row, grid);
    el.appendChild(box);
  }

  async function loadPreview(clientId, dbPath) {
    const url = `/api/ai/ttb/preview?client_id=${encodeURIComponent(clientId)}&db_path=${encodeURIComponent(dbPath)}`;
    const res = await fetch(url);
    if (!res.ok) throw new Error("Falha no preview: " + res.status);
    return await res.json();
  }

  async function loadOrders(clientId, dbPath) {
    const url = `/api/orders?client_id=${encodeURIComponent(clientId)}&db_path=${encodeURIComponent(dbPath)}`;
    const res = await fetch(url);
    if (!res.ok) throw new Error("Falha ao carregar orders: " + res.status);
    return await res.json();
  }

  async function createOrder(order, dbPath) {
    const url = `/api/orders?db_path=${encodeURIComponent(dbPath)}`;
    const res = await fetch(url, { method: "POST", headers: {"Content-Type":"application/json"}, body: JSON.stringify(order) });
    if (!res.ok) throw new Error("Falha ao criar order: " + (await res.text()));
    return await res.json();
  }

  function inferClientIdFromPath() {
    // expects /client/{id}
    const m = window.location.pathname.match(/\/client\/(\d+)/);
    return m ? parseInt(m[1], 10) : null;
  }

  async function initClientPage({ dbPath = "./clients.db", clientId = null } = {}) {
    clientId = clientId ?? inferClientIdFromPath();
    if (!clientId) return;

    // Insights
    const insightsEl = q("#ttb-insights") || (() => {
      const mount = ce("div"); mount.id = "ttb-insights";
      const anchor = q("h1, h2, .client-header") || document.body;
      anchor.parentNode.insertBefore(mount, anchor.nextSibling);
      return mount;
    })();

    try {
      const data = await loadPreview(clientId, dbPath);
      if (data?.metrics || data?.flags) renderClientInsights(insightsEl, data);
    } catch (e) {
      console.error(e);
      insightsEl.textContent = "Falha ao obter insights TTB.";
    }

    // Orders section
    const host = q("#orders-section") || (() => {
      const s = ce("section"); s.id = "orders-section";
      const h = ce("h3"); h.textContent = "Histórico de Compras";
      s.appendChild(h);
      document.body.appendChild(s);
      return s;
    })();

    ensureStyles();
    // form
    const form = ce("div", "ttb-form");
    form.innerHTML = `
      <input id="ttb-prod" placeholder="product_code" required>
      <input id="ttb-name" placeholder="product_name">
      <input id="ttb-date" type="date" required>
      <input id="ttb-qty" type="number" step="0.01" placeholder="quantity" required>
      <button id="ttb-add">Adicionar</button>
    `;
    host.appendChild(form);

    const table = ce("table", "ttb"); table.id = "orders-table";
    table.innerHTML = `<thead><tr><th>Data</th><th>Produto</th><th>Qtd</th></tr></thead><tbody></tbody>`;
    host.appendChild(table);

    async function refreshOrders() {
      const tbody = table.querySelector("tbody");
      tbody.innerHTML = "<tr><td colspan='3'>Carregando...</td></tr>";
      try {
        const rows = await loadOrders(clientId, dbPath);
        tbody.innerHTML = "";
        rows.forEach(r => {
          const tr = ce("tr");
          tr.innerHTML = `<td>${r.order_date}</td><td>${r.product_code} ${r.product_name ?? ""}</td><td>${r.quantity}</td>`;
          tbody.appendChild(tr);
        });
      } catch (e) {
        tbody.innerHTML = `<tr><td colspan='3'>Falha ao carregar pedidos.</td></tr>`;
        console.error(e);
      }
    }

    q("#ttb-add", form).addEventListener("click", async (ev) => {
      ev.preventDefault();
      const product_code = q("#ttb-prod", form).value.trim();
      const product_name = q("#ttb-name", form).value.trim();
      const order_date = q("#ttb-date", form).value;
      const quantity = parseFloat(q("#ttb-qty", form).value);
      if (!product_code || !order_date || !Number.isFinite(quantity)) {
        alert("Preencha os campos obrigatórios.");
        return;
      }
      try {
        await createOrder({ client_id: clientId, product_code, product_name, order_date, quantity }, dbPath);
        await refreshOrders();
        // Recarrega insights após nova compra
        try {
          const data = await loadPreview(clientId, dbPath);
          if (data?.metrics || data?.flags) renderClientInsights(insightsEl, data);
        } catch {}
      } catch (e) {
        console.error(e);
        alert("Falha ao adicionar compra. Veja o console.");
      }
    });

    refreshOrders();
  }

  return { bindRecalc, clientPage: { init: initClientPage } };
})();

window.TTB = TTB;
