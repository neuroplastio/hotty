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

The official SDKs negotiate 0.11, 0.12 and 0.13. In a 0.13 session, check for `motion` before using a stage and `cells` before binding a region of live terminal output. If a host only supports an older version, such as 0.10, the probe falls back cleanly to character-cell rendering. A host that moves dragged elements itself lists the `feedback` feature ([Local feedback](concepts/pointers.md#local-feedback)).

### Touch, touchpads and pens

hotty reports the kind of pointer, a drag per finger, two-finger gestures, and the wheel in pixels ([Pointers and touch](concepts/pointers.md)). What each host does with them depends on its platform:

| | hottyterm on Linux (GTK) | hottyterm on macOS | Browser (xterm.js) |
| --- | --- | --- | --- |
| Touchscreen | each finger on its own, gestures | — (no touchscreen Macs) | each finger on its own, gestures |
| Touchpad pinch | a gesture, `pointer` `"mouse"` | a gesture (magnify and rotate), untested | Ctrl with the wheel, as the browser reports it |
| Touchpad scroll | `wheel` with `precise`, from GTK's scroll events | `wheel` with `precise` and the trackpad's phases, untested | `wheel`, `precise` guessed as browsers do |
| Pen | `pointer` `"pen"` | `pointer` `"pen"` for a tablet's pen, untested | `pointer` `"pen"` |
| `pointer` and `hover` media | from the seat's devices | a trackpad's: `fine`, `hover` | the browser's own |

On macOS, the trackpad and pen support is built but has not yet been tried on a Mac.

## hottyterm

[hottyterm](https://github.com/neuroplastio/hottyterm) is a fork of [Ghostty](https://ghostty.org) with `hotty-blitz` built in. Surfaces render alongside terminal text with full zoom sharpness, theme matching, and selectable text. Typing in inputs, hovering, and scrolling happen locally in the terminal without round-tripping to the program. On Linux it takes touchscreens and touchpad pinches; on macOS, trackpad scrolls and pinches (not yet tried on a Mac).

```sh
brew install --cask neuroplastio/tap/hottyterm   # macOS (Apple silicon)
yay -S hottyterm-bin                             # Arch Linux (x86_64)
```

For other Linux distributions and Ghostty configuration options, see [Installing hottyterm](https://github.com/neuroplastio/hottyterm/blob/main/docs/install.md).

## A browser

[xterm-addon-hotty](https://github.com/neuroplastio/xterm-addon-hotty) adds hotty support to [xterm.js](https://xtermjs.org). Each surface renders in a sandboxed `<iframe>` aligned to the terminal's cell grid, working with both WebAssembly programs and remote PTYs over WebSockets. On a phone or tablet, each finger drags on its own and two fingers make gestures. A touchpad's pinch reaches the page as Ctrl with the wheel, so a canvas hears it as a `wheel` event, not a gesture.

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

Clicks, keys, and scrolling still reach surfaces, but rasterized images cannot be selected as text and blur when zoomed. The terminal underneath reports only a mouse, so programs get no fingers or gestures there, and the wheel comes in notches. `hotty run` is currently built from source; see [Try it](https://github.com/neuroplastio/hotty-blitz#try-it).

## Without a host

In any other terminal—or when stdout is piped—the startup probe detects no host and SDKs automatically render plain text or character cells. See [Degrading](concepts/degrading.md) for details.
