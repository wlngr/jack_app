
// /static/ttb.legacy.js
// ES5-compatible + ASCII-only strings to avoid encoding issues.
(function(window, document){
  function q(sel, root){ return (root||document).querySelector(sel); }
  function ce(tag, cls){ var el = document.createElement(tag); if (cls) el.className = cls; return el; }
  function fmt(n){ return (n==null?'-':String(Math.round(n*100)/100)); }

  function reindex(dbPath, cb, eb){
    var xhr = new XMLHttpRequest();
    xhr.open('POST', '/api/ai/ttb/reindex?db_path=' + encodeURIComponent(dbPath), true);
    xhr.onreadystatechange = function(){
      if (xhr.readyState === 4){
        if (xhr.status >= 200 && xhr.status < 300){
          try{ cb && cb(JSON.parse(xhr.responseText)); } catch(e){ eb && eb(e); }
        } else { eb && eb(new Error('HTTP '+xhr.status)); }
      }
    };
    xhr.send(null);
  }

  function bindRecalc(buttonSelector, opts){
    opts = opts || {};
    var dbPath = opts.dbPath || './clients.db';
    var btn = q(buttonSelector);
    if (!btn) return;
    btn.addEventListener('click', function(){
      btn.disabled = true;
      var orig = btn.textContent;
      btn.textContent = 'Recalculando...';
      reindex(dbPath, function(j){
        alert('TTB recalculado. Atualizados: ' + j.updated + ' / Processados: ' + j.total_processed);
        btn.disabled = false; btn.textContent = orig;
      }, function(){
        alert('Erro ao recalcular TTB.');
        btn.disabled = false; btn.textContent = orig;
      });
    });
  }

  function statusFrom(metrics, flags, score){
    if (flags && flags.due_now) return {label:'DUE', cls:'ttb-badge due'};
    if (flags && flags.attention_window) return {label:'ATENCAO', cls:'ttb-badge attention'};
    if (typeof score === 'number' && score >= 70) return {label:'DUE', cls:'ttb-badge due'};
    if (typeof score === 'number' && score >= 40) return {label:'ATENCAO', cls:'ttb-badge attention'};
    return {label:'OK', cls:'ttb-badge ok'};
  }

  function ensureStyles(){
    if (q('#ttb-styles')) return;
    var st = ce('style'); st.id = 'ttb-styles';
    st.textContent = ''
      + '.ttb-box{border:1px solid #ddd;padding:12px;border-radius:10px;margin:10px 0;background:#fff;box-shadow:0 1px 2px rgba(0,0,0,.05)}'
      + '.ttb-box h3{margin:0 0 8px 0;font-size:16px}'
      + '.ttb-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:8px}'
      + '.ttb-item{background:#f8f9fa;border:1px dashed #e3e6ea;padding:8px;border-radius:8px}'
      + '.ttb-item b{display:block;font-size:11px;color:#667}'
      + '.ttb-item span{font-size:14px}'
      + '.ttb-badge{display:inline-block;padding:2px 8px;border-radius:999px;font-size:12px;color:#fff;margin-left:8px}'
      + '.ttb-badge.ok{background:#22c55e}' 
      + '.ttb-badge.attention{background:#f59e0b}'
      + '.ttb-badge.due{background:#ef4444}'
      + '.ttb-row{display:flex;align-items:center;gap:8px}'
      + '.ttb-form{display:flex;gap:8px;flex-wrap:wrap;margin:8px 0}'
      + '.ttb-form input{padding:6px 8px;border:1px solid #ccc;border-radius:6px}'
      + '.ttb-form button{padding:6px 10px;border:0;border-radius:6px;background:#0ea5e9;color:#fff;cursor:pointer}'
      + 'table.ttb{width:100%;border-collapse:collapse;margin-top:8px}'
      + 'table.ttb th, table.ttb td{border:1px solid #eee;padding:6px 8px;font-size:13px}'
      + 'table.ttb th{background:#fafafa;text-align:left}';
    document.head.appendChild(st);
  }

  function httpGetJSON(url, cb, eb){
    var xhr = new XMLHttpRequest();
    xhr.open('GET', url, true);
    xhr.onreadystatechange = function(){
      if (xhr.readyState === 4){
        if (xhr.status >= 200 && xhr.status < 300){
          try{ cb && cb(JSON.parse(xhr.responseText)); } catch(e){ eb && eb(e); }
        } else { eb && eb(new Error('HTTP '+xhr.status)); }
      }
    };
    xhr.send(null);
  }

  function httpPostJSON(url, body, cb, eb){
    var xhr = new XMLHttpRequest();
    xhr.open('POST', url, true);
    xhr.setRequestHeader('Content-Type', 'application/json');
    xhr.onreadystatechange = function(){
      if (xhr.readyState === 4){
        if (xhr.status >= 200 && xhr.status < 300){
          try{ cb && cb(JSON.parse(xhr.responseText)); } catch(e){ eb && eb(e); }
        } else { eb && eb(new Error('HTTP '+xhr.status + ' ' + xhr.responseText)); }
      }
    };
    xhr.send(JSON.stringify(body||{}));
  }

  function loadPreview(clientId, dbPath, cb, eb){
    var url = '/api/ai/ttb/preview?client_id=' + encodeURIComponent(clientId) + '&db_path=' + encodeURIComponent(dbPath);
    httpGetJSON(url, cb, eb);
  }
  function loadOrders(clientId, dbPath, cb, eb){
    var url = '/api/orders?client_id=' + encodeURIComponent(clientId) + '&db_path=' + encodeURIComponent(dbPath);
    httpGetJSON(url, cb, eb);
  }
  function createOrder(order, dbPath, cb, eb){
    var url = '/api/orders?db_path=' + encodeURIComponent(dbPath);
    httpPostJSON(url, order, cb, eb);
  }

  function inferClientIdFromPath(){
    var m = window.location.pathname.match(/\/client\/(\d+)/);
    return m ? parseInt(m[1], 10) : null;
  }

  function initClientPage(opts){
    opts = opts || {};
    var dbPath = opts.dbPath || './clients.db';
    var clientId = opts.clientId || inferClientIdFromPath();
    if (!clientId) return;

    var insightsEl = q('#ttb-insights');
    if (!insightsEl){
      insightsEl = ce('div'); insightsEl.id = 'ttb-insights';
      var anchor = q('h1, h2, .client-header') || document.body;
      anchor.parentNode.insertBefore(insightsEl, anchor.nextSibling);
    }

    ensureStyles();
    loadPreview(clientId, dbPath, function(data){
      data = data || {};
      var metrics = data.metrics || {};
      var flags = data.flags || {};
      var st = statusFrom(metrics, flags, metrics.score);
      insightsEl.innerHTML = ''
        + '<div class="ttb-box">'
        + '  <div class="ttb-row"><h3 style="margin:0">Time to Buy - Insights</h3><span class="'+st.cls+'">'+st.label+'</span></div>'
        + '  <div class="ttb-grid">'
        + '    <div class="ttb-item"><b>IPI medio (dias)</b><span>'+fmt(metrics.ipi_days)+'</span></div>'
        + '    <div class="ttb-item"><b>IPI desv. (dias)</b><span>'+fmt(metrics.ipi_std)+'</span></div>'
        + '    <div class="ttb-item"><b>Consumo/dia</b><span>'+fmt(metrics.consumption_per_day)+'</span></div>'
        + '    <div class="ttb-item"><b>Estoque virtual</b><span>'+fmt(metrics.virtual_inventory)+'</span></div>'
        + '    <div class="ttb-item"><b>Ponto de pedido</b><span>'+fmt(metrics.reorder_point)+'</span></div>'
        + '    <div class="ttb-item"><b>Score</b><span>'+fmt(metrics.score)+'</span></div>'
        + '  </div>'
        + '</div>';
    }, function(){ insightsEl.textContent = 'Falha ao obter insights.'; });

    // Orders section
    var host = q('#orders-section');
    if (!host){
      host = ce('section'); host.id = 'orders-section';
      var h = ce('h3'); h.textContent = 'Historico de Compras';
      host.appendChild(h);
      document.body.appendChild(host);
    }

    var form = ce('div', 'ttb-form');
    form.innerHTML = ''
      + '<input id="ttb-prod" placeholder="product_code" required>'
      + '<input id="ttb-name" placeholder="product_name">'
      + '<input id="ttb-date" type="date" required>'
      + '<input id="ttb-qty" type="number" step="0.01" placeholder="quantity" required>'
      + '<button id="ttb-add">Adicionar</button>';
    host.appendChild(form);

    var table = ce('table', 'ttb'); table.id = 'orders-table';
    table.innerHTML = '<thead><tr><th>Data</th><th>Produto</th><th>Qtd</th></tr></thead><tbody></tbody>';
    host.appendChild(table);

    function refreshOrders(){
      var tbody = table.querySelector('tbody');
      tbody.innerHTML = '<tr><td colspan="3">Carregando...</td></tr>';
      loadOrders(clientId, dbPath, function(rows){
        tbody.innerHTML = '';
        if (!rows || !rows.length){ tbody.innerHTML = '<tr><td colspan="3">Sem compras.</td></tr>'; return; }
        for (var i=0;i<rows.length;i++){
          var r = rows[i], tr = ce('tr');
          tr.innerHTML = '<td>'+r.order_date+'</td><td>'+ (r.product_code||'') +' '+ (r.product_name||'') +'</td><td>'+r.quantity+'</td>';
          tbody.appendChild(tr);
        }
      }, function(){
        tbody.innerHTML = '<tr><td colspan="3">Falha ao carregar pedidos.</td></tr>';
      });
    }
    refreshOrders();

    form.querySelector('#ttb-add').addEventListener('click', function(ev){
      ev.preventDefault();
      var order = {
        client_id: clientId,
        product_code: form.querySelector('#ttb-prod').value.trim(),
        product_name: form.querySelector('#ttb-name').value.trim(),
        order_date: form.querySelector('#ttb-date').value,
        quantity: parseFloat(form.querySelector('#ttb-qty').value)
      };
      if (!order.product_code || !order.order_date || !(order.quantity>=0)){
        alert('Preencha os campos obrigatorios.'); return;
      }
      createOrder(order, dbPath, function(){
        refreshOrders();
        // silently refresh insights
        loadPreview(clientId, dbPath, function(){}, function(){});
      }, function(e){
        alert('Falha ao adicionar compra.');
      });
    });
  }

  window.TTB = {
    bindRecalc: bindRecalc,
    clientPage: { init: initClientPage }
  };
})(window, document);
