// Drop-in guard: fixes malformed '/api/clients' URLs before they hit the server.
(function () {
  const _fetch = window.fetch;
  function sanitizeClientsUrl(url) {
    try {
      // Remove any absolute URL accidentally appended after the querystring
      url = url.replace(/(\?.*?)(https?:\/\/.*)$/,'$1');
      // If multiple '?', merge them with '&'
      const parts = url.split('?');
      if (parts.length > 2) url = parts[0] + '?' + parts.slice(1).join('&');

      const [path, qs = ""] = url.split('?');
      const rawPairs = qs.split('&').filter(Boolean);
      const params = new URLSearchParams();
      for (const pair of rawPairs) {
        const [k, vRaw = ""] = pair.split('=');
        let v = decodeURIComponent(vRaw);
        // sanitize specific params
        if (k === 'limit' || k === 'offset') {
          const m = String(v).match(/-?\d+/);
          v = m ? m[0] : (k === 'limit' ? '1000' : '0');
        }
        params.set(k, v);
      }
      // sensible defaults
      if (!params.has('limit')) params.set('limit', '1000');
      if (!params.has('offset')) params.set('offset', '0');

      return path + '?' + params.toString();
    } catch (e) {
      return url; // fallback
    }
  }

  window.fetch = function (input, init) {
    try {
      let url = (typeof input === 'string') ? input : (input && input.url) || '';
      if (typeof url === 'string' && url.startsWith('/api/clients')) {
        const fixed = sanitizeClientsUrl(url);
        if (typeof input === 'string') {
          input = fixed;
        } else {
          // Rebuild Request with fixed URL while preserving options
          input = new Request(fixed, input);
        }
      }
    } catch (_) {}
    return _fetch.call(this, input, init);
  };
})();
