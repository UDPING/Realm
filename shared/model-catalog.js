// Runs in the isolated copy's renderer. Codex exposes its local model query
// through the desktop app scope. Keep the workspace auth and other queries intact.
async function applyModelCatalog(catalog, accountId) {
  if (!window.realmModelCatalog) {
    const entry = [...document.querySelectorAll('script[type="module"][src*="/assets/"]')].at(-1);
    if (!entry) return 0;
    const runtime = (await import(entry.src)).__webpack_require__;
    if (typeof runtime !== 'function') return 0;
    let client, host;
    try {
      client = runtime('wZGO').A.scope?.queryClient;
      host = runtime('kfGJ').fI;
    } catch {
      return 0;
    }
    if (!client?.getQueryCache || !host) return 0;

    const state = { catalog: null };
    const cache = client.getQueryCache();
    const localQuery = query => {
      const [kind, action, hostId, authMethod] = query.queryKey;
      return kind === 'models' && action === 'list' && hostId === host && authMethod === 'chatgpt';
    };
    function apply(query) {
      if (!state.catalog || !localQuery(query)) return;
      if (JSON.stringify(query.state.data) !== state.signature) {
        client.setQueryData(query.queryKey, state.catalog);
      }
    }
    cache.subscribe(event => {
      if (event.type === 'added' || event.type === 'updated') queueMicrotask(() => apply(event.query));
    });
    window.realmModelCatalog = {
      update(next) {
        state.catalog = next;
        state.signature = JSON.stringify(next);
        const queries = cache.findAll({ predicate: localQuery });
        queries.forEach(apply);
        return queries.length;
      }
    };
  }
  const count = window.realmModelCatalog.update(catalog);
  window.realmModelCatalog.accountId = accountId;
  return count;
}
