---
group: Start
order: 10
nav: Choose a host
description: Terminals and browsers that render hotty surfaces
---

# Choose a host

A **host** is the terminal (or proxy) that parses `OSC 7279` sequences and renders surfaces. At startup, a hotty program probes the terminal for host support and falls back to plain character cells if none is present.

| Host | Platform | Rendering |
| --- | --- | --- |
| [hottyterm](#hottyterm) | macOS (Apple silicon), Linux (x86_64) | Native GPU compositing at display resolution |
| [Browser (xterm.js)](#a-browser) | Any web page using xterm.js | Sandboxed `<iframe>` per surface |
| [`hotty run`](#any-terminal-with-kitty-graphics) | Kitty, Ghostty, WezTerm (Kitty graphics) | Rasterized images (no text selection; fixed zoom) |

`hottyterm` and `xterm-addon-hotty` are independent implementations that both pass the host [conformance vectors](../conformance/README.md). `hotty run` reuses `hottyterm`'s `hotty-blitz` renderer.

### Version compatibility

A hotty 0.9 program requires a 0.9 host (or 0.8, as official hosts and SDKs negotiate both). If a host only supports an older incompatible version, the probe falls back cleanly to character-cell rendering.

## hottyterm

[hottyterm](https://github.com/neuroplastio/hottyterm) is a fork of [Ghostty](https://ghostty.org) with `hotty-blitz` built in. Surfaces render alongside terminal text with full zoom sharpness, theme matching, and selectable text. Typing in inputs, hovering, and scrolling happen locally in the terminal without round-tripping to the program.

```sh
brew install --cask neuroplastio/tap/hottyterm   # macOS (Apple silicon)
yay -S hottyterm-bin                             # Arch Linux (x86_64)
```

For other Linux distributions and Ghostty configuration options, see [Installing hottyterm](https://github.com/neuroplastio/hottyterm/blob/main/docs/install.md).

## A browser

[xterm-addon-hotty](https://github.com/neuroplastio/xterm-addon-hotty) adds hotty support to [xterm.js](https://xtermjs.org). Each surface renders in a sandboxed `<iframe>` aligned to the terminal's cell grid, working with both WebAssembly programs and remote PTYs over WebSockets.

```sh
npm install @neuroplastio/xterm-addon-hotty @xterm/xterm
```

[hotty.neuroplast.io](https://hotty.neuroplast.io) runs this way. See [Using the addon](https://github.com/neuroplastio/xterm-addon-hotty/blob/main/docs/usage.md) for setup and security options.

## Any terminal with kitty graphics

`hotty run` (from [hotty-blitz](https://github.com/neuroplastio/hotty-blitz)) is an experimental PTY proxy for terminals supporting the Kitty graphics protocol (Kitty, Ghostty, WezTerm, etc.). It intercepts `OSC 7279`, renders surfaces offscreen with Blitz, and forwards them as Kitty graphics images:

```sh
hotty run -- python3 examples/dash.py
hotty run -- ssh server program   # host runs locally; server needs nothing installed
```

Clicks, keys, and scrolling still reach surfaces, but rasterized images cannot be selected as text and blur when zoomed. `hotty run` is currently built from source; see [The polyfill](https://github.com/neuroplastio/hotty-blitz/blob/main/docs/polyfill.md).

## Without a host

In any other terminal—or when stdout is piped—the startup probe detects no host and SDKs automatically render plain text or character cells. See [Degrading](concepts/degrading.md) for details.
