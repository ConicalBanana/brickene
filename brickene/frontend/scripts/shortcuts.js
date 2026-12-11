(() => {
  const frontend = window.BrickeneFrontend;
  const STORAGE_KEY = "brickene.keybindings.v1";
  const CHORD_TIMEOUT_MS = 1500;
  const MODIFIERS = ["ctrl", "meta", "alt", "shift"];
  const modifierNames = new Map([
    ["ctrl", "ctrl"], ["cmd", "meta"], ["meta", "meta"], ["alt", "alt"], ["shift", "shift"],
    ["mod", frontend.platform.isMacOS ? "meta" : "ctrl"],
  ]);
  const legacyCommands = new Map(Object.entries({
    selectAll: "graph.selectAll",
    copySelection: "graph.copySelection",
    pasteSelection: "graph.pasteSelection",
    undo: "graph.undo",
    redo: "graph.redo",
    deleteSelected: "graph.deleteSelection",
    copySmiles: "graph.copySmiles",
    openPortCommand: "canvas.openPortCommand",
    openCanvasNodeCommand: "canvas.openNodeCommand",
    createNode: "canvas.createNode",
    createNodeOnPort: "canvas.createNodeOnPort",
    createNodeOnCanvas: "canvas.createNodeOnCanvas",
  }));
  const contextKeys = new Set(Object.keys(frontend.getShortcutContext()));
  const runtimeBindings = [];
  let defaults = [];
  let userBindings = [];
  let userConfiguration = "[]";
  let activeBindings = [];
  let hostKeyHandler;
  let chord;
  let chordTimer;
  let initialization;

  function compileWhen(expression) {
    if (expression === undefined) expression = "!controlFocus";
    if (typeof expression !== "string") throw new TypeError("when must be a string.");
    const tokens = expression.match(/&&|\|\||[!()]|[a-zA-Z][a-zA-Z0-9]*/g) || [];
    if (tokens.join("") !== expression.replace(/\s/g, "")) {
      throw new Error(`Invalid when clause: ${expression}`);
    }
    let index = 0;

    function parseTerm() {
      const token = tokens[index++];
      if (token === "!") {
        const term = parseTerm();
        return (context) => !term(context);
      }
      if (token === "(") {
        const group = parseOr();
        if (tokens[index++] === ")") return group;
      }
      if (token === "true") return () => true;
      if (token === "false") return () => false;
      if (contextKeys.has(token)) return (context) => context[token];
      throw new Error(`Invalid when clause: ${expression}`);
    }

    function parseAnd() {
      const terms = [parseTerm()];
      while (tokens[index] === "&&") {
        index += 1;
        terms.push(parseTerm());
      }
      return (context) => terms.every((term) => term(context));
    }

    function parseOr() {
      const terms = [parseAnd()];
      while (tokens[index] === "||") {
        index += 1;
        terms.push(parseAnd());
      }
      return (context) => terms.some((term) => term(context));
    }

    const matches = parseOr();
    if (index !== tokens.length) throw new Error(`Invalid when clause: ${expression}`);
    return { matches, signature: tokens.join("") };
  }

  function parseKey(sequence) {
    if (typeof sequence !== "string" || !sequence.trim()) {
      throw new TypeError("A keybinding requires a key.");
    }
    return sequence.trim().toLowerCase().split(/\s+/).map((stroke) => {
      const parts = stroke.split("+");
      const key = parts.pop();
      const modifiers = MODIFIERS.map(() => false);
      for (const part of parts) {
        const index = MODIFIERS.indexOf(modifierNames.get(part));
        if (index < 0 || modifiers[index]) throw new Error(`Invalid modifier in ${sequence}`);
        modifiers[index] = true;
      }
      if (!key || modifierNames.has(key) || !/^(?:[^\s[\]]|[a-z][a-z0-9]*|\[[a-z][a-z0-9]*\])$/.test(key)) {
        throw new Error(`Invalid key in ${sequence}`);
      }
      const physical = key.startsWith("[");
      return { key: physical ? key.slice(1, -1) : key, physical, modifiers };
    });
  }

  function compileRule(rule, source) {
    const { key, command, when, args, repeat = false } = rule;
    if (typeof command !== "string" || !command.trim() || typeof repeat !== "boolean") {
      throw new TypeError("A keybinding requires a command and an optional boolean repeat value.");
    }
    const remove = command.startsWith("-");
    const id = remove ? command.slice(1) : command;
    if (remove && source !== "user") throw new Error("Only user bindings can remove a keybinding.");
    if (!id.trim()) throw new Error("A removal rule requires a command id.");
    return {
      key, command: id, when, args, repeat, source, remove,
      steps: parseKey(key), condition: compileWhen(when),
    };
  }

  function compileLegacyRule(rule, source) {
    const command = legacyCommands.get(rule.action);
    const keys = Array.isArray(rule.keys) ? rule.keys : [rule.keys];
    const when = "canvasFocus";
    const args = rule.action.startsWith("createNode") ? { brickId: rule.args } : rule.args;
    const primary = frontend.platform.isMacOS ? "meta" : "ctrl";
    const modifiers = MODIFIERS.map((name) => {
      if (name === primary) return rule.metaOrCtrl ?? null;
      return rule[name] ?? null;
    });
    const logicalKeys = keys.map((key) => key === " " ? "Space" : key);
    return logicalKeys.map((key) => {
      const binding = compileRule({ key, command, when, args, repeat: true }, source);
      binding.steps[0].modifiers = modifiers;
      return binding;
    });
  }

  function compileRules(rules, source) {
    if (!Array.isArray(rules)) throw new TypeError("Keybindings must be an array.");
    return rules.flatMap((rule, index) => {
      try {
        return rule && typeof rule.action === "string"
          ? compileLegacyRule(rule, source)
          : [compileRule(rule, source)];
      } catch (error) {
        throw new Error(`Keybinding ${index + 1}: ${error.message}`);
      }
    });
  }

  function cancelChord() {
    clearTimeout(chordTimer);
    chord = null;
  }

  function rebuildBindings() {
    const removals = userBindings.filter((rule) => rule.remove);
    const contributed = [...defaults, ...runtimeBindings].filter((binding) => !removals.some((rule) => (
      rule.command === binding.command
      && (rule.when === undefined || rule.condition.signature === binding.condition.signature)
      && JSON.stringify(rule.steps) === JSON.stringify(binding.steps)
    )));
    activeBindings = contributed.concat(userBindings.filter((rule) => !rule.remove)).reverse();
    cancelChord();
  }

  function registerKeybinding(rule) {
    const binding = compileRule(rule, "runtime");
    runtimeBindings.push(binding);
    rebuildBindings();
    return () => {
      const index = runtimeBindings.indexOf(binding);
      if (index === -1) return;
      runtimeBindings.splice(index, 1);
      rebuildBindings();
    };
  }

  function setUserKeybindings(rules) {
    const serialized = JSON.stringify(rules);
    const compiled = compileRules(JSON.parse(serialized), "user");
    window.localStorage.setItem(STORAGE_KEY, serialized);
    userConfiguration = serialized;
    userBindings = compiled;
    rebuildBindings();
  }

  function matchesStroke(stroke, event) {
    const key = event.key === " " ? "space" : event.key.toLowerCase();
    return (stroke.physical ? event.code.toLowerCase() : key) === stroke.key
      && stroke.modifiers.every((required, index) => (
        required === null || required === Boolean(event[`${MODIFIERS[index]}Key`])
      ));
  }

  function describeBinding({ key, command, when, args, repeat, source }) {
    return { key, command, when, args, repeat, source };
  }

  function listConflicts(context = frontend.getShortcutContext()) {
    const applicable = activeBindings.filter((binding) => binding.condition.matches(context)
      && frontend.canExecuteCommand(binding.command, binding.args, context));

    return applicable.flatMap((preferred, index) => applicable.slice(index + 1)
      .filter((other) => {
        const sharedLength = Math.min(preferred.steps.length, other.steps.length);
        return preferred.steps.slice(0, sharedLength).every((first, offset) => {
          const second = other.steps[offset];
          return first.key === second.key && first.physical === second.physical
            && first.modifiers.every((modifier, index) => (
              modifier === null || second.modifiers[index] === null || modifier === second.modifiers[index]
            ));
        });
      })
      .map((other) => ({ preferred: describeBinding(preferred), other: describeBinding(other) })));
  }

  function findMatches(bindings, index, event, context) {
    return bindings.filter((binding) => (
      matchesStroke(binding.steps[index], event)
      && binding.condition.matches(context)
      && frontend.canExecuteCommand(binding.command, binding.args, context)
    ));
  }

  function dispatchKeybinding(event, context) {
    if (chord && event.key === "Escape") {
      cancelChord();
      event.preventDefault();
      return true;
    }
    if (chord && event.repeat) {
      event.preventDefault();
      return true;
    }

    let index = chord?.index ?? 0;
    let matches = findMatches(chord?.bindings || activeBindings, index, event, context);
    if (chord && !matches.length) {
      index = 0;
      matches = findMatches(activeBindings, index, event, context);
    }
    cancelChord();
    const binding = matches[0];
    if (!binding) return false;

    event.preventDefault();
    if (event.repeat && !binding.repeat) return true;
    if (binding.steps.length > index + 1) {
      chord = { bindings: matches.filter((rule) => rule.steps.length > index + 1), index: index + 1 };
      chordTimer = setTimeout(cancelChord, CHORD_TIMEOUT_MS);
      return true;
    }

    // Start the command in this event so clipboard commands retain user activation.
    try {
      Promise.resolve(frontend.executeCommand(binding.command, binding.args, context))
        .catch((error) => console.error(`[shortcuts] ${binding.command}:`, error));
    } catch (error) {
      console.error(`[shortcuts] ${binding.command}:`, error);
    }
    return true;
  }

  async function loadDefaults() {
    try {
      const response = await fetch("./shortcuts.json");
      if (!response.ok) throw new Error(`HTTP ${response.status}`);
      defaults = compileRules(await response.json(), "default");
      rebuildBindings();
      return true;
    } catch (error) {
      console.warn("[shortcuts] Could not load defaults:", error);
      return false;
    }
  }

  function initialize({ onKeydown, onKeyup, onFocusChange, onReset }) {
    if (initialization) return initialization;
    try {
      const saved = window.localStorage.getItem(STORAGE_KEY);
      if (saved !== null) {
        userBindings = compileRules(JSON.parse(saved), "user");
        userConfiguration = saved;
      }
    } catch (error) {
      console.warn("[shortcuts] Could not load user keybindings:", error);
    }
    rebuildBindings();

    document.addEventListener("keydown", (event) => {
      if (event.defaultPrevented || event.isComposing || event.keyCode === 229
          || event.getModifierState("AltGraph") || event.key === "Dead") {
        cancelChord();
        return;
      }
      if (["Alt", "Control", "Meta", "Shift"].includes(event.key)) return;

      const context = frontend.getShortcutContext(event.composedPath()[0]);
      if (hostKeyHandler?.(event, context)) {
        cancelChord();
        return;
      }
      if (!dispatchKeybinding(event, context)) onKeydown(event, context);
    });
    document.addEventListener("keyup", onKeyup);
    document.addEventListener("focusin", (event) => {
      cancelChord();
      onFocusChange(frontend.getShortcutContext(event.composedPath()[0]));
    });
    function reset() {
      cancelChord();
      onReset();
    }
    window.addEventListener("blur", reset);
    document.addEventListener("visibilitychange", () => {
      if (document.hidden) reset();
    });
    initialization = loadDefaults();
    return initialization;
  }

  frontend.keybindings = {
    initialize,
    register: registerKeybinding,
    setUser: setUserKeybindings,
    getUser: () => JSON.parse(userConfiguration),
    list: () => activeBindings.map(describeBinding),
    listConflicts,
    setHostKeyHandler(handler) { hostKeyHandler = handler; },
  };
})();
