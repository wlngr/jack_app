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

  // 1) Override loadFilters to ignore localStorage when there are no URL params
  var originalLoadFilters = window.loadFilters;
  window.loadFilters = function () {
    var urlParams = new URLSearchParams(location.search);
    if (hasParams()) {
      if (window.paramsToFilters) return window.paramsToFilters(urlParams);
      return DEFAULTS;
    }
    // Start clean when there's no querystring
    return DEFAULTS;
  };

  // 2) Prevent initial saveFilters from rewriting URL/state when there's no params
  if (window.saveFilters) {
    var originalSave = window.saveFilters;
    window.saveFilters = function (filters) {
      if (!hasParams()) {
        // no-op on first boot without params
        return;
      }
      return originalSave.call(this, filters);
    };
  }

  // 3) Sanitize any malformed client links like "/client/3957http%3A//..."
  function fixClientLinks() {
    var links = document.querySelectorAll('a.cardlink[href^="/client/"]');
    links.forEach(function (a) {
      var href = a.getAttribute('href') || '';
      if (/http%3A|https%3A|http:|https:/.test(href)) {
        var m = href.match(/^\/client\/(\d+)/);
        if (m) a.setAttribute('href', '/client/' + encodeURIComponent(m[1]));
      }
    });
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', function () {
      fixClientLinks();
      var grid = document.getElementById('grid');
      if (grid && 'MutationObserver' in window) {
        var mo = new MutationObserver(fixClientLinks);
        mo.observe(grid, { childList: true, subtree: true });
      }
    });
  } else {
    fixClientLinks();
    var grid = document.getElementById('grid');
    if (grid && 'MutationObserver' in window) {
      var mo = new MutationObserver(fixClientLinks);
      mo.observe(grid, { childList: true, subtree: true });
    }
  }
})();