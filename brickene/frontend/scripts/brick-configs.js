(() => {
  const frontend = window.BrickeneFrontend = window.BrickeneFrontend || {};
  const brickApiUrl = frontend.config?.brickApiUrl || (() => {
    const runtimeUrl = new URL(window.location.href);
    const renderApiUrl = runtimeUrl.searchParams.get("renderApiUrl") || "http://127.0.0.1:8765/graph/render";

    return runtimeUrl.searchParams.get("brickApiUrl")
      || (/\/graph\/render\/?$/.test(renderApiUrl)
        ? renderApiUrl.replace(/\/graph\/render\/?$/, "/bricks")
        : "http://127.0.0.1:8765/bricks");
  })();
  let serverDefinitions;
  let refreshSequence = 0;
  const pendingBrickIds = new Set();

  function readJsonSync(url) {
    const request = new XMLHttpRequest();

    request.open("GET", url, false);
    request.send();

    if (request.status !== 0 && (request.status < 200 || request.status >= 300)) {
      throw new Error(`Failed to load JSON from ${url}.`);
    }

    return JSON.parse(request.responseText);
  }

  function normalizeBrickPayload(payload) {
    if (!payload || typeof payload !== "object" || !Array.isArray(payload.bricks)) {
      return [];
    }

    return payload.bricks.filter((definition) => definition && typeof definition === "object");
  }

  function indexBrickDefinitions(definitions) {
    return definitions.reduce((indexedDefinitions, definition) => {
      indexedDefinitions[String(definition.id)] = definition;
      return indexedDefinitions;
    }, {});
  }

  function loadBrickDefinitions() {
    try {
      return indexBrickDefinitions(normalizeBrickPayload(readJsonSync(brickApiUrl)));
    } catch (error) {
      frontend.brickDefinitionsError = error instanceof Error
        ? error.message
        : "Failed to load brick definitions.";
      return {};
    }
  }

  async function refreshBrickDefinitions(brickId) {
    if (brickId) pendingBrickIds.add(brickId);
    const requestId = ++refreshSequence;

    try {
      const response = await fetch(brickApiUrl, {
        cache: "no-store",
        headers: { Accept: "application/json" },
      });
      const payload = await response.json().catch(() => ({}));
      if (requestId !== refreshSequence) return frontend.brickDefinitions;
      if (!response.ok || !Array.isArray(payload?.bricks)) {
        throw new Error(payload?.error || "Failed to load brick definitions.");
      }

      const definitions = indexBrickDefinitions(normalizeBrickPayload(payload));
      const localDefinitions = Object.fromEntries(Object.entries(frontend.brickDefinitions)
        .filter(([id]) => !Object.hasOwn(serverDefinitions, id)));
      const catalog = { ...localDefinitions, ...definitions };
      if (frontend.applyBrickCatalog) {
        frontend.applyBrickCatalog(catalog, pendingBrickIds, `${Date.now()}-${requestId}`);
      } else {
        frontend.brickDefinitions = catalog;
      }
      serverDefinitions = definitions;
      pendingBrickIds.clear();
      frontend.brickDefinitionsError = "";
      return catalog;
    } catch (error) {
      if (requestId !== refreshSequence) return frontend.brickDefinitions;
      throw error;
    }
  }

  async function storeBrickDefinition(definitionPayload) {
    const response = await fetch(brickApiUrl, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify({ definition: definitionPayload }),
    });
    const payload = await response.json().catch(() => ({}));

    if (!response.ok) {
      throw new Error(payload.error || "Failed to store the brick definition.");
    }

    return payload.definition;
  }

  try {
    serverDefinitions = loadBrickDefinitions();
    frontend.brickDefinitions = serverDefinitions;
    frontend.refreshBrickDefinitions = refreshBrickDefinitions;
    frontend.storeBrickDefinition = storeBrickDefinition;
  } catch (error) {
    console.error("Failed to load brick definitions.", error);
    frontend.brickDefinitions = {};
    frontend.brickDefinitionsError = error instanceof Error
      ? error.message
      : "Failed to load brick definitions.";
  }

  window.BrickeneCatalogEvents.subscribe(brickApiUrl, (brickId) => {
    void refreshBrickDefinitions(brickId).catch((error) => {
      frontend.setCanvasMessage?.(error instanceof Error ? error.message : "Failed to refresh brick definitions.");
    });
  });
})();
