# BRICKENE

<div align="center">

<a href="assets/images/logo.svg#gh-light-mode-only">
  <img src="assets/images/logo.svg#gh-light-mode-only" alt="Brickene logo" width="160">
</a>
<a href="assets/images/logo-dark.svg#gh-dark-mode-only">
  <img src="assets/images/logo-dark.svg#gh-dark-mode-only" alt="Brickene logo" width="160">
</a>

[![Build status](https://github.com/ConicalBanana/brickene/actions/workflows/build.yml/badge.svg?branch=main&event=push)](https://github.com/ConicalBanana/brickene/actions/workflows/build.yml)
[![Code style: ruff](https://img.shields.io/badge/code%20style-ruff-000000.svg)](https://github.com/astral-sh/ruff)
[![Semantic Versions](https://img.shields.io/badge/%20%20%F0%9F%93%A6%F0%9F%9A%80-semantic--versions-e10079.svg)](https://github.com/ConicalBanana/brickene/releases)
[![License](https://img.shields.io/github/license/ConicalBanana/brickene)](https://github.com/ConicalBanana/brickene/blob/main/LICENSE)

brickene – A visual editor for assembling molecules from reusable building blocks.

![Preview image](./assets/images/preview.png)

</div>

## Quick start

Install Brickene from the repository with Python 3.11 and npm. The Node Wizard uses the
locally installed [ReShiki](https://reshiki.com/) browser editor, which requires WebGPU or WebGL2.

```bash
conda create -n brickene python=3.11
conda activate brickene
python -m pip install poetry
make install
```

From the repository root, start the backend and frontend in separate terminals.

```bash
poetry run python -m brickene
```

```bash
python -m http.server 8081 --bind 127.0.0.1 --directory brickene/frontend
```

Open the [editor](http://127.0.0.1:8081/index.html). The backend reads built-in nodes from a
local `db.sqlite3` catalog. To use an existing system catalog at another path, pass
`--brick-db-path PATH` to the backend command.

### Keyboard shortcuts

These shortcuts work when the canvas has focus.

- `Q` while hovering over a port opens the port command panel.
- `Shift+Q` opens the canvas node command panel.
- `Delete` or `Backspace` deletes selected nodes and edges.
- `Cmd/Ctrl+A` selects all nodes and edges.
- `Cmd/Ctrl+C` copies selected nodes and edges.
- `Cmd/Ctrl+V` pastes copied nodes and edges.

Default keybindings map a `key` to a command ID, with optional `when`, `args`,
and `repeat` fields. Use `Mod` for Cmd
on macOS and Ctrl elsewhere, brackets for a physical key such as `[Digit1]`,
and a space between strokes for a chord. The `when` clause supports context
keys such as `canvasFocus`, `inputFocus`, and `portHovered`, with `!`, `&&`,
`||`, and parentheses. [Default keybindings](brickene/frontend/shortcuts.json)

From the editor console, the following replaces your custom rules for this
origin. A leading `-` on a command removes its binding for the given key.

```js
const { keybindings } = window.BrickeneFrontend;
keybindings.setUser([
  { key: "Mod+z", command: "-graph.undo" },
  { key: "Mod+k Mod+u", command: "graph.undo", when: "canvasFocus" },
]);
```

Use `keybindings.getUser()` to read the saved rules, `keybindings.list()` to
inspect the current bindings in precedence order, and `keybindings.listConflicts()`
to find overlapping keys or chord prefixes in the current context. Use
`keybindings.setUser([])` to restore the defaults. Frontend features can add commands with
`registerCommand({ id, title, run })` and bind them with `keybindings.register()`.
Both registration methods return a function that removes the registration.

### Development commands

- `make format` formats Python code and applies Ruff fixes.
- `make check-codestyle` checks Python formatting and lint rules with Ruff.
- `make test` runs the tests and generates coverage reports.
- `make lint` runs the tests and style checks.
- `make cleanup` removes caches and build artifacts.

Browser tests need Playwright with Chromium and a running frontend and backend.
The [build workflow](.github/workflows/build.yml) shows how CI installs these dependencies
and creates a test catalog.

## 🛡 License

Brickene is licensed under the [MIT License](LICENSE).

## 📃 Citation

```bibtex
@misc{brickene,
  title = {brickene – A visual editor for assembling molecules from reusable building blocks.},
  year = {2026},
  howpublished = {\url{https://github.com/ConicalBanana/brickene}}
}
```

## Acknowledgement

- This project was generated with [P3G](https://github.com/Undertone0809/P3G)

- Some vectors and icons are shared by [SVG Repo](https://www.svgrepo.com)
