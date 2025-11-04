// clients_bootstrap.js v5.1.1
// Builds the API URL with filters and renders the client list. Forces no-store caching on fetch.

const $ = (sel) => document.querySelector(sel);

function buildClientsUrl({ search, state, loyalOnly, excludeMC, limit=1000, offset=0 }) {
  const url = new URL("/api/clients", window.location.origin);
  url.searchParams.set("limit", String(limit));
  url.searchParams.set("offset", String(offset));
  if (search && search.trim()) url.searchParams.set("search", search.trim());
  if (state && state.trim())   url.searchParams.set("state", state.trim());
  if (loyalOnly)               url.searchParams.set("loyal_only", "true");
  if (excludeMC)               url.searchParams.set("exclude_mailchimp_closed", "true");
  return url.toString();
}

async function fetchClients(opts) {
  const url = buildClientsUrl(opts);
  console.log("%c[clients_bootstrap v5.1.1] GET", "color:#0a0;font-weight:bold", url);
  const res = await fetch(url, { cache: "no-store" });
  if (!res.ok) throw new Error(`Erro ao buscar clientes: ${res.status}`);
  return await res.json(); // { items, total, limit, offset }
}

function renderClients(items) {
  const container = $("#clients-container");
  if (!container) return;
  container.innerHTML = "";
  for (const c of items) {
    const div = document.createElement("div");
    div.className = "client-card";
    const name = c["Customer Name"] || c["Customer_Name"] || c["Name"] || "";
    const city = c["City"] || "";
    const state = c["State"] || "";
    const salesman = c["Salesman"] || "";
    div.innerHTML = `
      <div class="client-title">${name}</div>
      <div class="client-sub">${city}${city && state ? " - " : ""}${state}</div>
      <div class="client-meta">Salesman: ${salesman}</div>
    `;
    container.appendChild(div);
  }
}

let debounceTimer = null;
function debounce(fn, ms=300) {
  return (...args) => {
    clearTimeout(debounceTimer);
    debounceTimer = setTimeout(() => fn(...args), ms);
  };
}

async function reload() {
  const search = $("#searchInput")?.value || "";
  const state  = $("#stateSelect")?.value || "";
  const loyalOnly = $("#loyalOnly")?.checked || false;
  const excludeMC = $("#excludeMailchimpClosed")?.checked || false;

  try {
    const { items, total } = await fetchClients({ search, state, loyalOnly, excludeMC, limit: 1000, offset: 0 });
    renderClients(items);
    console.log("%c[clients_bootstrap] total items:", "color:#06c", total);
  } catch (e) {
    console.error(e);
    const container = $("#clients-container");
    if (container) {
      container.innerHTML = `<div style="color:#b00">Error loading clients: ${String(e)}</div>`;
    }
  }
}

function wireEvents() {
  const form = $("#filtersForm");
  form?.addEventListener("submit", (ev) => {
    ev.preventDefault();
    reload();
  });
  $("#searchInput")?.addEventListener("input", debounce(reload, 300));
  $("#stateSelect")?.addEventListener("change", reload);
  $("#loyalOnly")?.addEventListener("change", reload);
  $("#excludeMailchimpClosed")?.addEventListener("change", reload);
  $("#clearFilters")?.addEventListener("click", () => {
    if ($("#searchInput")) $("#searchInput").value = "";
    if ($("#stateSelect")) $("#stateSelect").value = "";
    if ($("#loyalOnly")) $("#loyalOnly").checked = false;
    if ($("#excludeMailchimpClosed")) $("#excludeMailchimpClosed").checked = false;
    reload();
  });
}

document.addEventListener("DOMContentLoaded", async () => {
  wireEvents();
  await reload();
});
