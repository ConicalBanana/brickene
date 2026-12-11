# brickene

<div align="center">

[![Build status](https://github.com/ConicalBanana/brickene/workflows/build/badge.svg?branch=main&event=push)](https://github.com/ConicalBanana/brickene/actions?query=workflow%3Abuild)
[![Python Version](https://img.shields.io/pypi/pyversions/brickene.svg)](https://pypi.org/project/brickene/)
[![Dependencies Status](https://img.shields.io/badge/dependencies-up%20to%20date-brightgreen.svg)](https://github.com/ConicalBanana/brickene/pulls?utf8=%E2%9C%93&q=is%3Apr%20author%3Aapp%2Fdependabot)
[![Code style: ruff](https://img.shields.io/badge/code%20style-ruff-000000.svg)](https://github.com/astral-sh/ruff)
[![Pre-commit](https://img.shields.io/badge/pre--commit-enabled-brightgreen?logo=pre-commit&logoColor=white)](https://github.com/ConicalBanana/brickene/blob/main/.pre-commit-config.yaml)
[![Semantic Versions](https://img.shields.io/badge/%20%20%F0%9F%93%A6%F0%9F%9A%80-semantic--versions-e10079.svg)](https://github.com/ConicalBanana/brickene/releases)
[![License](https://img.shields.io/github/license/ConicalBanana/brickene)](https://github.com/ConicalBanana/brickene/blob/main/LICENSE)
![Coverage Report](assets/images/coverage.svg)

brickene – Building block-based molecule drawing software

![Preview image](./assets/images/preview.png)

</div>

## Quick start

Conda package manager is recommended. Create a conda environment.

```bash
conda create -n brickene python==3.11
```

Activate conda environment and install poetry

```bash
conda activate brickene
pip install poetry
```

Then you can install `brickene` using the following comamnd:

```bash
make install
```

You could open frontend+backend using the quick-start script:

```bash
./start.sh
```

### Keyboard shortcut

- `Q` when cursor is on a port: Create a new node from a port.
- `Delete`: Delete a selected node/edge.
- `shift + Q`: Create a new node on the canvas.
- `CMD/Ctrl + A`: Select all node.
- `CMD/Ctrl + C`: Copy selected node(s) and edge(s).
- `CMD/Ctrl + V`: Paste selected node(s) and edge(s).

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

### Makefile usage

[`Makefile`](https://github.com/ConicalBanana/brickene/blob/main/Makefile) contains a lot of functions for faster development.


<details>
<summary>Install all dependencies and pre-commit hooks</summary>
<p>

Install requirements:

```bash
make install
```

Pre-commit hooks coulb be installed after `git init` via

```bash
make pre-commit-install
```

</p>
</details>

<details>
<summary>Codestyle and type checks</summary>
<p>

Automatic formatting uses `ruff`.

```bash
make format
```

Codestyle checks only, without rewriting files:

```bash
make check-codestyle
```

> Note: `check-codestyle` uses `ruff` and `darglint` library

</p>
</details>

<details>
<summary>Code security</summary>
<p>

> If this command is not selected during installation, it cannnot be used.

```bash
make check-safety
```

This command launches `Poetry` integrity checks as well as identifies security issues with `Safety` and `Bandit`.

```bash
make check-safety
```

</p>
</details>

<details>
<summary>Tests with coverage badges</summary>
<p>

Run `pytest`

```bash
make test
```

</p>
</details>

<details>
<summary>All linters</summary>
<p>

Of course there is a command to run all linters in one:

```bash
make lint
```

the same as:

```bash
make check-codestyle && make test && make check-safety
```

</p>
</details>

<details>
<summary>Cleanup</summary>
<p>
Delete pycache files

```bash
make pycache-remove
```

Remove package build

```bash
make build-remove
```

Delete .DS_STORE files

```bash
make dsstore-remove
```

Remove .mypycache

```bash
make mypycache-remove
```

Or to remove all above run:

```bash
make cleanup
```

</p>
</details>

## 🛡 License

[![License](https://img.shields.io/github/license/ConicalBanana/brickene)](https://github.com/ConicalBanana/brickene/blob/main/LICENSE)

This project is licensed under the terms of the `MIT` license. See [LICENSE](https://github.com/ConicalBanana/brickene/blob/main/LICENSE) for more details.

## 📃 Citation

```bibtex
@misc{brickene,
  author = {none},
  title = {brickene – A flow-graph based visual builder for block-assembled organic molecules.},
  year = {2026},
  publisher = {GitHub},
  journal = {GitHub repository},
  howpublished = {\url{https://github.com/ConicalBanana/brickene}}
}
```

## Credits 

## [![🚀 Your next Python package needs a bleeding-edge project structure.](https://img.shields.io/badge/P3G-%F0%9F%9A%80-brightgreen)](https://github.com/Undertone0809/python-package-template)

- This project was generated with [P3G](https://github.com/Undertone0809/P3G)

- Some vectors and icons are shared by [SVG Repo](https://www.svgrepo.com)
