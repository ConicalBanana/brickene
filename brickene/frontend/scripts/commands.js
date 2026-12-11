(() => {
  const frontend = window.BrickeneFrontend;
  const commands = new Map();

  function registerCommand({ id, title, run, isEnabled = () => true }) {
    if (typeof id !== "string" || !id || typeof title !== "string"
        || typeof run !== "function" || typeof isEnabled !== "function") {
      throw new TypeError("A command requires an id, title, and run function.");
    }
    if (commands.has(id)) {
      throw new Error(`Command already registered: ${id}`);
    }

    const command = { id, title, run, isEnabled };
    commands.set(id, command);
    return () => {
      if (commands.get(id) === command) commands.delete(id);
    };
  }

  function canExecuteCommand(id, args, context = frontend.getShortcutContext()) {
    return Boolean(commands.get(id)?.isEnabled(args, context));
  }

  function executeCommand(id, args, context = frontend.getShortcutContext()) {
    const command = commands.get(id);
    if (!command) throw new Error(`Unknown command: ${id}`);
    if (command.isEnabled(args, context)) return command.run(args, context);
  }

  frontend.registerCommand = registerCommand;
  frontend.canExecuteCommand = canExecuteCommand;
  frontend.executeCommand = executeCommand;
  frontend.listCommands = () => Array.from(commands.values(), ({ id, title }) => ({ id, title }));
})();
