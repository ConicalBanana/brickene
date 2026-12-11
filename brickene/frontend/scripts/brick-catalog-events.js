(() => {
  const type = "brickene:brick-catalog-updated";

  function catalogKey(apiUrl) {
    const url = new URL(apiUrl, window.location.href);
    url.pathname = url.pathname.replace(/\/+$/, "");
    return url.href;
  }

  function publish(apiUrl, brickId) {
    const message = {
      type,
      catalog: catalogKey(apiUrl),
      brickId: String(brickId),
      id: `${Date.now()}-${Math.random()}`,
    };
    // The opener may be an embedded editor in a different storage partition.
    if (window.opener && !window.opener.closed) {
      window.opener.postMessage(message, window.location.origin);
    }
    if (typeof BroadcastChannel === "function") {
      const channel = new BroadcastChannel(type);
      channel.postMessage(message);
      channel.close();
    }
  }

  function subscribe(apiUrl, onUpdate) {
    const catalog = catalogKey(apiUrl);
    const received = new Set();
    function receive(event) {
      const message = event.data;
      if (event.origin !== window.location.origin || message?.type !== type
          || message.catalog !== catalog || typeof message.brickId !== "string"
          || !message.brickId || typeof message.id !== "string" || received.has(message.id)) return;

      received.add(message.id);
      if (received.size > 32) received.delete(received.values().next().value);
      onUpdate(message.brickId);
    }

    window.addEventListener("message", receive);
    if (typeof BroadcastChannel === "function") {
      const channel = new BroadcastChannel(type);
      channel.addEventListener("message", receive);
    }
  }

  window.BrickeneCatalogEvents = { publish, subscribe };
})();
