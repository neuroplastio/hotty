<div align="center">

# hotty

**HTML over the TTY.**

A terminal program prints small HTML documents—**surfaces**—and the terminal lays them out and draws them inside rectangles of character cells. No JavaScript, no local server, no browser: everything travels in-band over `stdout`/`stdin`, so it works over a PTY and SSH, and falls back to plain text in standard terminals.

![hotty full screen in one terminal: the shell asks a form through askhot, plothot streams a chart, a metrics chart is hovered and pinned, a document scrolls, cards move in a feed, and an agent runs a diff, an approval and a load test.](demo.gif)

[![status: 0.12 draft](https://img.shields.io/badge/status-0.12%20draft-orange)](#status)
[![spec: CC BY 4.0](https://img.shields.io/badge/spec-CC%20BY%204.0-lightgrey)](LICENSE-CC-BY-4.0)
[![code: Apache-2.0](https://img.shields.io/badge/code-Apache--2.0-blue)](LICENSE-APACHE)

[Website](https://hotty.neuroplast.io) ·
[Docs](https://hotty.neuroplast.io/docs/) ·
[Specification](SPEC.md) ·
[Changes](CHANGES.md) ·
[Examples](examples/)

</div>

## Why hotty

Standard terminals only render monospace character cells. hotty adds a second primitive: a **surface**, an HTML/CSS document anchored to a rectangle of cells. The terminal lays it out and renders it at native resolution—proportional text, tables, form inputs, SVG, and images—while everything outside the surface stays ordinary terminal text. Clicks, input changes, and form submissions return to the program on `stdin`.

hotty is built around four constraints:

- **In-band.** Everything a surface needs travels on `stdout`. Nothing is fetched from disk or the network, so programs work identically locally, over SSH, and inside containers.
- **No JavaScript.** Surfaces contain no scripts. The program holds application state and handles every event; the terminal is purely the view.
- **Deltas, not redraws.** Updates target elements by `id`, so changing a live counter or chart point costs tens of bytes.
- **Graceful fallback.** Programs probe for a hotty host at startup and fall back to character cells when running in plain terminals or pipes.

See [How hotty works](docs/concepts/how-it-works.md) for a step-by-step walkthrough from startup query to click event.

## Status

**Version 0.12 (draft).** Pre-1.0 versions may introduce breaking changes (§15 of [SPEC.md](SPEC.md)). Version 0.12 is wire-incompatible with 0.11 for single-version peers; official hosts and SDKs support both 0.11 and 0.12. Highlights in 0.12 include local feedback, where the host moves what is dragged, pinched or scrolled while the hand moves and the program commits at the release, release policies such as coasting, snapping and dismissing, zoom bounds and snaps, and where and how fast a drag was let go. See [`CHANGES.md`](CHANGES.md) for details and upgrade notes.

Two independent host implementations pass the conformance suite:
[hotty-blitz](https://github.com/neuroplastio/hotty-blitz) (the native renderer inside `hottyterm`) and
[xterm-addon-hotty](https://github.com/neuroplastio/xterm-addon-hotty) (for xterm.js in browsers).

## Quick start

Install [**hottyterm**](https://github.com/neuroplastio/hottyterm), a Ghostty fork with native hotty support:

```sh
brew install --cask neuroplastio/tap/hottyterm   # macOS (Apple silicon)
yay -S hottyterm-bin                             # Arch Linux (x86_64)
```

Run an example inside it:

```sh
python3 examples/dash.py
```

To try hotty without installing anything, open [hotty.neuroplast.io](https://hotty.neuroplast.io)—the site itself is a single hotty program running in xterm.js via `xterm-addon-hotty`.

## Next steps

- **Run hotty apps:** [Choose a host](docs/hosts.md) (`hottyterm`, xterm.js, `hotty run`, or `plx`).
- **Build an app:** [Choose an SDK](docs/sdks.md) (Go + `hotty-surf`, TypeScript, Rust, Lua, or Python).
- **Learn the model:** Read the Concepts guides, starting with [How hotty works](docs/concepts/how-it-works.md).
- **Implement a host or SDK:** Read the [protocol specification](SPEC.md), [SDK design](SDK.md), [host design](HOST.md), and [conformance vectors](conformance/README.md).

## Repositories

| Repository | Description |
| --- | --- |
| `hotty` | Protocol specification, conformance vectors, docs, and reference Python client |
| [`hotty-surf`](https://github.com/neuroplastio/hotty-surf) | Go UI framework for hotty: `templ` components, 42 `surfui/*` widgets, `surfmd` Markdown, and automatic `surftui` cell fallback |
| [`hotty-go`](https://github.com/neuroplastio/hotty-go) | Go protocol SDK: wire codec, `hottyterm` for CLIs, `hottyedit`, `hottyvt`, and `hottytest` |
| [`hotty-ts`](https://github.com/neuroplastio/hotty-ts) | TypeScript SDK (`@neuroplastio/hotty`) for Node and Bun |
| [`hotty-rs`](https://github.com/neuroplastio/hotty-rs) | Rust SDK (`hotty` and `hotty-ratatui`) and host-side parser |
| [`hotty-lua`](https://github.com/neuroplastio/hotty-lua) | Lua 5.1 protocol library, `hotty.nvim` for Neovim, and `hotty.plx` for plx scripts |
| [`hottyterm`](https://github.com/neuroplastio/hottyterm) | Native desktop terminal (Ghostty + `hotty-blitz`) for macOS and Linux |
| [`hotty-blitz`](https://github.com/neuroplastio/hotty-blitz) | Rust HTML/CSS renderer (Dioxus Blitz) with a C ABI, plus the `hotty run` Kitty-graphics polyfill |
| [`xterm-addon-hotty`](https://github.com/neuroplastio/xterm-addon-hotty) | xterm.js addon rendering surfaces in sandboxed iframes |
| [hotty.neuroplast.io](https://hotty.neuroplast.io) | Website, interactive tour, and demo apps (one Go binary compiled to native and WebAssembly) |

## Repository layout

| Path | Contents |
| --- | --- |
| [`SPEC.md`](SPEC.md) | Wire protocol specification |
| [`SDK.md`](SDK.md) | Cross-language SDK design (components, options, defaults, naming) |
| [`HOST.md`](HOST.md) | Host conventions beyond the wire protocol (such as bundled fonts) |
| [`CHANGES.md`](CHANGES.md) | Version changelog and migration notes |
| [`docs/`](docs/) | Guides: hosts, SDKs, concepts, and glossary |
| [`conformance/`](conformance/README.md) | Data-driven conformance test vectors for hosts and SDKs |
| [`corpus/`](corpus/) | HTML/CSS test pages for host rendering coverage |
| [`examples/`](examples/) | Standalone example programs (card, dashboard, form, grid, game, menu) |
| [`clients/python/hotty.py`](clients/python/hotty.py) | Zero-dependency Python reference client implementing `SDK.md`; tested by `test_vectors.py` |

`examples/bubbros.py` requires fetching assets first via `scripts/bubbros-fetch.sh`.

## Changing the protocol

- **Wire changes** must update [`SPEC.md`](SPEC.md) and [`conformance/vectors.json`](conformance/vectors.json) together, with both host implementations passing the new vectors. Breaking changes require a version bump (§15).
- **Extensions** belong under a vendor prefix (§15) until adopted by a second implementation.

## Licence

- `SPEC.md` and documentation: [CC BY 4.0](LICENSE-CC-BY-4.0).
- Conformance vectors, corpus, examples, and reference client: [Apache-2.0](LICENSE-APACHE).
