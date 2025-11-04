(function () {
  function hasParams() {
    return [...new URLSearchParams(location.search).keys()].length > 0;
  }
  var DEFAULTS = {
    search: '',
    state: '',
    only_customers: false,
    exclude_mailchimp: false,
    exclude_closed: false,
    exclude_inactive: false,
    exclude_duplicate: false,
    exclude_keywords: ''
  };
  var ALLOWED = ['search','state','only_customers','exclude_mailchimp','exclude_closed','exclude_inactive','exclude_duplicate','exclude_keywords','limit','offset'];

  // 1) Override loadFilters to ignore localStorage when there are no URL params
  var originalLoadFilters = window.loadFilters;
  window.loadFilters = function () {
    var urlParams = new URLSearchParams(location.search);
    if (hasParams()) {
      if (typeof window.paramsToFilters === 'function') return window.paramsToFilters(urlParams);
      return DEFAULTS;
    }
    // Start clean when there's no querystring
    return DEFAULTS;
  };

  // 2) Prevent initial saveFilters from rewriting URL/state when there's no params
  if (typeof window.saveFilters === 'function') {
    var originalSave = window.saveFilters;
    window.saveFilters = function (filters) {
      if (!hasParams()) {
        // no-op on first boot without params
        return;
      }
      return originalSave.call(this, filters);
    };
  }

  // --- Helpers
  function pickAllowed(searchParams) {
    var picked = new URLSearchParams();
    ALLOWED.forEach(function (k) {
      if (searchParams.has(k)) picked.set(k, searchParams.get(k));
    });
    return picked;
  }

  // 3) Sanitize any malformed client links like "/client/3957http%3A//..."
  function fixClientLinks(root) {
    var scope = root || document;
    var links = scope.querySelectorAll('a.cardlink[href^="/client/"]');
    links.forEach(function (a) {
      var href = a.getAttribute('href') || '';
      if (/http%3A|https%3A|http:|https:/.test(href)) {
        var m = href.match(/^\/client\/(\d+)/);
        if (m) a.setAttribute('href', '/client/' + encodeURIComponent(m[1]));
      }
    });
  }

  // 4) Sanitize malformed index links like "/indexhttp%3A//127.0.0.1%3A8000/api/clients?limit=200"
  function fixIndexLinks(root) {
    var scope = root || document;
    var links = scope.querySelectorAll('a[href^="/index"]');
    links.forEach(function (a) {
      var href = a.getAttribute('href') || '';
      // Detect "/indexhttp..." or encoded http after /index
      if (/^\/index(?:https?|http%3A|https%3A)/i.test(href) || /\/indexhttps?%3A/i.test(href)) {
        try {
          // Extract the encoded part after "/index"
          var after = href.replace(/^\/index/i, '');
          var decoded = decodeURIComponent(after);
          // decoded might be like "http://127.0.0.1:8000/api/clients?limit=200"
          var url;
          try {
            url = new URL(decoded, location.origin);
          } catch (_) {
            // Fallback: if not a valid URL, just drop to /index
            a.setAttribute('href', '/index');
            return;
          }
          var allowed = pickAllowed(url.searchParams);
          var suffix = allowed.toString() ? ('?' + allowed.toString()) : '';
          a.setAttribute('href', '/index' + suffix);
        } catch (e) {
          a.setAttribute('href', '/index');
        }
      }
    });
  }

  function observeGrid() {
    var grid = document.getElementById('grid') || document.body;
    if (!grid || !('MutationObserver' in window)) return;
    var mo = new MutationObserver(function (mutations) {
      mutations.forEach(function (m) {
        m.addedNodes && m.addedNodes.forEach(function (n) {
          if (n.nodeType === 1) { // ELEMENT_NODE
            fixClientLinks(n);
            fixIndexLinks(n);
          }
        });
      });
    });
    mo.observe(grid, { childList: true, subtree: true });
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', function () {
      fixClientLinks();
      fixIndexLinks();
      observeGrid();
    });
  } else {
    fixClientLinks();
    fixIndexLinks();
    observeGrid();
  }
})();