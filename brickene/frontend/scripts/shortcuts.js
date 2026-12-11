(() => {
  const frontend = window.BrickeneFrontend;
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

  function compileLegacyRule(rule, source, compileRule) {
    const command = legacyCommands.get(rule.action);
    const keys = Array.isArray(rule.keys) ? rule.keys : [rule.keys];
    const when = "canvasFocus";
    const args = rule.action.startsWith("createNode") ? { brickId: rule.args } : rule.args;
    const primary = frontend.platform.isMacOS ? "meta" : "ctrl";
    const modifiers = ["ctrl", "meta", "alt", "shift"].map((name) => {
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


  const keybindings = window.createKeybindings({
    storageKey: "brickene.keybindings.v1",
    getContext: frontend.getShortcutContext,
    canExecute: frontend.canExecuteCommand,
    execute: frontend.executeCommand,
    compileLegacyRule,
  });
  let initialization;
  let hostKeyHandler;
  let resetHostKeys = () => {};

  function initialize({ onKeydown, onKeyup, onFocusChange, onReset }) {
    if (initialization) return initialization;
    keybindings.restoreUser();

    document.addEventListener("keydown", (event) => {
      if (event.defaultPrevented || event.isComposing || event.keyCode === 229
          || event.getModifierState("AltGraph") || event.key === "Dead") {
        keybindings.reset();
        resetHostKeys();
        return;
      }
      if (["Alt", "Control", "Meta", "Shift"].includes(event.key)) return;

      const context = frontend.getShortcutContext(event.composedPath()[0]);
      if (hostKeyHandler?.(event, context)) {
        keybindings.reset();
        return;
      }
      if (!keybindings.handleKeydown(event, context)) onKeydown(event, context);
    });
    document.addEventListener("keyup", onKeyup);
    document.addEventListener("focusin", (event) => {
      keybindings.reset();
      resetHostKeys();
      onFocusChange(frontend.getShortcutContext(event.composedPath()[0]));
    });
    function reset() {
      keybindings.reset();
      resetHostKeys();
      onReset();
    }
    window.addEventListener("blur", reset);
    document.addEventListener("visibilitychange", () => {
      if (document.hidden) reset();
    });
    initialization = keybindings.loadDefaults("./shortcuts.json");
    return initialization;
  }

  frontend.keybindings = {
    initialize,
    register: keybindings.register,
    setUser: keybindings.setUser,
    getUser: keybindings.getUser,
    list: keybindings.list,
    listConflicts: keybindings.listConflicts,
    setHostKeyHandler(handler, reset = () => {}) {
      hostKeyHandler = handler;
      resetHostKeys = reset;
    },
  };
})();
