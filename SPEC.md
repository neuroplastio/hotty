---
group: Reference
order: 10
nav: Protocol
description: the hotty protocol, version 0.13
path: protocol
---

# hotty — HTML over the TTY

    Version:  0.13
    Status:   Draft. Versions 0.x may change incompatibly (§15).
    Licence:  CC BY 4.0 (this document); the conformance vectors are
              Apache-2.0.

## Abstract

hotty lets a program running in a terminal show **surfaces**: small HTML
documents drawn by the terminal into rectangles of cells, the way the kitty
graphics protocol places images. The program sends markup and deltas
in-band, as escape sequences in its ordinary output, so it works over a pty,
over SSH and through anything else that carries a terminal's bytes. The
terminal lays the markup out, draws it, and handles focus, typing and hover
itself. What the user does comes back to the program as events on its input.

There is no script and no network. The program is the application: it holds
the state and decides what every event means. The terminal is the view. A
surface can do nothing the program did not send it, and can learn nothing
the program did not give it.

![The hotty website's demo, full screen in a host in the browser: the web shell runs `sh deploy.sh`, whose
askhot questions — a choice, a text field, a confirmation, a form — are
surfaces the program hears; a chart streams from a pipe; a metrics chart is
hovered for its values, a moment pinned and a heatmap shown; a document
scrolls a row at a time, with a table, code and an SVG diagram in it; cards,
images and charts scroll in a feed; and an agent's transcript, diff, approval
and load test follow.](demo.gif)

*The hotty website, [hotty.neuroplast.io](https://hotty.neuroplast.io),
running in a host in the browser. Every
surface — the askhot questions, the charts, the table, the diagram, the cards,
the diff, the approval — is HTML the program sent in-band, in the terminal's
own output; the cells around them are the program's too.*

## Contents

1. Introduction
2. Conventions
3. The envelope
4. Detection and capabilities
5. Surfaces
6. Deltas
7. Resources
8. The host stylesheet
9. Events
10. Keyboard and focus
11. Text
12. Security
13. Limits
14. Degradation
15. Versioning and extensions
16. Conformance

Appendices: A. Examples · B. Rationale · C. Prior art

---

## 1. Introduction

A terminal program has cells: monospace characters with a few
attributes. hotty adds a second kind of output: a **surface**, one HTML
document, placed on a rectangle of cells. Inside it the host lays out and draws
the document at the terminal's own resolution, with proportional type,
tables, form controls, SVG and images. Outside it, everything stays a
terminal.

hotty is designed around four constraints:

- **In-band.** Everything a surface needs travels in the program's output
  stream. Nothing is loaded from files or the network, so a program behaves
  the same locally, over SSH and inside a container.
- **The program is the application.** Surfaces have no script. The program
  changes the document with deltas and hears about events. It never runs
  code in the terminal.
- **Degradable.** A program asks whether the terminal is a hotty host before
  using it, and paints ordinary text when it is not. Terminals that are not
  hosts ignore hotty sequences.
- **Cheap to update.** Changes are deltas addressed by element id, so a
  program changing one number sends a few bytes, and a host repaints what
  changed.

### Non-goals

hotty is not a web browser in a terminal:
- it has no URLs to visit;
- it loads nothing remotely;
- it runs no JavaScript or WebAssembly;
- it has no cookies or storage.

It is also not a replacement for cell-based TUIs: surfaces sit beside
terminal text, and a program can use both.

## 2. Conventions

The key words **MUST**, **MUST NOT**, **SHOULD**, **SHOULD NOT** and **MAY**
are to be interpreted as described in RFC 2119 and RFC 8174 when, and only
when, they appear in bold.

- **Program**: the process whose output the terminal displays.
- **Host**: whatever renders hotty for that program. Usually the terminal
  emulator itself. It can also be a pty shim between the program and a
  terminal (a *polyfill*; §14). A multiplexer between a program and a
  terminal either is a host itself, or passes hotty through and keeps
  placements consistent with its own screen and scrollback. What answers a
  program's query is its host: one that passes hotty through and answers
  it lists in `features` (§4) only the features it knows and carries
  whole, every key, command and event each brings, and leaves out the
  rest, a feature added after it was written included.
- **Session**: a program's connection to a host, from the first hotty command
  until a full reset or the end of the program's output.
- **Surface**, **resource**, **delta**, **event**: §5, §7, §6 and §9.
- `ESC` is 0x1B, `BEL` 0x07, `ST` the two bytes `ESC \`. `CSI` is `ESC [`.
- **CSS pixel**: CSS's reference pixel. A host's **scale** is device pixels
  per CSS pixel.

## 3. The envelope

### 3.1 Sequences

Every hotty message, in both directions, is an operating system command:

```
ESC ] 7279 ; <control> [ ; <payload> ] ST
```

- **7279** is the ASCII codes of `H` and `O`.
- A host **MUST** also accept `BEL` as the terminator. Hosts send `ST`.
- A terminal that is not a hotty host ignores the sequence, as it ignores any
  OSC it does not know. That is what makes hotty safe to try (§4).

### 3.2 Control

`<control>` is a list of `key=value` pairs separated by `:`.

```
control = pair *( ":" pair )
pair    = key "=" value
key     = ALPHA *( ALPHA / DIGIT / "-" / "_" )
value   = *( %x20-39 / %x3C / %x3E-7E )    ; printable ASCII except ":" ";" "="
```

- A key appears at most once.
- A host **MUST** ignore keys it does not know (§15).
- **A value is printable ASCII.** Whoever sends one, a host or a program,
  **MUST** replace each character a value may not hold with `_`: `:`, `;`,
  `=`, a control character, and any character outside ASCII. It replaces
  each Unicode code point with one `_`, and each byte that is not UTF-8 with
  one `_`. An element whose id is `café` is reported as `t=caf_`, so a
  program that needs its ids back gives them in ASCII.

### 3.3 Payload

`<payload>` is the command's body, **base64** encoded (RFC 4648, standard
alphabet).
- Hosts **MUST** accept base64 with or without padding, and ignore
  whitespace in it.
- A program **MAY** compress a body with zlib (RFC 1950) before encoding
  it, and mark it `o=z`. A host **MUST NOT** compress what it sends (replies
  and events), so a program needs no zlib to read them.
- An empty body is sent as nothing, and the `;` before it may then be
  omitted.
- **A document is UTF-8** (RFC 3629), the whole body once its chunks are
  joined and any `o=z` undone (§3.4). A host answers one that is not,
  anywhere in it, with `EINVAL`, and applies nothing: no surface is made,
  and one that has a document keeps it. It does not repair the bytes, as by
  putting U+FFFD in their place.
- **Bodies with fields are msgpack**
  ([MessagePack](https://github.com/msgpack/msgpack/blob/master/spec.md)).
  The body of a reply (§3.6, §4) or an event (§9) is one msgpack map, with
  nothing after it, and so are a program's motion plans (§5.6),
  deltas (§6.1), touch areas (§9.6), input zones (§9.13) and menus (§10.7). Documents are text, and resources bytes.
- **Each field has a type.** This document shows a body as JSON with types
  in place of values: `{"c": int, "keys": [str]}` is a map with an int
  `c` and an array of strings `keys`, and `{str: int}` a map from strings
  to ints. The types are `int`, `float`, `str` and `bool`.
  - Whoever sends a body **MUST** send each field as its type. A field it
    has nothing for is left out, not sent as nil.
  - A field that picks one of a few, such as an `auxclick`'s `button` (§9), is
    an int, the number the DOM gives it, and not a string.
  - An int is at most 2^53 − 1 from zero either way, so that a reader
    whose numbers are doubles (JavaScript, Lua 5.1) holds it exactly.
  - A body holds no nil, and its maps are keyed by strings, each given
    once. A string is UTF-8.
  - Any of msgpack's forms of a type is that type: an int of any size,
    signed or not, a float of 32 or 64 bits, a string, an array or a map
    of any length.
  - A time, in a field that carries one, is msgpack's timestamp
    (extension type −1): 4, 8 or 12 bytes, its seconds at most 2^53 − 1
    from 1970 and its nanoseconds under a second. No field of this version
    carries one.
  - A body that breaks any of these, anywhere in it, in a field a reader
    knows or not, does not decode (SDK.md §3.9). A host answers a body
    from a program that does not decode with `EINVAL` (§3.6).

### 3.4 Chunks

A message whose encoded payload is longer than 4096 bytes **MUST** be split
into chunks of at most 4096 payload bytes each:

- The first chunk carries the whole control plus `m=1`.
- Every further chunk carries only `m`. Every chunk but the last has `m=1`;
  the last has `m=0`.
- The chunks of one message are contiguous. A hotty message with any other key
  arriving before the last chunk aborts the message in progress. The host
  **MUST** discard that message and process the new one normally.
- Other output (terminal text, other escape sequences) may appear between
  chunks.
- A host **MAY** limit the size of a reassembled message, decoded: what
  base64 and zlib leave. It reports a limit it enforces as
  `limits.message` (§13). It **SHOULD** accept at least 1 MiB decoded.
  Past its limit, it drops the message and its further chunks, up to the
  last.
- A program **MAY** limit the messages it decodes from its host the same
  way.

### 3.5 Common keys

| key | meaning |
| --- | --- |
| `a` | the action: `q`, `doc`, `place`, `hide`, `delta`, `field`, `res`, `del`, `detach`, `focus`, `blur`, `edit`, `menu`, `touch`, `zones`, `live`, `scrub`, `hit`, `ready` from the program (§4–§10); `ok`, `err`, `ev` from the host |
| `s` | a surface name: `[A-Za-z0-9_-]{1,64}` |
| `n` | a request number chosen by the program, echoed in the reply |
| `ack` | on a command that names a surface, or one with none for the terminal's stream: how many of its events the program is done with, which answers a paced one (§9.10) |
| `q` | quiet: `0` reply always, `1` reply only on error, `2` never reply. Absent: `0` for a query (`a=q`, `a=hit`) and for a command with `n`, `1` for any other |
| `o` | `z`: the payload is zlib-compressed |
| `m` | `1`: more chunks follow; `0`: last chunk |

### 3.6 Replies

The host answers each command, unless `q` says not to, with:

```
ESC ] 7279 ; a=ok|err [:n=<n>] [:s=<s>] :re=<action> [:<more>] [; <payload>] ST
```

- `n` and `s` are echoed when the command had them, and `re` names the action
  answered.
- **Only errors, unless asked.** A command without `q` is answered only
  with an error, unless it has `n` or is a query (§3.5). A program numbers
  the commands whose answer it reads, such as a placement's rows (§5.2).
- `a=ok` replies to `place` carry `c` and `r` (§5.2); the reply to `q`
  carries the capabilities (§4), and the reply to `hit` what the cell
  holds (§9.7).
- `a=err` carries the body `{"code": str, "detail": str}`, and, answering a
  delta, the key `i` in its control: the index of the op that failed, from
  0 (§6.1). The codes:

| code | when |
| --- | --- |
| `EINVAL` | an unknown action or op; a bad surface name; a missing `s`, `t`, `k`, `c` or `id`, or `r` in an `a=hit`; `c` or `r` out of range; a program's body that does not decode, or holds a field of another type (§3.3); a document that is not UTF-8 (§3.3); an `a=field` that does not fit its target (§6.4); `a=focus` on a backdrop (§5.2), or an invalid stage, source or cells command (§5.6) |
| `ENOENT` | no surface of that name |
| `ENOTARGET` | no element with that id. The detail is the id, or the missing ids comma-separated (§6.2) |
| `EDETACHED` | the surface is detached (§5.5) |
| `EQUOTA` | over one of the host's limits (§13) |
| `EBUDGET` | the host gave up on work that exceeded its time budget (§13) |
| `ENOTERM` | no terminal is attached to check the command or lay its document out: a multiplexer running a pane with none keeps the command, unchecked, for the terminal that attaches (below; §5.2) |
| `ESTALE` | an `a=field` made against another `rev` than the control's: the user changed it since (§6.4). The detail is the control's `rev`, in decimal |
| `EVERSION` | a query (§4) lists no version the host speaks, or none at all. The detail is the versions the host speaks, comma-separated |

**With no terminal attached**, a multiplexer running the pane (§4) keeps
what the program sends, for the terminal that attaches, and answers in its
place:
- **What it can tell**, it answers as a host would: a placement with `r`
  given, a surface name it does not hold (`ENOENT`), a value out of range
  (`EINVAL`).
- **What needs the document**, parsed or laid out, it keeps unchecked: an
  `a=doc`, `a=delta`, `a=field`, `a=focus` or `a=blur`, and the rows of an
  `r=auto` placement (§5.2). Where the program asks for every answer
  (`q=0`), it answers `ENOTERM`. With `q=1` it answers nothing: it knows of
  no error.
- **A `hit`** (§9.7) it answers `ENOTERM`, whatever `q` says, and keeps
  none: an answer given later would name an element under a pointer long
  gone.
- The terminal that attaches gets every command kept. One it refuses then
  goes unanswered: what the multiplexer said for it stands.

Replies travel on the program's input, interleaved with whatever the user
types. A program that wants none, not even an error, sends `q=2`.

### 3.7 Malformed messages

A malformed message:
- a control that does not parse;
- a payload that is not valid base64 or zlib;
- a message past the host's limit (§3.4, §13);
- an aborted chunked message.

Each counts once: a malformed message that arrives before the last chunk of
another aborts it (§3.4), and makes two, the aborted message and itself.

The host **MUST NOT** act on it. It sends no reply, since it cannot know what
the program meant. It **MAY** log it.

## 4. Detection and capabilities

A program finds out whether it has a host by sending a query, then Primary
Device Attributes as a fence:

```
ESC ] 7279 ; a=q:n=1:v=0.13 ST   CSI c
```

A program that also speaks 0.11 and 0.12 asks `v=0.11,0.12,0.13` instead (Versions,
below).

Every terminal answers DA1. A host answers the query first:

```
ESC ] 7279 ; a=ok:n=1:re=q ; <base64 msgpack> ST
```

If the DA1 answer arrives with no hotty reply before it, there is no host. The
program **SHOULD** then fall back (§14).

**Versions.** `v` lists the hotty versions the program speaks,
comma-separated: `v=0.13` for this document, and `v=0.11,0.12,0.13` for a
program that speaks 0.11 and 0.12 as well. A version is `major.minor`, two numbers
written without leading zeros, and versions compare as those numbers, the
major first: 0.10 is after 0.9.
- A host answers in the highest version it shares with the program: `a=ok`,
  with that version's capabilities, whose `v` names it. It speaks that
  version from then on.
- A host that shares none, or gets a query with no `v`, answers `a=err`
  with `EVERSION` (§3.6), the versions it speaks, comma-separated, as the
  detail.
- A program **MUST** take as no host a terminal that answers its query with
  an error, or with capabilities that do not decode (§3.3) or whose `v` it
  did not list, and fall back (§14). A program and a host of different
  versions, which may read each other's messages differently, then never
  meet.

A DA1 answer may belong to a question asked earlier, by the program or by
whatever ran before it. A program **MAY** wait a little after a DA1 that
arrives before any reply, for the reply and the DA1 behind it. A host answers
the query before that DA1, so the wait costs a terminal that is not a host
only that little. SDK.md sets how long.

**A late answer.** What stands between the program and the terminal may not
know yet whether there will be a host: a multiplexer running a pane with no
terminal attached. A program that can start using hotty after it has fallen
back asks for a late answer with `late=1`:

```
ESC ] 7279 ; a=q:n=1:v=0.13:late=1 ST   CSI c
```

- A host answers it as any query, at once.
- What passes hotty through and cannot answer it yet **MAY** hold it, and
  answer it once, with the reply a host would send, as soon as there is a
  host. It holds one query at a time: any other `a=q` takes its place. It
  forgets the query when the program it runs ends and on a full reset
  (RIS).
- The program takes such a reply, whenever it arrives, as detection finding
  a host, if it is one the program can use (Versions, above), and may use
  hotty from then on (§14). Without `late=1`, a reply that arrives once the
  program has fallen back changes nothing.
- A program that will no longer take a late answer, such as one about to
  exit, withdraws its query with `a=q:q=2`: a query that wants no answer,
  which takes the held one's place, so that no reply reaches whatever reads
  the terminal after it. A host answers it with nothing, as `q=2` says.

The capabilities, the body of that reply, are a map of these fields (§3.3):

| field | type | meaning |
| --- | --- | --- |
| `v` | str | the hotty version the host answers in (Versions, above): `"0.13"` for this document |
| `cellcss` | `{"w": float, "h": float}` | one cell's size in CSS pixels (§5.3) |
| `scale` | float | device pixels per CSS pixel when the host answers: a hint for the resolution of images, which a zoom changes without telling (§5.3) |
| `scheme` | str | `"dark"` or `"light"`: the terminal's colour scheme |
| `mod` | str | `"ctrl"` or `"super"`: the modifier `mod` stands for in bindings (§10.4) |
| `features` | [str] | the optional features the host has (below). Absent: none |
| `limits` | `{str: int}` | the host's limits (§13), such as `{"resources": <bytes>, "surfaces": <count>, "message": <bytes>}` |
| `net` | `{str: [str]}` | the host's network policy (§7.2), from directive to sources, such as `{"img-src": ["https://example.com"]}`. Absent or empty: the host fetches nothing from the network |
| `edit` | `{str: [str]}` | the host's edit shortcuts (§10.2), from each action to its keys as §10.4 names them: `{"copy": ["ctrl+c"], …}`. A host that reports them takes edit commands from a program in the cells (§10.6) |
| `host` | str | optional: a name for the implementation |
| `version` | str | optional, with `host`: the implementation's version, as dot-separated numbers compared one by one (`"0.0.10"` is after `"0.0.9"`) |

`v`, `cellcss`, `scale`, `scheme` and `mod` are always there. Programs
**MUST** ignore fields they do not know.

**What every host does.** A host of this version does all that this
document describes except where a feature is required, including
all other actions, delta ops and events, scrolling
(§5.3), steps and drops (§9.1), and `view` (§9.5). What a host may lack is
a **feature**, and `features` lists those it has:

| feature | the host |
| --- | --- |
| `passthrough` | lets the pointer pass through the parts of a surface that take none (§9.3). Without it, every window takes the pointer wherever it is |
| `hover` | says where the pointer is, with `hover` (§9.4). Without it, a program never hears that the pointer has left |
| `count` | says that a click repeats one before it, with `count` (§9). Without it, every click reads as the first of its run, and a program offers another way to do what a double click would |
| `menu` | keeps a program's menu, shows its levels and lets the user pick from it (§10.7). Without it, a program shows its menus itself |
| `backdrop` | draws a placement with `b=1` under the cells, as a backdrop (§5.2). Without it, `b` is ignored and the surface is drawn above the cells, over the text, so a program draws in cells instead |
| `motion` | retains sources and moves views on a stage (§5.6, §9.12). Without it, use ordinary placements |
| `cells` | opens a stage onto live terminal cells (§5.6). Requires `motion`. Without it, use document views |
| `parts` | moves several parts of the live cells and pictures of placed surfaces, on a stage of any place and size (§9.14). Requires `cells`. Without it, a stage follows §5.6 and §9.12 alone |
| `zones` | accepts screen rectangles for cell swipes, gestures and modified wheels (§9.13) |
| `padswipe` | also reports direct touchpad swipes over those cells. Requires `zones` (§9.13) |
| `keep` | lets a placement with `keep=1` hold the keyboard through a finger's or a pen's press elsewhere (§5.2, §10.1). Without it, `keep` is ignored and every click elsewhere takes the keyboard |
| `smoothscroll` | moves a scroll over a short time where the document's CSS asks for it: `scroll-behavior`, and `--hotty-wheel-behavior` for the wheel's notches (§5.3). Without it, both go there at once |
| `feedback` | shows a paced surface's drags, gestures, coasts and wheel moves itself until the program answers, and settles a release by the element's policy (§9.11). Without it, an element moves only by the program's deltas, a round trip after the hand |

A program **MUST** ignore a feature it does not know: later versions add
them (§15).

**Changes.** The capabilities describe the host when it answers, and some
change during a session: `cellcss` with the terminal's font (§5.3),
`scheme` with its theme, `mod` and `edit` with the user's settings, and any
of them where a multiplexer answers for several terminals and the one whose
keys reach the program changes (§2). The host then sends `caps` (§9) with
every field that changed since the program last heard them. A zoom, or a
display with another pixel density, changes `scale`, which a document
reads from `--hotty-px` (§8), and sends nothing for it. A cell is a whole
number of device pixels, so its size in CSS pixels can come out a little
different at the new scale: the host then sends `caps` with the new
`cellcss` (§5.3).

## 5. Surfaces

A **surface** is an HTML document or a region of native cells (§5.6).
The program names it. It has at most one **placement**, a rectangle of
cells showing it.

### 5.1 Documents: `a=doc`

```
ESC ] 7279 ; a=doc:s=<name>[:d=1][:scroll=<axes>] ; <HTML> ST
```

- The payload is an HTML document or a fragment, parsed with the HTML parsing
  algorithm. It creates the surface, or replaces its whole document.
- Replacing a document keeps the surface's placement and size. For a
  stage this ends the plan (§5.6).
- `d=1` creates the surface detached (§5.5), so a program that will hear
  nothing from a document, even one it keeps changing with deltas, gives it
  up in the same command. A document sent without `d=1` makes the surface
  the program's, whether it was detached or not.
- `scroll` lets the document scroll (§5.3) along the axes it names, a
  bitmask: `1` vertically, `2` horizontally, `3` both. Absent or anything
  else, it does not scroll. Like `d`, it belongs to the document: a new
  document sent without it does not scroll.
- The document's `<base href>` sets its base URL (§7.3), and its
  `<meta name="hotty-network">` asks for network access (§7.2).
- The host applies its stylesheet (§8) and the security rules (§12) before
  the document is shown.

### 5.2 Placement: `a=place`

```
ESC ] 7279 ; a=place:s=<name>:c=<cols>[:r=<rows>|auto][:x=<col>][:y=<row>][:w=<cols>][:h=<rows>][:z=<n>][:b=1][:p=0|1][:f=0|1][:v=0|1][:pace=0|1][:keep=1][:C=1] ST
```

- **Size:** the surface is `c` columns wide and `r` rows tall, and its
  document is laid out at that size (§5.3). Both range from 1 to 1000; a
  missing `r` is `auto`.
- **`r=auto`:** the host lays the document out `c` columns wide and uses the
  smallest number of rows that holds its content, up to 1000. The reply,
  where the program asks for one (§3.6), reports the rows chosen:
  `a=ok:…:c=<c>:r=<r>`.
  - **With no terminal attached**, a multiplexer running the pane (§4) has
    nothing to lay the document out with. It makes the placement, and
    answers `ENOTERM` where the rows would be (§3.6). It does not wait for
    a terminal to attach, and does not answer `EBUDGET`. Unless `C=1`, it
    moves the cursor as for a placement one row tall, the least it can be,
    or `h` rows when the window gives `h`. The rows are chosen
    when a terminal attaches and lays the surface out, and a placement with
    `f=1` hears them then as `fit` (§9).
- **The window:** `x`, `y`, `w` and `h` choose the part of the surface the
  placement shows: `w` columns and `h` rows, starting `x` columns and `y`
  rows into the surface. By default `x` and `y` are 0, and `w` and `h` reach
  the surface's right and bottom edges, so a placement with none of them
  shows the whole surface. A window that does not lie inside the surface, or
  that has no cells, is `EINVAL`. The rest of the surface is laid out as
  usual and not shown.
- **Position:** the placement covers the window's `w` × `h` cells, with its
  top-left corner at the cursor's cell.
- **Stacking:** `z` orders placements that overlap, as CSS `z-index` orders
  boxes: a placement with a greater `z` is above one with a smaller, and of
  two with the same `z`, the surface created later (by the `a=doc` that
  created it) is above. `z` is an integer from -1000 to 1000, else `EINVAL`;
  a placement without it has 0. It belongs to the placement: placing the
  surface again without `z` puts it back at 0. Every placement without `b`
  (below) is above the cells, whatever its `z`. Where placements overlap,
  the topmost one under the pointer receives it (§5.3).
- **Backdrops:** on a host with the feature `backdrop` (§4), `b=1` makes
  the placement a **backdrop**, drawn under the cells, as the kitty
  graphics protocol draws an image placed below the cells' backgrounds: a
  cell with the default background is transparent over it, and a cell
  with any other background, the text and the cursor cover it. Only `1`
  makes one: without `b`, or with any other value, the placement is above
  the cells.
  - **Stacking:** backdrops are under every cell and every placement
    without `b`. Among themselves they stack as placements do (above): by
    `z`, then the surface created later above.
  - **The placement's:** like `z`, `b` belongs to the placement. Placing
    the surface again without `b=1` puts it back above the cells. When the
    placement goes and none takes its place, by `a=hide` or a removal of
    §5.4, the surface is no backdrop, and its next placement decides
    again.
  - **No pointer:** a backdrop takes no pointer, from a mouse, a pen or a
    touch. The pointer reaches what is above it: the topmost window there
    that takes it, or else the cells (§9.3), on a host with `passthrough`
    or without. So the surface hears no `press` there, whatever `p` asked
    for, and no `hover`, whatever `v` asked for (§9, §9.4); nothing there
    drags, clicks or takes focus; and a gesture that scrolls is the
    terminal's, as over the cells (§9). What the surface heard before it
    became a backdrop ends as it would: a gesture whose press it took
    stays its own until the release, as the press decides (§9.3), and a
    window that had the pointer loses it (§9.4). `f` holds as on any
    placement.
  - **No keyboard:** a backdrop never has the keyboard (§10.1). `a=focus`
    on a surface whose placement is a backdrop is `EINVAL`, whatever its
    `t`. A surface that has the keyboard when it is placed as one gives
    it back to the terminal, as `a=blur` does: the host sends `blur`.
  - **The window's edges:** a host may keep room round the cells that no
    cell covers: the padding it is set to keep, and what is left of the
    window where it is not a whole number of cells. A backdrop that
    reaches an edge of the screen goes on to the window's edge there: the
    host draws its outermost pixels across that room, the edge row or
    column drawn out, and the corner pixel in a corner. So no part of the
    window shows the terminal's own background unless the backdrop or a
    cell paints it, and a program needs to know nothing of the padding. A
    backdrop that reaches no edge stops at its cells. A cell that paints
    its background still covers the room beside it where the host extends
    the cells at the edge into the padding, since cells are above
    backdrops.
  - **The rest is a placement's,** as for any other: the window, the
    cursor (`C=1`, below), moving with the screen, and removal (§5.4).
  - **Detection:** a host lists `backdrop` (§4) when it draws backdrops.
    A host without it ignores `b`, as it ignores every control key it does
    not know (§15), and places the surface above the cells, over the text.
    A program **MUST** check `features` before it places a backdrop, and
    without the feature draws in cells what the backdrop would show, such
    as borders or gutters.
- **What the program hears:** `p`, `f` and `v` ask for events (§9), and
  `pace` paces them. Each
  belongs to the surface, not to the placement: `1` turns it on and `0`
  off, and it holds until the program sends it again. A placement without
  one leaves it as it was, so a program that places a surface every frame
  sends it once. A new surface has none of them, and any other value is as
  if absent.
  - **Presses:** with `p=1`, the program hears of every press of the
    primary button in the window, whatever it lands on, as `press` (§9).
  - **Fit:** with `f=1`, the program hears `fit` (§9) whenever the number
    of rows the document needs at the placement's width — the rows `r=auto`
    would choose — differs from the rows it last heard. Each placement
    starts from its own rows: `r`, or for `r=auto` the rows chosen, whether
    or not a reply carries them (§3.6). A placement answered with `ENOTERM`
    starts from none, so the rows first chosen for it are a `fit`. A
    document's height changes after it is placed when a resource it refers
    to arrives or is replaced (§7.1), an image or font it fetched loads
    (§7.2), a delta changes it (§6), or a cell's size in CSS pixels changes
    (§5.3). The placement keeps its size: the footprint is the program's
    (§11), and placing the surface again with the new rows is the
    program's to do.
  - **Hover:** with `v=1`, the program hears `hover` (§9.4) each time the
    element the pointer is over in the window changes, and when the
    pointer leaves the window. (`h` is taken: it is the window's rows.)
  - **Pacing:** with `pace=1`, the surface's frequent events are paced by
    the program's answers: the host holds and merges them while the
    program has not answered the last ones, and the program answers each
    round of events it reads (§9.10). A host with `feedback` also shows the
    surface's drags itself until the program answers (§9.11).

  How often each is sent, and when a surface sends none, is in §9.
- **Keeping the keyboard:** on a host with the feature `keep` (§4),
  `keep=1` lets the surface keep the keyboard through a finger's or a
  pen's press elsewhere, while a control in it that takes text has the
  focus (§10.1). Like `z`,
  and unlike `p`, `f`, `v` and `pace`, it belongs to the placement: placing
  the surface again without it ends it. Any other value is as if absent. A
  host without the feature ignores the key.
- **Moving and removing:** placing a surface that is already placed moves
  it, or shows another window of it: the old placement is removed. A program
  scrolling a region of the screen that holds a surface places it again with
  the part in view. A change of window alone does not change the document's
  layout, and a host **SHOULD** make it cheap. `a=del` removes a placement
  (§5.4).
- **The cursor:** unless the command has `C=1`, the host then moves the
  cursor as if by `h` times IND (index) followed by CR. It ends at the start
  of the line below the placement, scrolling if necessary. With `C=1` it does
  not move.

### 5.3 Geometry

- The surface's viewport is its size, `c` × `r` cells, in CSS pixels,
  whatever window of it is shown (§5.2). Media queries and viewport units
  refer to it. The document is laid out at that width, and at that height
  for anything sized by the viewport.
- Only the window is shown, and only the window receives the pointer: where
  windows overlap, the topmost (§5.2, `z`). A backdrop's window receives
  none (§5.2). A press with Alt held is the exception: it passes every
  surface (§9.2). On a host with `passthrough`, so does the pointer over
  the parts of a window that take none (§9.3).
- **What does not fit is clipped, and a surface scrolls only where its
  document asks** (`scroll`, §5.1). Along an axis it did not ask for:
  - The host **MUST** clip overflow as `overflow: hidden` does: the
    document's root, and any element whose `overflow` is `auto` or
    `scroll`.
  - It shows no scrollbars, and keeps every scroll offset at zero,
    whatever the document's CSS or script-free defaults would do (such as
    scrolling a focused element into view).
  - The one exception is a text field's own text, which follows its caret.
  - **A program that needs to scroll** does it the way it scrolls cells:
    it hears the terminal's wheel input (below) and moves its surfaces.
    A surface partly out of view shows its visible part through a window
    (§5.2). So the whole screen scrolls, with its surfaces in it.
- **A scrolling document** scrolls along the axes it asked for as a page
  does in a browser:
  - Its root, and any element whose `overflow` is `auto` or `scroll`,
    scroll their overflow, with the host's scrollbars. CSS
    `scrollbar-width`, `scrollbar-color` and `scrollbar-gutter` apply, and
    a scrollbar takes pixels inside the rectangle, never cells: the
    footprint stays the program's.
  - The user scrolls it with a wheel, a touchpad or a touch drag over its
    window that drags no element (§9.1), makes no gesture (§9.8) and is
    not over an element that takes the wheel (§9.9), and, while the
    surface has the keyboard (§10), with the keys a browser scrolls with
    and those the keymap binds to a scroll action (§10.2, *Keymaps*: the
    focused element's, or with nothing focused the body's), but not those
    it gives the program. A key a browser scrolls with that can move
    nothing goes on to the program, as every key the surface does not use
    does. Focus scrolls an element into view.
  - A gesture scrolls the innermost element under the pointer that can
    still move that way. Where none can, it goes on outward, and past the
    root to the terminal, as if over the cells beneath (§9), unless CSS
    `overscroll-behavior` stops it there, or the host does (below).
  - **Past the edge on the alternate screen.** On the alternate screen,
    while the program has no mouse tracking mode on (DECSET 9 or 1000 to
    1003; an encoding such as 1006 alone is none), a gesture along
    an axis the document scrolls that goes past the root would reach the
    terminal only to become keys, or to do nothing, since that screen
    keeps no scrollback. The host **MUST** stop it at the root, as
    `overscroll-behavior: none` does, whatever the terminal's alternate
    scroll setting. The gesture is then the document's: turned back, it
    scrolls it. Elsewhere it goes on as above: on the main screen to the
    scrollback, as a browser chains a scroll from a frame to its page, and
    to a program with mouse tracking on as its wheel. A gesture along an
    axis the document does not scroll is the terminal's, as over any
    other surface (§9).
  - **A multiplexer that relays the surface** (§2) does the same for the
    program behind it. Over the window of a surface whose document
    scrolls, the host passes on only gestures past its edge, and those
    along an axis it does not scroll. So the multiplexer drops a wheel
    there along an axis the document scrolls, where it would turn it into
    keys for that program (its alternate screen, with no mouse tracking
    on), and needs nothing but what it relays already: the placement and
    `scroll` (§5.1).
  - **A route kept for a gesture** holds per axis. A host that sends a
    gesture's events on where its first one went, as browsers latch a
    scroll to the element it first scrolls, keeps a route for each axis,
    set by the gesture's first event that moves mostly along it, and
    sends each event whole by the route of the axis it moves mostly along
    (down, where it moves as much across). So a swipe that opens across,
    over a document that scrolls only down, still scrolls it, none of its
    events become keys, and the small sideways part of a swipe down goes
    with it.
  - **Scroll snapping:** CSS Scroll Snap applies to an element that scrolls,
    the root included, as in a browser: `scroll-snap-type`,
    `scroll-snap-align` and `scroll-padding`. A scroll comes to rest where
    they say, always on a snap position under `mandatory`, and under
    `proximity` on one it ends near: after a key's step or a page, and a
    `scroll` op's (§6.1), after the wheel once its gesture ends, and after
    `reveal` (§6.1). The host's steps
    stay its own; snapping is where they end. So a document laid out in rows
    of cells, each row `scroll-snap-align: start` under `scroll-snap-type: y
    mandatory`, comes to rest with a whole row at its top, unless it is
    scrolled as far as it goes.
  - **A bounce and a coast.** A host **MAY** let a precise scroll, a
    touchpad's or a touch's pan, go on past an edge where it stops, with a
    resistance that grows with the distance, and spring back once the
    gesture ends; and let a fling coast on after the fingers lift, slowing
    as it goes, as browsers on touch devices do. A notched wheel neither
    bounces nor coasts. `overscroll-behavior` holds: `none` gives its box
    no bounce, and `contain` keeps a bounce or a coast from chaining
    outward. The document's CSS decides, and the host does not turn them
    off under `prefers-reduced-motion: reduce` (§8): they follow the user's
    own hand. A document that wants less asks for it there, with
    `overscroll-behavior: none` and `scroll-behavior: auto`.
    The host sends nothing of the bounce: no offset the program hears of
    (§9.5) is past the edge, and a coast is a scroll like any other, whose
    `view` comes once it rests.
  - **A smooth scroll.** CSS `scroll-behavior` applies: under `smooth`, a
    scroll that no gesture makes, such as `reveal`'s, a `scroll` op's
    (§6.1) or the one that brings a focused element into view, moves there
    over a short time, as in a browser, and the user's next scroll takes
    over from where it is. Under `auto`, the default, it goes there at once.
    - **The wheel's notches** move a box at once, unless the document asks
      otherwise with the custom property `--hotty-wheel-behavior`. Under
      `smooth` each notch moves there over a short time, and one that comes
      meanwhile adds to it; `auto`, any other value and none are the
      default. The property inherits, the value on the box that scrolls
      decides (the root element's for the document), and it is read as each
      notch comes, so a program can let its user choose with one `var` op
      on the root (§6.1). It is apart from `scroll-behavior`, which in CSS
      never touches a scroll of the user's own. A touchpad's or a finger's
      scroll follows the hand under any value.
    - **What the program hears** is what any scroll sends: `view` while it
      moves and once it rests, the last from its resting place (§9.5).
    - **Detection:** a host that moves them so lists the feature
      `smoothscroll` (§4). One without it goes to every place at once and
      ignores the property.
  - Scrolling is local: the program hears of it only where it asks, which
    elements are in view (§9.5), and moves it only by focus (§10.1), by
    bringing an element into view (`reveal`, §6.1), or by the steps a
    scrolling key takes (`scroll`, §6.1). A delta keeps the offsets
    (§6.2), and a new document starts at the top left.
- When the cell size changes, the rectangle keeps its cells and changes
  its pixels:
  - **A zoom**, the user enlarging or shrinking the terminal for the
    moment, or **a display** with another pixel density, changes how many
    device pixels a CSS pixel is. `scale` (§4) follows, so a cell and the
    root font keep their size in CSS pixels, and the document keeps its
    layout, as a page in a frame does under a browser's zoom. The host
    draws it again at the new scale, with `--hotty-px` at its new value
    (§8), and the program hears nothing, unless the cell, a whole number
    of device pixels, rounds to another size in CSS pixels: then the host
    sends `caps` with the new `cellcss`, and a program that sizes anything
    by it (`data-steps`, say) follows.
  - **The terminal's font**, a new family or size in its settings,
    changes a cell's size in CSS pixels. The host lays the document out
    again, with no involvement from the program, and sends `caps` with the
    new `cellcss` (§4, §9).
- Pixels inside the rectangle **MAY** differ between hosts, as text does
  between fonts. The cell footprint **MUST NOT**.

### 5.4 Lifetime

A placement behaves like a kitty graphics placement:

- It is anchored to the line it was placed on, and moves with it as the
  screen scrolls.
- It is removed when that line leaves the scrollback. The surface's document
  remains, and the program may place it again.
- A placement made on the alternate screen belongs to that screen. It is
  removed when the terminal leaves the alternate screen, and the host
  **SHOULD** delete the surface as well.
- A full reset (RIS) deletes every surface.
- A multiplexer that passes hotty through, when the program a pane runs
  ends or it starts another in its place, **SHOULD** delete the surfaces
  and resources that program left, and no other pane's, as a full reset in
  that pane would. Where it keeps the pane's text on the screen, it keeps
  the detached surfaces with it (§5.5). The next program starts a session
  of its own, and cannot know their names.

A program removes a placement and keeps its surface with `a=hide`:

```
ESC ] 7279 ; a=hide:s=<name> ST
```

- The document stays as it is, with what the user did in it, and deltas
  still apply to it. Placing the surface again shows it as it is then,
  without sending it again.
- A program hides the surfaces it expects to show again soon, such as a card
  scrolled out of view, and deletes the rest.
- Hiding a surface that has the keyboard gives the keyboard back to the
  terminal, as `a=blur` does (§10.1).
- `ENOENT` if there is no such surface. Hiding a surface that is not placed
  does nothing.

`a=del` deletes explicitly:

| command | effect |
| --- | --- |
| `a=del:s=<name>` | delete the surface and its placement (`ENOENT` if there is none) |
| `a=del:id=<id>` | delete a resource (§7) |
| `a=del` | delete every surface |

### 5.5 Ownership: `a=detach`

A surface belongs to the program that sent its document: it reports to that
program (§9), and takes the keyboard on its behalf (§10). Once the program
has nothing more to hear from a surface, it **detaches** it:

```
ESC ] 7279 ; a=detach:s=<name> ST
```

or creates it detached, with `d=1` on the `a=doc` that sends its document
(§5.1).

- **A program that leaves surfaces on the screen when it exits**, such as
  the documents a command prints among its output, **SHOULD** detach them
  before it exits, or create them detached. Whatever reads the terminal's
  input after it, a shell for instance, knows nothing of them.
- **What runs a program**, such as a shell, **MAY** detach the surfaces the
  program named once it exits, if it knows their names.
- **A detached surface stays on the screen as text does.** It is placed,
  hidden, changed by deltas and deleted as before, and moves with its line
  (§5.4).
  Nothing in it reaches the program any more:
  - **It sends no events** (§9), of any kind, `press`, `hover` and drags
    included, whatever its placement's `p` and `v` and its `data-on`. A
    drag under way when it is detached ends with nothing more reported
    (§9.1).
  - **It never has the keyboard.** A surface that has the keyboard when it
    is detached gives it back to the terminal, and sends neither `change`
    nor `blur`. A click in it takes nothing, and `a=focus` is `EDETACHED`.
    A program that wants what the user typed in a focused field sends
    `a=blur` first, and detaches once `blur` arrives (§10.1).
  - **Its form controls are disabled**: every `input`, `select`, `textarea`
    and `button`, including those deltas add later, acts as if it had the
    `disabled` attribute. They match `:disabled`, and the user can neither
    focus, edit, toggle nor activate them. What the user had typed into
    them stays. The document itself is unchanged: its elements report the
    program's attributes (§16).
  - **What is local stays** (§9): hover, selecting text, toggling a
    `<details>`, and hyperlinks, which belong to the terminal and open as
    before. Over anything else, the host **SHOULD NOT** show a pointer that
    promises a click (a link's hand), whatever the document's `cursor`
    asks for.
- **Until its next document.** A surface stays detached until an `a=doc`
  without `d=1` replaces its document.
- `ENOENT` if there is no such surface. Detaching a detached surface does
  nothing.

### 5.6 Motion stages and native cells

With `motion` (§4), a program prepares several arrangements of surfaces.
The host can then show a move between them, including a change of mind
halfway through, without waiting for the program (§9.12). The program
chooses the destinations. A host **MUST** negotiate 0.13 before enabling
this feature, `cells`, or the two additions to feedback in §9.11.

#### A stage and its sources

Here are controls and decoded bodies, in order. The program has entered
the alternate screen and put the cursor at home. The last body is shown
as JSON for reading and sent as one msgpack map (§3.3).

```text
a=doc:s=scene
<body>Ordinary placement fallback</body>
a=doc:s=frame:c=80:r=24:source=scene
<body>One document at two sizes</body>
a=place:s=scene:c=120:r=36:C=1:motion=1
{"rev":1,"views":[
  {"id":"pane","src":"frame","r":[0,0,640,384],"hit":{"left":"next"}},
  {"id":"card","src":"frame","r":[700,20,160,96],"hit":{"tap":"next"}}],
 "routes":{"next":{"views":[
  {"id":"pane","src":"frame","r":[12.5,20,800,480]}]}}}
```

- A **stage** starts as an ordinary attached document. A **source** is
  another, unplaced document sent with `source` naming that stage and
  explicit `c` and `r` (§5.2, each 1 to 1000). It belongs to that
  generation of the stage document. A source cannot itself be a stage or
  be placed. A new stage document makes the old bindings stale. Send the
  sources again to bind them to it.
- A source takes deltas (§6). Its views are inert copies of its rendering
  at its specified size. Drawing more views, resizing a view or hiding it
  **MUST NOT** resize the source or a PTY, change focus or deliver input
  to a copy. Until the source changes, the host may reuse its frame. A
  program can update a preview less often by sending fewer deltas.
- To place the stage, send `a=place` with `motion=1`, explicit `c` and
  `r`, `C=1`, no window and no backdrop, at home on the alternate
  screen. A host that knows the cursor and screen checks both. At most
  one stage may be placed. A stage or source may cover at most 16,777,216
  device pixels. The stage shows the plan in place of its own document.
  Its ground is transparent unless it binds cells, when it is the opaque
  terminal background.
- A plain placement of the stage, replacing its document, hiding,
  deleting or detaching it, leaving the alternate screen, a terminal
  reset or negotiating an earlier version ends the plan. Release capture,
  discard private images and forget the revision. A surviving ordinary
  placement shows its document. Delete unused sources with `a=del`.

#### The plan

A **pose** is a map with a required `views` array of at most 512 view
maps in paint order, back to front, and an optional `camera`. A plan is
the current pose with these further fields, at most 1 MiB decoded.

| field | type and meaning |
| --- | --- |
| `rev` | required positive int (§3.3), strictly greater than the last accepted revision of this placement |
| `ms` | int from 0 to 2000, duration of a program's change of pose in milliseconds, default 300. Zero installs it at once |
| `shift` | [dx, dy] for unmatched views (§9.12), default [0, 0] |
| `routes` | map of at most 128 action names to destinations, empty by default |
| `ack` | action name confirming a motion event (§9.12), independent of the control's pacing `ack` |
| `reveal` | action name for zooming out to another pose |

Each destination is a pose with optional `shift` as above, `distance`
(CSS pixels of travel to complete the scrub, default 140) and `threshold`
(CSS pixels to commit at release, default 42). Both are nonnegative.
A destination has its own camera if it needs one.

Names in the plan are strings of 1 to 64 ASCII letters, digits, periods,
underscores or hyphens. Omit an unused name. For optional action names,
`src` and `scroll`, the empty string also means absent. Geometry, opacity,
distances and camera components accept ints or floats, finite and no
further than 1,000,000 from zero. Rectangles are [left, top, width, height]
with positive width and height in CSS pixels from the stage's top left.

| view field | meaning |
| --- | --- |
| `id` | required name unique in this pose. The same name in another pose identifies the same moving view |
| `r` | required rectangle, except for a view of cells below. Stretch the source to this rectangle |
| `src` | a source of this stage. Without a source or cells a view paints nothing and may still take input |
| `cells` | name of a placed native cells surface, current pose only |
| `clip` | optional rectangle in stage coordinates. Paint and hit only the intersection with the view and stage |
| `alpha` | opacity from 0 to 1, default 1 |
| `world` | bool, default false. If true the pose must have a camera [x, y, k], scale k from 0.035 to 1.5. Project each point (u, v) to (x + k·u, y + k·v), leaving the clip fixed |
| `scroll` | vertical scroll group name. Members in stage coordinates move together under their clips (§9.12) |
| `hit` | optional map of gestures to action names (§9.12) |

Validate the whole command, including all destinations, before changing
anything. An unknown stage to place gives `ENOENT`. Invalid geometry,
types, references or bindings, exceeding these limits, stale revisions,
a second stage and violations of the placement rules give `EINVAL`.
Keep the previous plan and its revision on failure.

#### A view of the terminal

With `cells` (§4), declare a **cells surface** with `a=cells:s=grid`
and an empty body. At the desired cursor position, place it with e.g.
`a=place:s=grid:c=80:r=24:C=1`. Its position and size come entirely
from ordinary terminal coordinates. The declaration sends no text.
Write and update those cells with ordinary terminal output.

- A cells surface has no document. Switching between `a=doc` and
  `a=cells` replaces the surface and drops its placement. Declaring
  cells again keeps their placement. A delta, focus or detach on cells
  gives `EINVAL`. A placement needs fixed `c` and `r` as above, with
  ordinary cursor semantics including optional `C=1`. A missing or
  automatic height or any of `x y w h z b p f v pace motion` gives
  `EINVAL`.
- At most one current view may bind cells (several with `parts`, §9.14), e.g.
  `{"id":"pane","cells":"grid","src":"frame"}`. Use the placement
  inside the stage, wholly contained, in stage-relative CSS pixels.
  An explicit `r` must agree to within 0.5 CSS pixel per component.
  No world transform, scroll group, clip or opacity other than 1 is
  allowed. Sample the placement on each plan. Moving it takes effect
  on the next plan. Hiding, deleting or replacing the cells surface
  releases the binding and leaves the view's source, if any.
- At rest the view opens a hole onto the live grid in paint order.
  Higher views can cover it. On motion the host **MUST** hold the
  rendered cells fixed, mask the original and transform the held image
  with the view. VT processing continues. On return or confirmed handoff
  expose the latest live grid and release the image. A program **SHOULD**
  send the new grid, placement and plan in synchronized output.
- Held images are private to the presenter. A host **MUST NOT** make
  them available as resources, send them to a program or sample another
  pane. A multiplexer may offer these features only where it can isolate
  the stage, grid, input capture and lifetime to the owning program.

## 6. Deltas

### 6.1 `a=delta`

```
ESC ] 7279 ; a=delta:s=<name> ; <base64 msgpack ops> ST
```

A delta changes one surface's document, addressing elements by id. Its
body is one msgpack map (§3.3), `{"ops": [op]}`: the changes, in the order
they apply. Each op is a map:

```
{"op": str, "t": str, "k": str, "v": str}
```

- `op` names what it does (the table below);
- `t` is its target, the id of an element, written as the document has it,
  so that an id outside ASCII is addressed as it is (§3.2);
- `k` is a name, for `attr`, `unattr` and `var`;
- `v` is its value: the HTML, the text or the value the table says.

| `op` | `v` | effect |
| --- | --- | --- |
| `morph` | HTML | morph the target into `v` (§6.2) |
| `inner` | HTML | morph the target's children into `v`'s nodes |
| `replace` | HTML | replace the target with `v`'s nodes, without morphing |
| `append`, `prepend` | HTML | insert `v`'s nodes as the target's last or first children. An element of `v` whose id is already a child of the target is morphed where it is, not added again |
| `before`, `after` | HTML | insert `v`'s nodes before or after the target |
| `remove` | none | remove the target |
| `attr` | a value | set the target's attribute `k` |
| `unattr` | none | remove the target's attribute `k` |
| `text` | text | replace the target's children with one text node |
| `var` | a value | set the custom property `--k` on the target (a `k` that already starts with `--` is used as is) |
| `reveal` | `start`, `end`, or none | scroll the target into view (below) |
| `scroll` | a scroll action (§10.2) | scroll as a key bound to the action would, from the target (below) |

- **One unit.** A host applies a delta's ops in order and shows none of
  the states between them, as if they were bracketed in synchronized
  output (§6.3). A program that changes a surface in one frame sends one
  delta.
- **Checked first.** The host checks the whole body before it applies any
  op, and answers `EINVAL`, applying nothing, when: the body does not
  decode (§3.3), is not such a map, or has no ops; an op is not a map,
  names an op the table does not have, or holds `op`, `t`, `k` or `v` as
  anything but a str; `t` is missing or empty where the op needs one
  (every op but `morph`, for which an empty `t` is none, and `scroll`, for
  which it is the root), or `k` for `attr`, `unattr` and `var`; or
  `reveal` has a `v` other than `start` or `end`, or `scroll` one that is
  not a scroll action (§10.2). Where one op is at
  fault, the reply names the first such by its index, `i` (§3.6). An op
  that takes a `v` and has none takes it as empty; a `v` that an op does
  not take is ignored, as is a key of an op that this table does not name
  (§15).
- **A missing target** is `ENOTARGET`, with the id as the detail. That op
  changes nothing, and the ops after it still apply. The reply names the
  first op that failed by its index, `i`, and a host that answers with no
  error applied every op.
- **Context:** HTML in `v` is parsed as a fragment in the context of the
  element it will become a child of, so table rows, cells and list items
  parse as they would in place.
- **The cheap path:** `var` and `text` are the ops that change every frame
  (a bar's width, a clock). A host **SHOULD** make them cheap.
- **Reveal** changes no node. It scrolls each box that holds the target,
  the innermost first and the document's root last, so that the target's
  border box is in view: its top at the top of each box with `start`, its
  bottom at the bottom with `end`, and with no `v`, by as little as brings
  it into view, as a browser's `scrollIntoView` does with `block:
  "nearest"`. Across, it always scrolls as little as it can. It scrolls
  only what scrolls (§5.3): in a document that asked for no scrolling, it
  moves nothing. It moves neither focus nor the keyboard (§10), and sends
  no event of its own: elements that report whether they are in view
  report it as after any scroll (§9.5).
- **Scroll** changes no node. It scrolls as a key bound to its `v` would
  with focus on the target (§10.2, *Scrolling keys*), whether the surface
  has the keyboard or not: the nearest element that scrolls, from the
  target outward, itself included, or the root when `t` is empty. Where
  that cannot move that way, it goes outward as a gesture does (§5.3), as
  far as `overscroll-behavior` lets it, and never past the root.
  - **One step** of the host's for each op, the one the action's key
    takes, so a program scrolls by a count with as many ops. A host that
    animates the key animates the op, and each op starts from where the
    one before it was going, not from where the box is drawn, so n ops
    move n steps. It comes to rest on a snap position as the key's step
    does (§5.3). An op stops the momentum of a gesture, and a gesture
    takes over from an op still moving.
  - **Nothing to move** is no error. Where nothing it may reach can move,
    along an axis the document does not scroll (§5.1 `scroll`), and in a
    surface not placed, it does nothing.
  - Like `reveal`, it moves neither focus nor the keyboard (§10), and
    sends no event of its own: elements that report whether they are in
    view report it once the scroll comes to rest (§9.5).

### 6.2 Morph

Morphing keeps the identity of elements that stay: their focus, the text a
user is typing, their scroll position, and whether a `<details>` is open.
Morphing a live node *old* into a parsed node *new*:

1. **Two text nodes:** if the data differs, set old's data to new's. Two
   comments: leave old as it is.
2. **Two elements match** when their tag name and namespace are equal and
   their `id`s are equal or absent on either side. Then:
   - make old's attributes equal to new's: add the missing ones, change the
     different ones, and remove the extra ones;
   - if old is the focused element, leave its `value` as it is;
   - morph old's children into new's (step 4).
3. **Otherwise**, replace old with new.
4. **Children.** For each of new's children, in order, find an old child:
   - A new child with an `id` takes the old child with that id, if any.
   - A new child without an `id` takes the first old child after the last
     match that is the same kind of node: an element with the same tag and no
     id, a text node, or a comment. Old children whose id the new list still
     wants are skipped.

   Then:
   - Old children not taken are removed.
   - Taken children are morphed and put in the new order, moved rather than
     recreated.
   - New children with no match are inserted.

**Controls whose values the program sets.** When an attribute that
sets a control's default changes (`value` on inputs, textareas and selects;
`checked` on checkboxes and radio buttons; `selected` on options), the host
**MUST** also set the control's current state to it, unless the control is
focused. The program's value wins, except while the user is editing. A
program that changes a control the user may be changing, focused or not,
sends `a=field` (§6.4), which changes it only if they have not.

**`morph` without `t`** matches each top-level element of `v` to the
document element with the same id, and morphs it. Elements whose id is not in
the document are skipped and reported in one `ENOTARGET`, their ids
comma-separated in the detail. The others are still applied. This lets a
program that redraws its whole tree every frame keep the terminal-side state
of what did not change.

**HTML with other than one top-level element**, given to `morph` with a
`t`, replaces the target with all of its nodes.

### 6.3 Order and transactions

- The host applies commands in the order they arrive. It **SHOULD** render
  at most once per display frame.
- One delta is already one unit (§6.1). For a batch of several commands,
  or of several surfaces, a program brackets it in synchronized output (DEC
  private mode 2026: `CSI ? 2026 h` … `CSI ? 2026 l`). The host **MUST NOT**
  show a state from inside the batch. It may hold commands until the batch
  ends, or apply them without drawing.
- A host that gives up waiting for the end of a batch (terminals time these
  out) **MAY** apply what it holds.

### 6.4 `a=field`

```
ESC ] 7279 ; a=field:s=<name>:t=<element id> ; <base64 msgpack> ST
```

`a=field` changes what the user changes in a control: its value, its
selection, whether it is checked. It changes it only if the user has not
since the program last heard, so a program can complete what the user is
typing, or set a box they may be toggling, and lose nothing they did. It
works on a control whether it is focused or not, and moves neither focus
nor the keyboard (§10.1).

A **control** is an `input` of any type but `hidden`, `button`, `submit`,
`reset`, `image` and `file`, a `textarea`, or a `select`. Its **text
fields** are those of §10.2 that are not editing hosts: the `input`s of a
text type, and `textarea`.

**Revisions.** A control counts the changes the user makes to it, its
`rev`:
- each edit of a text field, which sends `input`, or would with
  `data-on~=input` (§9): typing, deleting, cutting, pasting, undoing,
  redoing (§10.2);
- each toggle of a checkbox, check of a radio button, pick of a select's
  option (§10.2), and change to another control's value.

Nothing else changes it: neither a move of the caret or the selection, nor
a value the program sets, with a morph (§6.2) or with `a=field`. It starts
at 0 when the element enters the document, and a morph keeps it with the
element. The radio buttons of a group (HTML's: one `name`, in one form)
count together: a button's `rev` is the highest of its group's, and the
user's check of any of them makes the whole group's one more than that.
`input` and `change` carry it (§9), so a program knows the `rev` of what it
heard.

The body is a msgpack map (§3.3):

| field | type | for | meaning |
| --- | --- | --- | --- |
| `rev` | int | every control | the control's `rev` the change is made against. Required |
| `value` | str | every control but checkboxes and radio buttons | the new value |
| `text` | str | text fields | text that replaces the selection, or with `from` and `to`, that range |
| `from`, `to` | int | text fields | the range `text` replaces |
| `sel` | [int, int] | text fields | the selection after the change: its anchor, then its caret |
| `checked` | bool | checkboxes and radio buttons | whether it is checked |

- **Positions** count the bytes of the value's UTF-8, from 0 at its start,
  in the value as events report it (§9), and fall between code points. An
  end of the selection that falls inside a character (a grapheme cluster,
  §10.2) moves to its start.
- **Stale.** The host compares `rev` with the control's. When they differ,
  or while an input method composes text in the field, it changes nothing,
  and answers `ESTALE` with the control's `rev` (§3.6): the user changed it
  since the program heard. The program waits for what it hears next, and
  decides again.
- **The edit.** `value` sets the value as a script sets a control's value
  in HTML, and sanitizes it as its type says: an `input` drops line
  breaks, a `textarea` makes each CR LF pair and each lone CR one LF, a
  range clamps and steps it, a number or a date that does not parse is
  empty. In a `select` it picks the first option, disabled or not, whose
  value it is. `text` goes in as a paste does: an `input` drops its line
  breaks, and a `textarea` makes them LF as above. Positions in the new
  value count its bytes after that. `checked` checks a checkbox or a radio
  button, and unchecks the others of its group, or unchecks it.
- **The selection.** After the edit, `sel` sets the selection, in the new
  value. Without `sel`, the caret goes after the text put in, at the end of
  a `value`, and nothing is selected. `sel` alone moves the selection and
  edits nothing.
- **No echo.** It sends no `input` or `change`, and leaves `rev` as it is.
  A text field commits the user's edits only, on Enter or as focus leaves
  it (§9 `change`): one that only `a=field` changed sends no `change`.
- **Undo.** In a text field, the change is one edit of its history (§10.2),
  which `undo` takes back as it does the user's. It ends a run of typing,
  and so does `sel` alone, as the pointer's move does.
- **Disabled** and `readonly` controls take it as any other: what the user
  cannot change, the program still can.
- **Checked first.** The host checks the whole command before it changes
  anything, and answers `EINVAL`, changing nothing, when: the body does not
  decode (§3.3) or is not such a map; `rev` is missing; no field but `rev`
  is there; the target is not a control, or a field is not for it (the
  table); `value` comes with `text`, `from` or `to`; `from` or `to` comes
  without the other, or without `text`; `from` is past `to`; `sel` is not
  two ints; or a `select` has no option with the value. A missing target
  is `ENOTARGET`, and a detached surface `EDETACHED` (§5.5). When more
  than one holds, the answer is the first of `EDETACHED`, `ENOTARGET`,
  `EINVAL` and `ESTALE`.
- **Positions come last.** They count bytes of the value the program heard,
  so the host checks them only against a value that is still that one: a
  stale command is `ESTALE` whatever its positions, and one that is not
  is `EINVAL` when a position is negative, past the end of its value, or
  inside a code point.

## 7. Resources

A surface loads what the program sent it (§7.1), and from the network only
what the network policy allows (§7.2).

### 7.1 In-band resources

```
ESC ] 7279 ; a=res:id=<id>:type=<MIME type> ; <bytes> ST
```

A **resource** is named bytes with a MIME type, stored per session: a
stylesheet shared by several surfaces, an image, a font.

- **References:** documents refer to a resource as `cid:<id>` (RFC 2392's
  scheme, as HTML e-mail refers to its attachments). A host **MUST** resolve
  `cid:` in URL-valued attributes (`src`, `srcset`, `href` of
  `<link rel=stylesheet>`, `poster`, SVG `href`) and in CSS `url()` and
  `@import`. Those include inline `style` attributes, `<style>` elements and
  stylesheet resources.
- **Its type** says what it is, as a server's `Content-Type` does: a
  stylesheet link or `@import` applies a resource whose type, ignoring
  case and parameters, is `text/css`, and nothing else, as a browser does
  in a page in standards mode.
- **Updates:** sending a resource again replaces it, and every surface that
  refers to it is drawn again. `a=del:id=<id>` deletes it, after which
  references to it fail as if missing.
  - **The same again.** A resend whose id, type as sent and bytes, after
    reassembly (§3.4), match the stored resource changes nothing, and a
    host **MAY** ignore it: it draws nothing again, and is answered as any
    `a=res`. A type is compared as a string, so `text/css` and `text/css;
    charset=utf-8` differ. Ignored or not, it **MUST NOT** change what is
    shown: an animated image, a CSS animation or a transition goes on
    from where it is, scroll offsets stay, and no frame is drawn without
    the resource, such as one without the stylesheet or in a fallback
    font.
- **Late arrival:** a reference to a resource that does not exist yet is
  resolved when it arrives. A placement made with `f=1` hears whether that
  changed the document's height (§5.2).
- **Quota:** the host reports its quota under `limits.resources`. A resource
  that would exceed it is refused with `EQUOTA`. A resource is one message,
  so `limits.message` (§13) also caps the largest resource the host takes.
- **One session's own:** a session's resources are its own. A host
  **MUST NOT** resolve `cid:` against another session's resources, nor let
  a session replace, delete or learn of them, even under the same name. A
  multiplexer that carries several programs' sessions to one terminal
  keeps them apart in the same way.
- **The program's values stand:** a host that rewrites references in order
  to load them (to `blob:` URLs, say) **MUST** still treat the attribute as
  having the program's value: in morphs, in `inspect` (§16), and in event
  details.

### 7.2 The network

The **network policy** decides what a surface may fetch from the network. It
has two halves, and a URL may be fetched only when both allow it.

**The host's half** is what the host allows. Its user sets it, or the page
that embeds it. It lists **sources** per **directive**:

| directive | covers |
| --- | --- |
| `img-src` | images: `<img>`, `srcset`, `<picture>`, `poster`, images in SVG, and images in CSS |
| `media-src` | `<audio>` and `<video>` |
| `font-src` | `@font-face` |
| `style-src` | stylesheets: `<link rel=stylesheet>` and `@import` |

- A source is an origin, `http` or `https` with an optional port
  (`https://example.com`, `http://localhost:8080`), or `https:`, which
  matches every HTTPS origin.
- A host's policy is empty unless its user or embedder grants something.
  The host reports it in its capabilities (`net`, §4).
- A host run by a person (a terminal) **SHOULD** start with an empty policy.
  Every fetch tells a server that the document is being shown, and where
  from; that is the user's decision.

**The document's half** says what it needs:

```html
<meta name="hotty-network" content="img-src https://example.com; font-src https:">
```

- The syntax is CSP's: directives separated by `;`, each followed by its
  sources separated by spaces.
- A document with no such element asks for nothing, and fetches nothing
  from the network.

**Fetching:**
- A host **MUST NOT** fetch a URL unless a source in each half matches it,
  for the directive that covers it.
- It **SHOULD** send no referrer and no credentials (cookies,
  authorization) with what it fetches.
- A reference the policy does not allow fails as a missing resource does.
- What is fetched arrives after the document is laid out, as a late
  resource does (§7.1), and changes its height the same way: a program that
  sizes a surface by its content places it with `f=1` (§5.2).
  The program's value still stands (§7.1).

### 7.3 The base URL

- A document's base URL is the `href` of its first `<base>` element when
  that is an absolute `http` or `https` URL, and `https://hotty.invalid/`
  otherwise. Relative references resolve against it: for fetching, still
  subject to §7.2, and for links (§9). A form's empty `action` resolves
  too, and goes nowhere (§9).
- The base URL grants nothing by itself: a fetch needs the network policy,
  and nothing navigates.

## 8. The host stylesheet

Every surface gets a stylesheet from the host that hands it the terminal's
look. Its rules **MUST** lose to any rule in the document, as a user-agent
stylesheet's do; a cascade layer below all author styles achieves this. It
contains at least:

```css
:root {
  color-scheme: dark;              /* or light: the terminal's */
  --hotty-fg: …;                   /* the terminal's foreground */
  --hotty-bg: …;                   /* and background */
  --hotty-ansi-0: …;               /* … the 16 ANSI colours … */
  --hotty-ansi-15: …;
  --hotty-accent: var(--hotty-ansi-12);  /* dark; ansi-4 when light */
  --hotty-cell-w: …px;             /* one cell, in CSS pixels */
  --hotty-cell-h: …px;
  --hotty-px: …px;                 /* one device pixel, in CSS pixels */
  --hotty-font: <the terminal's font family>, monospace;
  font-family: var(--hotty-font);
  font-size: <the terminal's font size>;
  line-height: var(--hotty-cell-h);  /* so 1rlh is one row */
  color: var(--hotty-fg);
  background: var(--hotty-bg);
  overflow: hidden;                /* §5.3 */
  accent-color: var(--hotty-accent);
}
body { margin: 0; }

/* Controls in the terminal's colours. :where() keeps this rule below the
   state rules after it, such as :disabled. */
:where(input:not([type=checkbox], [type=radio], [type=range]), textarea,
       select, button) {
  color: var(--hotty-fg);
  background: var(--hotty-bg);
  border: 1px solid var(--hotty-ansi-8);
}
button:enabled, input:is([type=button], [type=submit], [type=reset]):enabled {
  background: var(--hotty-ansi-8);
}
::placeholder, :disabled { color: var(--hotty-ansi-8); }
:is(a[href], button, input, select, textarea, summary, [contenteditable]):focus-visible {
  outline: 1px solid var(--hotty-accent);
}
:any-link { color: var(--hotty-accent); }
::selection { color: var(--hotty-bg); background: var(--hotty-accent); }
```

- `prefers-color-scheme` follows the terminal's scheme.
- `prefers-reduced-motion` follows the user's setting on the system the
  terminal runs on: `reduce` when they asked it for less motion,
  `no-preference` otherwise, and when the host cannot tell. When the
  setting changes, the host draws every surface again, as for a new theme.
- **`pointer`, `any-pointer`, `hover` and `any-hover`** follow the
  pointers of the device the host draws on, as a browser's follow its
  own: the primary pointer's accuracy and whether it hovers, and those of
  any pointer the device has. A phone is `pointer: coarse` and `hover:
  none`; a laptop with a touchpad and a touchscreen is `pointer: fine` and
  `hover: hover`, with `any-pointer: coarse`; a device with no pointer is
  `none` in each. When the host cannot tell, they are a mouse's: `fine`
  and `hover`. When the device's pointers change, a mouse plugged in or a
  tablet docked, the host draws every surface again, as for a new theme.
  - **The program hears nothing of them.** What a surface looks like
    follows the device it is drawn on, in every session (§15), and what
    the program hears follows the input as it comes (`pointer`, §9). So a
    document makes its targets big enough for a thumb with `@media
    (pointer: coarse)`, and needs to know nothing of where it is shown.
  - **A surface shown on two devices at once,** where a multiplexer
    relays it to two terminals, matches each device in the host that
    draws it there: thumb-sized rows on the phone and fine ones at the
    desk, from one document.
- **The palette dresses the controls.** Fields, buttons, checks, focus,
  links and selected text take the terminal's colours, not the engine's,
  so they look the same on every host and like the terminal around them.
  A document that styles its own controls wins, as with every rule here.
  - `--hotty-accent` is the terminal's blue: `--hotty-ansi-12` when the
    scheme is dark, `--hotty-ansi-4` when it is light, as plain blue is
    hard to read on most dark backgrounds. A document may use it as the
    terminal's accent.
  - `ansi-8` (bright black) is the dim grey themes give for secondary
    text: borders, buttons, placeholders and what is disabled. A disabled
    button keeps the background, so its text stays legible.
  - The focus ring is the controls': links, buttons, fields, editing hosts
    (`contenteditable`), selects and a `details` element's `summary`. A
    focused container (an element that takes the focus by its `tabindex`, a
    scrolling region, a list) has no ring by default, and a document that
    wants one there gives it one.
- **`--hotty-px`** is one device pixel, `1px` over `scale` (§4), so that a
  border or a rule can be exactly one device pixel thick, or a box
  snapped to device pixels, at every zoom: `border-top: var(--hotty-px)
  solid`.
- When the terminal's theme or font changes, the host updates the
  stylesheet and draws every surface again. The theme is the terminal's
  colours as they are now, including those a program set with OSC 4, 10
  and 11, and those it reset with OSC 104, 110 and 111. A zoom changes `--hotty-px`
  alone, neither `--hotty-cell-*` nor `font-size`: the host draws every
  surface again at the new scale (§5.3).

The custom-property prefix `--hotty-` and the attribute prefix `data-hotty-`
are reserved for this specification.

## 9. Events

```
ESC ] 7279 ; a=ev[:s=<name>]:e=<kind>[:t=<target>] [; <base64 msgpack detail>] ST
```

The host reports what the user did. Events are not replies: they are sent
whatever the value of `q`. Like replies (§3.6), they arrive on the program's
input, interleaved with the user's keys, so a program that places surfaces
reads hotty messages from its input. A detached surface sends none (§5.5).

| `e` | when | detail |
| --- | --- | --- |
| `click` | activating a `button`; an `a` or `summary`; an `input` of type `button`, `submit` or `reset`; or any element with `data-on~=click` | `{"area": area, "mods": int, "pointer": str}`, the element's cells, the modifier keys held and the kind of pointer that clicked (below), with no `pointer` from the keyboard; with `"href": str` and `"url": str` for links (below), `"value": str` when the element has a `value` attribute, and `"count": int` for a repeated click (below), with `"x": int` and `"y": int`, the pointer's step, on an element with `data-steps` (*Steps*, below) |
| `change` | a checkbox or radio button toggled, or an option of a `select` picked (§10.2), at once; a text control or `textarea` whose value changed, when the change is committed: Enter in a text `input`, or focus leaving it (including when the surface loses the keyboard, and focus fixup, §10.1) | `{"checked": bool, "value": str, "rev": int}` for checkboxes and radio buttons, `{"value": str, "rev": int}` otherwise: with the control's `rev` (§6.4) |
| `input` | every edit of a control with `data-on~=input` | `{"value": str, "rev": int}`, with `"sel": [int, int]`, the selection after it, in a text field with `data-on~=caret` (below) |
| `caret` | in a text field with `data-on~=caret`, the user moved the selection, and no `input` says so: a move, a click, or an edit in a field without `data-on~=input` | `{"sel": [int, int], "rev": int}`: the selection, its anchor then its caret, as `a=field` counts them (§6.4) |
| `submit` | a form submitted (a submit button, or Enter in a text field, after the `change` it commits) | `{"fields": [[str, str]]}`: the form's fields, each its name and its value, in tree order, the submitter's included; `[]` for a form with none |
| `press` | the primary button pressed, a tap, or a touch that becomes a drag (§9.1), anywhere in the window of a surface whose `p` is on (§5.2); except a mouse's or a pen's press with Alt held (§9.2), Control with the primary button on macOS, a context click (below), where the pointer passes through (§9.3), and on a backdrop (§5.2). No other button makes one (below) | `{"area": area, "mods": int, "pointer": str}`: the cells of the element `t` names (below), the modifier keys held, and the kind of pointer (below); no `area` without `t`, with `"x": int` and `"y": int`, the pointer's step, on an element with `data-steps` (*Steps*, below) |
| `contextmenu` | a gesture for a context menu (below): a mouse's secondary button where no element with `rightbutton` takes it, a pen's barrel button, a touch's long press, the primary button with Control held on macOS, or the menu key where the host reports it, on an element with `contextmenu` in its `data-on`; except a pointer's with Shift or Alt held (§9.2), where the pointer passes through (§9.3), and on a backdrop (§5.2) | `{"area": area, "c": int, "r": int, "mods": int, "pointer": str}`: the cells of the element `t` names, the pointer's cell (§9.1), the modifier keys held, and the kind of pointer (below); no `c`, `r` and `pointer` from the menu key, and no `area` without `t`, with `"x": int` and `"y": int`, the pointer's step, on an element with `data-steps` (*Steps*, below) |
| `auxclick` | another button (below), pressed on an element with `aux` in its `data-on`, or the secondary button on one with `rightbutton`, and released where it was pressed, without a drag (§9.1) | `{"button": int, "area": area, "c": int, "r": int, "mods": int}`: as a `click`'s, with `"href": str` and `"url": str` when the element is a link and `"value": str` when it has a `value` attribute, but no `count`; with the button, and the pointer's cell and the modifier keys held at the release; no `area` without `t`, but a link's, with `"x": int` and `"y": int`, the pointer's step, on an element with `data-steps` (*Steps*, below) |
| `dragstart` | a mouse's or a pen's primary button pressed, or a touch that drags (§9.1), on an element with `data-on~=drag`, without Alt (§9.2); or another button (below) moved past the slop on one with `aux` as well, or the secondary button on one with `rightbutton` as well (§9.1) | `{"c": int, "r": int, "mods": int, "pointer": str}`: the pointer's cell, the modifier keys held and the kind of pointer, with `"x": int` and `"y": int`, its step, on an element with `data-steps`, `"finger": int` in a touch's drag, and `"button": int` in another button's drag (§9.1) |
| `drag` | during a drag, the element under the pointer changed, or the pointer's step in the dragged element or in `t` (§9.1) | `{"c": int, "r": int, "mods": int}`, with `x`, `y` and `finger` as for `dragstart`, and `"tx": int` and `"ty": int`, the step in `t`, where `t` has `drop` in its `data-on` and `data-steps` (§9.1); on an element with `path`, `"pts": [[int, int, int]]` and a pen's `"pressure": [float]`, the points since the event before (§9.1) |
| `dragend` | the drag ended: the button released or the finger lifted, wherever the pointer is, or something ended it early (§9.1) | as for `drag`, with `"translation": [float, float]` and `"velocity": [float, float]`, how far and how fast the pointer moved (§9.1), `"cut": true` where something other than the release or the lift ended it (§9.1), and `"to": str`, where the release settles, on an element with a release policy (§9.11) |
| `gesturestart` | two fingers on an element with `data-on~=gesture`, one of them past the tap slop, or a touchpad's pinch over it (§9.8) | `{"c": int, "r": int, "fingers": int, "mods": int, "pointer": str}`: the cell under the fingers' centre, how many fingers are down, the modifier keys held, and the kind of pointer, with `"x": int` and `"y": int`, the centre's step, on an element with `data-steps` (§9.8) |
| `gesture` | the gesture's transform changed (§9.8) | `{"scale": float, "rotation": float, "c": int, "r": int, "fingers": int}`, with `x` and `y` as for `gesturestart`: the spread over the spread at the start, the turn since the start in degrees, clockwise, and where the centre is now (§9.8) |
| `gestureend` | fewer than two fingers are left, the touchpad's pinch ended, or something ended the gesture early (§9.8) | as for `gesture`, with the transform at the end, and `"translation": [float, float]` and `"origin": [float, float]`, how far the centre moved and where it began (§9.8); `"to": str`, the zoom notch, on an element with one (§9.11) |
| `wheel` | a wheel or a touchpad's scroll over an element with `data-on~=wheel` (§9.9) | `{"dx": float, "dy": float, "c": int, "r": int, "mods": int, "pointer": str, "precise": bool}`: the CSS pixels it would have scrolled, the pointer's cell, the modifier keys held, the kind of pointer, and whether the device scrolls by pixels, with `"x": int` and `"y": int`, the pointer's step, on an element with `data-steps` (§9.9), and `"offset": [float, float]`, the pointer in the element, on one the wheel moves (§9.11) |
| `wheelend` | the wheel rested over an element it moves (§9.11) | `{"translation": [float, float]}`: how far the wheel moved it, with `"to": str` on an element with a release policy, or the zoom notch a precise Ctrl wheel settled on (§9.11) |
| `coastcancel` | something stopped a coast before it rested (§9.11) | `{"translation": [float, float]}`: where it stopped, counted as `dragend`'s (§9.11) |
| `swipestart`, `swipe`, `swipeend` | a finger or direct touchpad scroll in a swipe zone (§9.13) | the start cell, pointer and signed translation, with `cut` on cancellation, and on `swipeend` `velocity` when it isn't cut |
| `motion` | a stage action commits (§9.12) | `{"rev": int, "travel": [float, float], "drop": str, "camera": [float, float, float]}` |
| `camera` | a stage camera changes, or an input takes it or lets go of it (§9.12) | `{"rev": int, "camera": [float, float, float], "phase": str}` |
| `landed` | a stage's move is over (§9.14) | `{"rev": int}`: the plan's |
| `aim` | while an element is dragged, where its release would settle changed (§9.11) | `{"to": str}`, as `dragend`'s `to` would say now |
| `focus` | the user focuses an element: the surface gains the keyboard, or its focus moves to another of its elements (§10.1); `t` names the element focused | none |
| `blur` | the surface loses the keyboard (§10) | none |
| `fit` | on a surface whose `f` is on (§5.2), the rows the document needs at the placement's width changed | `{"r": int}`: the rows `r=auto` would choose now |
| `hover` | on a surface whose `v` is on (§5.2), the element the pointer is over changed, or the pointer left the window (§9.4) | `{"c": int, "r": int}`: the pointer's cell (§9.1); `{"out": true}` when it left |
| `move` | the pointer moved over an element with `data-on~=move`, with no button held, or the modifier keys held there changed, or it left the element (§9.4) | `{"c": int, "r": int, "mods": int, "pointer": str}`, with `x` and `y` as for `drag`; `{"out": true}` when it left |
| `view` | which elements with `data-on~=view` are in view, or where they are, changed, or whether the document shows its end (§9.5) | `{"in": {str: area}, "end": bool}`: each element in view by its id, with its cells (below) |
| `command` | a key of an edit command the program takes, a menu of the terminal (§10.6), or a pick from the program's menu (§10.7) | `{"name": str, "key": str}`, with `"text": str` for a paste |
| `caps` | a capability changed (§4) | the fields that changed, as the capabilities have them. One that became absent comes as its type's empty value: `"edit": {}`, the host takes no edit commands now (§10.6), and `"features": []`, it has none of them |
| `pointer` | the user pressed, touched or scrolled in the program's screen, surfaces and cells alike, with another kind of pointer than the program last heard of, or for the first time (below) | `{"pointer": str}`: the kind (below) |

- **`t` names an element**, by its id, or a stage action in a `motion`
  event (§9.12), or the area in a zone event (§9.13). It is absent from `camera` and `landed` and where none is meant,
  in a `blur`, a `fit` and a `view`, a `hover` that says the pointer left,
  and where the element found has no id (below).
- **Events of the terminal,** `command`, `caps` and `pointer`, belong to
  no surface, and have neither `s` nor `t`. A zone event also belongs
  to the terminal. It has `t` and no `s` (§9.13).
- **Modifiers.** `mods` is the modifier keys held, as bits: 1 `shift`,
  2 `alt`, 4 `ctrl` and 8 `super` (§10.4), left out when none is. A press,
  a `contextmenu`, a drag's events, a `gesturestart` and a `wheel` carry
  those held at that moment, a click and an `auxclick` those held at its
  release, or with the key that clicked.
- **The kind of pointer.** `pointer`, in a `click`, a `press`, a
  `contextmenu`, a `dragstart`, a `gesturestart` and a `wheel`, is what
  made it, by the names Pointer Events give `pointerType`: `"mouse"`,
  `"pen"` or `"touch"`. A touchpad is `"mouse"`, its clicks, its scrolls
  and its pinches, as in the DOM. It is absent from what the keyboard
  makes: a click by Enter or Space, a `contextmenu` by the menu key. The
  events that follow from one of these, a drag's `drag`, `aim`,
  `dragend` and `coastcancel`, a gesture's `gesture` and `gestureend`, and a
  wheel's `wheelend`, belong to it and carry none. A
  program **MUST** take a kind it does not know as `"mouse"`: later
  versions may add kinds.

**What asks for each event, and how often.** An event is sent only where
the program asked for it, and as often as this table says:

| `e` | asked for by | how long | how often |
| --- | --- | --- | --- |
| `click`, `change`, `input`, `submit` | the element: its kind, or its `data-on` (`click`, `input`) | while it is so | each time |
| `caret` | the element: `caret` in its `data-on` | while it has it | each change, at most one a frame, and before any other event of its field |
| `focus`, `blur` | nothing: the keyboard is always told | — | each time |
| `dragstart`, `drag`, `dragend` | the element: `drag` in its `data-on`, with `aux` for another button's and `rightbutton` for the secondary button's, and `drop` for a target (§9.1) | from a press to its release | for each element, cell or step crossed (§9.1) |
| `gesturestart`, `gesture`, `gestureend` | the element: `gesture` in its `data-on` (§9.8) | from its start until fewer than two fingers are left, or the touchpad's pinch ends | `gesture` each change, at most one a frame (§9.8) |
| `wheel` | the element: `wheel` in its `data-on` (§9.9) | while it has it | summed, at most one a frame (§9.9) |
| `wheelend` | the element: `wheel` in its `data-on` and `data-wheel="move"` or `"move hold"`, on a paced surface (§9.11) | while it has them | once the wheel rests |
| `coastcancel` | the element: `drag` in its `data-on` and `coast` in its `data-release`, on a paced surface (§9.11) | from a release that coasts until it rests | at most once a coast |
| `swipestart`, `swipe`, `swipeend`, `gesturestart`, `gesture`, `gestureend`, `wheel` with no surface | a matching zone (§9.13) | while registered, subject to capture | updates at most once per frame, every start and end |
| `motion` | the stage, `t` names the action | on commit | once |
| `camera` | the stage, no target | while navigating | coalesced, a change of `phase` at once (§9.12) |
| `landed` | the stage, no target: a plan that uses §9.14 or comes after a scrub, and a scrub with an `ms` | until its move is over | once, none for a move cut short |
| `aim` | the element: `aim` in its `data-on`, with a release policy that says where (§9.11) | from a press to its release | each change, at most one a frame |
| `press` | `p=1` on the surface (§5.2) | until `p=0` | each press |
| `contextmenu` | the element: `contextmenu` in its `data-on` | while it has it | each gesture |
| `auxclick` | the element: `aux` in its `data-on`, and `rightbutton` for the secondary button | while it has it | each release where it was pressed |
| `hover` | `v=1` on the surface (§5.2) | until `v=0` | each change, at most one a frame (§9.4) |
| `move` | the element: `move` in its `data-on` (§9.4) | while it has it | each move, at most one a frame (§9.4) |
| `fit` | `f=1` on the surface (§5.2) | until `f=0` | at most one a frame, with the rows of the layout drawn in it |
| `view` | the element: `view` in its `data-on` (§9.5) | while it has it | at most one a frame; while something moves, only as elements come into view or leave it, and once it rests (§9.5) |
| `command` | `a=edit` (§10.6), and an item with a name in the program's menu (§10.7) | until the program takes others, or sends another menu, or leaves the screen | each key, each pick |
| `caps` | the query (§4) | the session | each change |
| `pointer` | the query (§4) | the session | each change of kind (below) |

- **Paced.** On a surface placed with `pace=1` (§5.2), the program's answers
  pace `drag`, `move`, `wheel`, `gesture`, `aim`, `hover`, `caret`,
  `view`, `fit` and `input` as well, and merge what they hold (§9.10).
- **What needs a window.** A surface's `press`, drags, gestures, `wheel`,
  `hover`, `fit` and `view` need a placement the host draws: a surface
  hidden (§5.4), or placed and scrolled out of view, sends none of them.
  When it is drawn again, it reports how what it would say differs from
  what the program last heard: the rows (counted from the placement's
  own, §5.2), the element under the pointer, the elements in view.
- **Detached** (§5.5), a surface sends none, and what the program last
  heard stays as it was: once a document makes the surface the program's
  again, it hears how that differs.
- The order of a `fit` with other events the same change causes is not
  set.

- **The element that reports** a `click` is the nearest one, from the target
  of the click outward, that is one of those kinds. If it has no `id`,
  nothing is reported: the id is the program's handle. A link is the
  exception: its `href` is the handle, and `t` is then absent.
- **Where the element is.** A `click`'s, a `press`'s, a `contextmenu`'s
  and an `auxclick`'s `area`, and each of a `view`'s, is `{"c": int, "r": int, "w": int, "h": int}`: the cells
  the element's border box covers as the user sees it, scrolled (§5.3)
  included. `c` and `r` are the first column and row it touches, counted
  from 0 at the surface's top left cell as a drag's are (§9.1), and `w` and
  `h` the columns and rows it spans. An element partly clipped or scrolled
  away reports its whole area, so `c` and `r` may be negative or past the
  surface. A click from the keyboard carries it too. A program places what
  belongs next to the element by it, as a browser places a select's list
  or a menu by its control.
- **Steps.** Where the element `t` names has `data-steps` (§9.1), a
  pointer's `click`, `press`, `auxclick` and `contextmenu` carry `x` and
  `y`, the pointer's step in it, measured against its box as a drag's
  are, where its `c` and `r` are: at the release for a `click` and an
  `auxclick`, a tap's at its lift. So a canvas that
  takes drags hears where a tap or a right click landed, with
  `data-on="drag click"` or `contextmenu`, or a `press` with `p=1`. None
  comes from the keyboard.
- **Repeated clicks.** A click that quickly follows another on the same
  element carries `count`: its place in that run of clicks, 2 for the
  second click of a double click, 3 for the third of a triple click. The
  host counts as its platform does, by the user's own settings for how
  quickly and how close together the clicks come, and not by a time of
  its own. Every click of a run is reported: a double click is a `click`,
  then a `click` with `"count": 2`. A click on another element, or on
  another surface, starts a new run. A click without `count` is the first
  of its run, and so is every click from the keyboard. A host that counts
  clicks has the feature `count` (§4).
- **A press** is reported whatever it lands on: a control, an element with
  a handler, plain text, or empty space. `t` is the id of the nearest
  element that has one, from the pressed element outward, and absent if
  none has. It is the primary button's alone, as `p` asks for it: the
  other buttons make their own events where an element asks for them
  (below), and are the terminal's elsewhere (Appendix B). It comes before
  every other event the press causes, on this surface or another
  (`change`, `blur`, `focus`), and so before the `click` its release may
  make. A press the host takes for a hyperlink's own
  gesture (below) is the terminal's, and is not reported, and neither is
  a press with Alt held (§9.2), which is the program's.
- **`contextmenu`** comes for what the user's platform makes a gesture for
  a context menu:
  - a mouse's secondary button, unless an element with `rightbutton` takes
    it (below);
  - on macOS, the primary button with Control held, which AppKit makes a
    context click: `ctrl` is left out of its `mods`, so that it reads as
    the secondary button's does, and it is no `press` and no `click`, whatever
    `p` asks for (Appendix B);
  - a pen's barrel button;
  - a touch's long press, unless it drags (§9.1);
  - on a host that reports it, the keyboard's menu key (below).

  An element takes it with `contextmenu` in its `data-on`, a subscription
  of its own, as `click`'s is: the surface needs no `p`, and `p` alone
  never brings one. `t` is the nearest element with `contextmenu`, from
  the pressed element outward, and absent where that element has no id.
  `c` and `r` are the pointer's cell. A host with no such gesture sends
  none, as one with no pointer sends no click.
  - **The button and the gesture are apart,** as in the DOM. An element
    takes the secondary button itself, as a plain button, with
    `rightbutton` in its `data-on`: an `auxclick` with `button` 2 at the
    release, or a drag where it has `drag` too, as another button's are
    (below). For the secondary button, the nearest element with
    `contextmenu` or `rightbutton`, from the pressed element outward,
    decides: where it has `rightbutton`, the press is that element's, and
    no `contextmenu` comes of it, as a page that cancels the DOM's
    `contextmenu` keeps the button for itself. Every other gesture for a
    context menu still makes one there: Control with the primary button,
    a pen's barrel, a long press and the menu key. `rightbutton` names the
    physical secondary button, the left one on a mouse set for the left
    hand.
  - **When.** It comes when the platform opens its own context menus: on
    the press on Linux and macOS, and on the release on Windows, as
    browsers there send theirs; for a touch, once the host takes it as a
    long press. The host decides, by its platform. The press decides which
    element it is for: on the release, it is that element's wherever the
    pointer is then, with the pointer's cell then. From the press to the
    release the pointer is the surface's, its moves go nowhere, and hover
    is held (§9.4).
  - **It does nothing else.** No `click` on its release, no drag, no
    selection, no change of focus or of the keyboard (§10.1), and the
    terminal's menu does not open. What it means is the program's: the
    program opens a menu of its own for the element (Appendix B).
  - **Only where asked.** Over an element without `contextmenu`, inside or
    outside a surface, the gesture is the terminal's, as over the cells,
    and the surface hears nothing of it.
  - **The menu key.** A host **MAY** report `context_menu` and `shift+f10`
    (§10.4) as `contextmenu` while a surface has the keyboard. It does so
    only where the key would reach the program as ordinary input (§10.2),
    and the focused element, or one around it, has `contextmenu` in its
    `data-on`. The event is then that element's, with no `c` and `r`, and
    no Shift of the key's own in `mods`, and the key does not reach the
    program. With nothing focused (§10.1), none comes, and the key is a
    key. A host that does not report the key leaves it a key, so a
    program that offers a menu from the keyboard takes those keys as well.
  - **Shift and Alt** make a pointer's gesture the terminal's or the
    program's (§9.2).
- **Another button** is a mouse's button other than the primary and the
  secondary: the middle button, back and forward, and any other the
  platform reports. What the platform makes one of them is one, such as a
  touchpad's three-finger tap, which Linux makes the middle button. Its
  `button` is its number as the DOM gives it: 1 the middle button, 3
  back, 4 forward. A button the DOM has no number for is 6 or more, in the
  order the platform numbers its buttons (HOST.md). The secondary button,
  2, is taken with `rightbutton` (above), and what follows holds for it
  there, with `rightbutton` for `aux`. A host **MUST NOT** send
  `button` 5 in this version: Pointer Events give it to a pen's eraser.
  - **One subscription for every button.** An element takes them all with
    `aux` in its `data-on`, as `contextmenu` is one subscription for every
    gesture of a context menu: the surface needs no `p`, and `p` alone
    never brings one. `aux` never takes the secondary button: its
    `auxclick` comes with `rightbutton`, as the DOM's comes for every
    button but the primary, and only there is the secondary's
    `contextmenu` not sent (above).
  - **One event, at the release.** The press reports nothing. It is the
    press of the nearest element with `aux`, from the pressed element
    outward, that is not a hyperlink (below), and until the button is
    released the pointer is the surface's, as in a drag (§9.1); its moves
    go nowhere, unless the element drags (below). A release where that
    element is again the nearest with `aux` under the pointer reports
    `auxclick`, with its `button`, `c` and `r`, the pointer's cell, and
    the modifier keys held then: the press decides (§9.2), so a key
    pressed in between changes only `mods`. A release anywhere else
    reports nothing. What ends a drag early (§9.1) ends it, with no
    `auxclick`, and nothing says so. For the secondary button, the element
    is found at the release as at the press: the nearest with
    `rightbutton` or `contextmenu`, which must be the press's, with
    `rightbutton`.
  - **Drags.** An element with `drag` as well as `aux` in its `data-on`
    is dragged with these buttons too, and one with `drag` and
    `rightbutton` with the secondary (§9.1): moved past the slop before
    its release, the press is a drag, whose `dragstart` has its `button`,
    and its release makes no `auxclick`, wherever it ends.
  - **Without an id**, the element is reported with no `t` and no `area`,
    as for `contextmenu`. A link is the exception, as for a `click`: its
    `auxclick` carries its `href`, and its `area`.
  - **It does nothing else.** No `click`, no selection, no change of focus
    or of the keyboard (§10.1), and the terminal does nothing with it: no
    paste, no mouse report to the program.
  - **One button at a time.** While a press a surface took is held (a
    primary press or a drag, a context menu's press, or another
    button's), a press of any other button is not reported and goes
    nowhere: not to the terminal, nor to the program's mouse reporting,
    until every button is released. Its release goes nowhere too. The
    other way round, while a press the terminal took is held (another
    button's over an element without `aux`, say), any other press is the
    terminal's too, over a surface as well, until every button is
    released, as a gesture with Alt is the program's to its end (§9.2).
  - **Only where asked.** Over an element without `aux`, inside or outside
    a surface, the press is the terminal's, as over the cells, and the
    surface hears nothing of it; the secondary button's is a
    `contextmenu` where an element asks for one, and the element's own
    where it has `rightbutton` (above). The terminal does what it does
    with the press there: it pastes, say, or reports the press to a program that
    reads the mouse. A paste it makes of the press is its own paste
    (§11): while a text field has the keyboard, it goes into that field,
    and not to the program. A press on a hyperlink is the
    terminal's too, unless an element with `aux` holds it: a hyperlink
    belongs to the terminal (below), and its own `aux` counts for nothing.
    An `auxclick` never carries a hyperlink's `href`.
  - **A text field pastes.** Where the terminal's middle press pastes (the
    primary selection on Linux, or what the host's setting says, such as
    Ghostty's `middle-click-action`), a middle press on a text field
    (§10.2) is the field's, as in a browser. The field takes focus, and
    its caret goes to the pointer, as a click on it would put them
    (§10.1). What the terminal would paste goes in there, as its paste
    does (§11), with the field's own `input`, `caret` and `change`.
    Nothing else hears of the press. A field with `aux` in its
    own `data-on` takes the press as any element does, and the surface
    reports it. An `aux` on an element around the field does not take it.
    Elsewhere, and for back, forward and the later buttons, a field is like
    any other element.
  - **A host that cannot keep a button's own action** from its platform,
    such as a browser's history navigation for back and forward, does not
    report that button (HOST.md). It stays the platform's wherever it is
    pressed. A program offers another way to do what a button does, a key
    or a control, as it does for a context menu (above).
  - **Buttons a program does not use.** A program **MUST** ignore an
    `auxclick` whose `button` it does not use, and a drag whose
    `dragstart` has one: later versions report more buttons.
  - **Shift and Alt** make it the terminal's or the program's (§9.2).
- **The kind changed: `pointer`.** A program that draws in its cells,
  whose mouse reports carry no kind, or one that adapts before any element
  asks, hears which kind of pointer the user is using now. The host sends
  `pointer` when the user presses, touches or scrolls anywhere in the
  program's screen, over its surfaces and its cells alike, with another
  kind than the one the program last heard of, or for the first time in
  the session. Each query starts the session's again: the next input
  sends `pointer` whatever kind the program heard before it, since a new
  query is often a new program.
  - **A detached surface** sends nothing (§5.5), `pointer` included:
    input over it is not the program's.
  - **First.** It comes before everything the input itself makes: a
    `press`, a mouse report in the cells, a `wheel`.
  - **Input the terminal keeps counts too:** a touch that scrolls the
    scrollback is a touch, and a press with Alt held is a press (§9.2). A
    move alone counts for nothing, a pen's hover included, since platforms
    make mouse moves of touches. The keyboard is no pointer.
  - **Until the first one,** a program knows nothing of the user's
    pointer, and draws for a mouse. What a surface shows has its media
    features from its first frame (§8).
  - **A multiplexer** that passes hotty through sends each pane's program
    its own: for input in the pane's part of whichever terminal shows it,
    with another kind than that program last heard of. It knows the kind
    from the `pointer` events of the terminal that shows the pane, and
    sends the pane's before it passes on what the input made.
- **Links.** A link's detail carries `href`, the program's value, and `url`,
  the `href` resolved against the document's base URL (§7.3). `url` is
  absent when it would be under `https://hotty.invalid/`.
- **A surface never navigates.** A click on a link is an event, and the
  program decides what it means: it may show another page, or ask its
  platform to open the link. The host never opens a link itself, whatever
  the gesture, except a hyperlink (below). Forms never submit anywhere:
  `submit` is all that happens.
- **Hyperlinks.** A link with `target="_blank"` is a hyperlink, as OSC 8
  makes one of text in cells. It belongs to the terminal, not the program.
  The host **MUST** treat it exactly as it treats an OSC 8 hyperlink:
  - the same gesture opens it;
  - hovering it gives the same feedback, such as the pointer and the
    address;
  - the same policies apply, such as the schemes it opens, a confirmation,
    and a setting that turns hyperlinks off.

  Its address is its `url`: a link without one is not a hyperlink. A click
  on a hyperlink is not reported, and neither is another button's press on
  it (above).
- **Local behaviour stays local.** HTML's own default actions happen in the
  host without a round trip:
  - focus, the caret and typing in text fields, and a middle press's
    paste into one (above);
  - toggling checkboxes, radio buttons and `<details>`;
  - hover, and the pointer's shape: `:hover` needs no program (a
    placement may still ask to hear where the pointer is, §9.4). Over a
    surface, a host that shows a pointer shows the one the document asks
    for (CSS `cursor`, and as in a browser, a pointer over a link and a
    text cursor over text). Over a hyperlink it shows what it shows over
    an OSC 8 hyperlink;
  - selecting text, where CSS `user-select` allows it (§11).
- **Gestures that scroll are the terminal's,** except over a document that
  scrolls (§5.3), which takes them while it can move that way, and past
  its edge on the alternate screen keeps those along its axes (§5.3), and
  over an element that takes the wheel (§9.9). A wheel, a touchpad's
  scroll, or a touch drag over any other surface, unless it drags an
  element (§9.1) or makes a gesture (§9.8), does what it would do over the
  cells beneath it. That is scrollback, or on the alternate screen, the
  program's wheel input.
  The host **MUST** pass them on, with the position of the pointer or the
  finger. Taps and long presses, and clicks and drags (§9.1) that do not
  begin with Alt held (§9.2), stay the surface's. Over the cells, a
  program can take a finger's drag as the mouse's (§9.6).
- **The detail** is a msgpack map (§3.3), base64-encoded. Values are the
  program's (§7): an `href` is reported as the document has it. A detail
  that would have no field is left out, with no payload.
- **Unknown kinds.** A program **MUST** ignore an event whose kind it does
  not know: later versions add kinds (§15).

### 9.1 Drags

An element opts in to drags with `drag` in its `data-on`, as it opts in to
clicks with `click`. A **drag** is a press of a mouse's or a pen's primary
button on such an element, the moves of the pointer while the button is down,
and its release; or a touch on such an element that does not pan (below), the
finger's moves, and its lift; or, on an element with `aux` as well, a press of
another button (§9) that moves past the slop (below), its moves and its
release, and on one with `rightbutton` as well, the secondary button's. A program hears through drags what a click
cannot carry: a range dragged across a grid, a handle dragged to where it is
let go. An element that is only a place to drop on opts in with `drop`
(below): a drag can go to it, and it is never dragged itself.

- **Three events:**
  - `dragstart`, on the press (a touch's, and another button's, once it
    drags, below). `t` is the element that opted in: the nearest one, from
    the pressed element outward, with `drag` in its `data-on`; for another
    button, the nearest with `aux` (§9), where it has `drag` too, and for
    the secondary, the nearest with `rightbutton` or `contextmenu`, where
    it has `rightbutton` and `drag`. If it has
    no `id`, there is no drag: another button's press there is as on an
    element with `aux` alone, an `auxclick` without `t` on its release
    where it was pressed (§9).
  - `drag`, each time the element under the pointer changes. `t` is the
    nearest element with an `id` and `drag` or `drop` in its `data-on`,
    from the one under the pointer outward, and absent where there is none,
    outside the window included. While there is no `t`, a `drag` is sent
    each time the cell under the pointer changes instead. A `drag` is also sent
    each time a step (below) changes: `x` or `y` in the element dragged,
    `tx` or `ty` in `t`. A move that changes several of these, the element
    or the cell included, sends one.
  - `dragend`, once, on the release, wherever the pointer is. `t` is as
    for `drag`.

  A drag therefore costs a few events for each element it crosses, and one
  for each step, not one for every move.
- **The detail** of each is `{"c": int, "r": int, "mods": int}`, with
  `"x": int` and `"y": int` on an element with steps, in `drag` and
  `dragend`, `"tx": int` and `"ty": int` where `t` is a drop target with
  steps (below), in a touch's drag `"finger": int` (below), in
  `dragstart`, `"pointer": str`, the kind of pointer (§9), and in another
  button's, `"button": int`, its number (§9); in a `dragend`,
  `"translation"` and `"velocity"` (below); and in a `dragend` that ends
  a drag early, `"cut": true` (below):
  - `c` and `r` are the column and the row of the surface under the
    pointer, counted from 0 at the surface's top left cell, not its
    window's (§5.2). They go on counting outside the surface: negative
    above it and to its left, its size or more below it and to its right.
    A program that scrolls while the pointer is past an edge knows how far
    past it the pointer is.
  - `mods` are the modifier keys held (§9), left out when none is. Alt
    is never in `dragstart`'s: a press with Alt held starts no drag
    (§9.2). Alt pressed later is reported, and the drag goes on.
- **Where and how fast it was let go.** A `dragend` also carries
  `"translation": [float, float]` and `"velocity": [float, float]`, across
  and down, so a program places what was dragged, or throws it, without
  steps:
  - `translation` is how far the pointer moved from where the drag began
    (the press, a touch's touch-down) to the release, in the surface's CSS
    pixels.
  - `velocity` is how fast it was moving when it was let go, in CSS pixels
    per millisecond: the travel from the last move at or before 100 ms
    before the release (else from the press) to the release, over the time
    between them, taken as 1 ms at least. A pointer held still that long
    before the release has `[0.0, 0.0]`.
  - A `dragend` with `cut` (below) carries both, as they were when the
    drag was cut.
- **Where in the element: steps.** An element may say how many steps its width and its height are divided into, with
  `data-steps="<x>"` or `data-steps="<x> <y>"`: whole numbers from 0 to
  2^53 − 1 (§3.3), `0` for none along that axis. A slider from 0 to 20
  has `data-steps="20"`, a vertical one `data-steps="0 20"`. Each event of a drag of it then says where in
  it the pointer is:
  - `x`, when the first count is not 0: the pointer's distance from the
    left edge of the element's border box, over the box's width, times
    the count, rounded to the nearest whole number (a half up), and
    clamped to 0 and the count. A box with no width gives 0.
  - `y`, when the second count is not 0: the same, from the top edge, over
    its height.

  The element is the one `dragstart` names, whatever `t` says later, and
  its box is where the user sees it at the time, scrolled (§5.3)
  included. The step is measured against it wherever the pointer is: over
  another element, outside the surface, or outside the window. So a
  slider follows a finger that slips off its track until it lifts, as a
  browser's range input does. Its counts are the ones it has when the
  drag starts. A value that is not one or two whole numbers in that range
  gives no steps. If the element leaves the document during the drag, `x`
  and `y` stay as they last were, as they do in a `dragend` that ends a drag
  early (below).
- **Where in the target.** When `t` has `drop` in its `data-on` (below)
  and steps, `drag` and `dragend` also say where in `t` the pointer is:
  `tx` and `ty`, measured against `t`'s border box as `x` and `y` are
  against the dragged element's, by the counts `t` has at that moment. So
  a list splits a row with `data-on="drag drop"` and `data-steps="0 1"`
  into halves, for an item to land before or after it, and a tree splits a
  folder with `data-steps="0 2"` into before, into and after: a quarter, a
  half and a quarter. Where there is no `t`, or it has no `drop` or no
  steps, there is no `tx` or `ty`, so a slider's drag over itself carries
  only `x`; a `dragend` that ends a drag early (below) has none either.
- **Precise drags: every point.** A drag's events say where the pointer
  is now, and skip the moves between them: one is sent for each step
  crossed, and a paced surface merges them (§9.10). An element that needs
  the path, as a brush or a lasso does, adds `path` to its `data-on`
  beside `drag`. Each `drag` and `dragend` of it then also carries
  `"pts": [[x, y, ms], …]`: each move the platform reported since the
  event before, as the step it was at, oldest first, the last one at `x`
  and `y`.
  - `ms` is the whole milliseconds since the drag's press (a touch's
    touch-down), all on one clock: the platform's where it times the
    press and the moves, else the host's. Counted from the start, it never drifts as small gaps rounded
    would, and a brush whose width follows its speed reads it.
  - A pen's drag also carries `"pressure": [float, …]`, the pen's
    pressure at each point, from 0 to 1: one value for each point of
    `pts`, or none. A mouse's and a touch's carry none, nor does a host
    that cannot read it.
  - The steps are the element's own (above), so a brush asks for fine
    ones, `data-steps="4000 3000"`. An axis without steps is 0 in each
    point; with no steps on either axis, `path` adds nothing.
  - A touch's drag per finger (below) takes its element's `path`.
- **A place to drop on.** An element with `drop` in its `data-on` and an
  `id` can be `t` without being dragged. A press on it starts no drag of it
  (one of an element around it that opts in to drags starts as before), and
  its text can be selected as any other's (§11). An element with both is
  dragged and dropped on.
- **The pointer is the surface's until the release,** or the finger until
  it lifts, as a page's `setPointerCapture` makes it an element's. Every
  move goes to the drag, wherever the pointer is: over the cells, over
  another surface, or outside the terminal's window where the platform
  allows it. None of it reaches anything else: no other surface, no
  `hover` (§9.4), and no mouse reporting to the program.
- **A drag selects no text.** A press on an element that opts in starts no
  text selection, whatever its CSS, as if it had `user-select: none` (§11).
- **A touch drags only an element that opts out of panning.** A touch on an
  element that opts in is a drag, rather than a scroll, when the
  `touch-action` that Pointer Events determine for the touched element
  allows no pan along the touch's first move. That value is the touched
  element's own, with its ancestors', up to and including the nearest
  element that scrolls (§5.3), as the document's CSS sets them: what a host
  sets for its own handling of touch does not count. The host takes the
  first move once the touch has gone past its tap slop, along the larger of
  the two deltas. A tie, a move as far across as down, counts as a pan
  where the value allows a pan along either axis, and otherwise as a drag.
  `pan-x` allows a horizontal pan, `pan-y` a vertical one, and `auto` and
  `manipulation` both; `pan-left` and `pan-right`, or `pan-up` and
  `pan-down`, count as their axis where the host's CSS engine parses them,
  which not every engine does. Any other value, `none` and `pinch-zoom` included, allows neither. Elsewhere
  `touch-action` changes nothing: a touch that does not drag pans as §5.3
  and §9 say.
  - Where the value allows both pans, as the initial `auto` does, nothing
    changes: a touch drag scrolls (§9), and a tap is a click, which only
    `click` reports.
  - **A touch presses when it becomes a drag,** and at that moment is a
    press as a mouse's is (Order, below): `press`, if the placement asked
    for it, then `dragstart`, both for where the touch began (its cell,
    and its step), then everything else the press causes. If the finger
    is by then over another element than the one `dragstart` names (or,
    where that names none, another cell), or at another step, a `drag`
    for where it is follows.
  - **A touch the host takes as a pan** presses nothing, and stays a pan to
    its end.
  - **A touch that lifts before going past the slop** is a tap, or a long
    press if held past the host's long-press time. Each is what it is on
    any other element (§9): a tap presses at its lift. A long press on an
    element with `contextmenu` in its `data-on`, or inside one, is a
    `contextmenu` (§9), made when the host takes the touch as one. A long
    press becomes a drag only where an element asks for it (below).
  - **Alt.** A touch that begins with Alt held is never a drag. `mods` are
    the modifier keys held on a keyboard when the finger touched, and as
    for a mouse after.
- **A long press drags where an element asks: `data-drag="hold"`.** An
  element with `drag` in its `data-on` and `hold` in its `data-drag` is
  also dragged by a touch held on it. A list then scrolls under a finger
  that swipes across its rows, and a finger that rests on a row picks it
  up. `data-drag` holds words separated by spaces, as `data-on` does, and
  a word a host does not know says nothing.
  - **Which long press.** The element is the one a drag of the touch
    would name: the nearest with `drag` in its `data-on`, from the touched
    element outward. Where it has an `id` and `hold`, a long press of the
    touch (above) is a drag of it, with the same time and the same slop
    as any long press. An element with `contextmenu` in its `data-on`
    takes the long press instead only where it is nearer the touched
    element, inside the dragged one; an element with both is dragged.
  - **The long press is the press.** When the host takes the touch as a
    long press, it presses as a touch that becomes a drag does (above):
    `press`, if the placement asked for it, then `dragstart`, both for
    where the touch began, then everything else the press causes. From
    then on the finger's moves are the drag's, whichever way they go and
    whatever `touch-action` allows, and its lift ends it. No `contextmenu`
    comes of the touch.
  - **Its lift is no click,** wherever it ends, as a long press's is none
    (§9).
  - **Before the long press, nothing changes.** A first move past the
    slop is decided as above: it drags at once where the `touch-action`
    allows no pan along it, and pans otherwise, and a lift is a tap. So
    under the initial `touch-action: auto` a touch drags the element by a
    long press alone.
  - **A mouse and a pen** drag it from the press, as any other element:
    `data-drag` says nothing to them.
- **A drag per finger.** A finger that touches while others are down is
  decided on its own, as a first finger is (above), while every other
  finger down drags or is still undecided:
  - **It drags** where the element it touched opts in and its
    `touch-action` allows no pan along its first move, the element
    another finger drags included, on this surface or another. It taps,
    or is held as a long press, as a first finger does. **It never pans:**
    a finger that would pan beside one that drags does nothing until it
    lifts, and neither scrolls nor reaches the terminal. So a game's
    joystick takes one thumb while its fire button takes the other, and a
    mixer's two faders a finger each.
  - **`finger`** is in each event of a touch's drag: a small number the
    host gives the finger when it touches, the lowest that no finger down
    holds, so `0` for the first. A program pairs a `dragstart`, its `drag`
    and its `dragend` by it, and by `s`, since each finger's events go to
    the surface it touched. A mouse's and a pen's drags have none.
  - **Its press** is a press as any other (Order, below): it moves focus,
    and on a placement with `p` on sends `press`. A finger that lifts
    before going past the slop while another is down is a tap, and the
    host makes it one, with its press at the lift and the `click` of what
    it touched (§9), since a browser makes no click of a tap among other
    fingers.
  - **Once a finger pans,** every other finger is the host's, as the pan
    is: a finger that touches while one pans, and one still undecided
    when another begins to pan, does nothing on any surface, and the
    surface hears nothing more of either until every finger lifts. What
    the host does with them, a pinch or a two-finger pan, is its own.
  - **On an element with `gesture`,** two fingers are a gesture instead,
    whatever the first was doing (§9.8).
- **Another button's drag** begins once the pointer, with the button
  held, goes past the host's slop from where it was pressed: the distance
  a click may wander, as for a touch. Its `dragstart` then has the
  `button`, and the cell and the step where the press was; if the pointer
  is by then over another element than the one it names (or, where it
  names none, another cell), or at another step, a `drag` for where it is
  follows. A release before then is the `auxclick` (§9). Its `drag` and
  `dragend` carry no `button`: they belong to the gesture that `dragstart`
  began. Its release reports neither `click` nor `auxclick`, wherever it
  ends: a pan that comes back to where it began is not a click (Appendix
  B). Shift, Alt and one button at a time are as for any press of the
  button (§9, §9.2).
- **Order.** The press that starts a drag is a press like any other
  (§10.1). `press`, if the placement asked for it, comes first, then
  `dragstart`, then everything else the press causes (`change`, `blur`,
  `focus`). On the release, `dragend` comes before any `click`. Another
  button's drag is the exception: its press moves no focus and selects
  nothing, as §9 has it for another button, and it has no `press`.
- **A drag is a click only where it began.** When it ends on the element
  it started on (the nearest element with an `id` and `drag` in its
  `data-on`, from the one under the pointer outward, is `dragstart`'s `t`;
  without `drop`, that is `dragend`'s `t`), its release is the click it
  would have been without the drag: an element with `click` in its
  `data-on` as well reports `click`, after `dragend`. A drag that ends
  anywhere else reports no `click`. So does a touch's: one that lifts on
  the element it began on reports `click` after `dragend`.
- **What ends a drag early.** The host sends `dragend` at once, with no
  `t`, the last cell the pointer was on, and `"cut": true`, when before
  the release:
  - the surface's placement goes away (`a=hide`, or its line leaving the
    screen);
  - a new document replaces the surface's (`a=doc`);
  - the host loses the pointer, or a finger: the platform cancels its
    touch;
  - or, in a touch's drag, a gesture takes it over (§9.8).

  The first two end every drag of the surface, each finger's; the last
  two the drag of that pointer or that finger. `cut` tells such a
  `dragend` from one at a release off every element, which has no `t`
  either: a whiteboard drops a stroke a pinch cut short, and keeps one
  the user let go of. A `dragend` at the release or the lift has no
  `cut`.

  A surface that is detached or deleted during a drag reports nothing more
  (§5.5). Nothing else ends a drag: neither a delta nor a new placement
  (moving the surface, or showing another window of it).

### 9.2 Presses with Alt

A press of any button (§9) with Alt held is the program's, never a
surface's. Wherever it lands, in any window and whatever
its `z`, the host handles it as a press on the cells beneath the surface.

- **With mouse reporting on,** the program hears it as it hears a press on
  the cells, Alt included: in the SGR encoding, `CSI < 8 ; <col> ; <row> M`
  for the primary button, `CSI < 10 ; <col> ; <row> M` for the secondary,
  and each other button's code with 8 added to it: `CSI < 9` for the
  middle button, `CSI < 136` and `CSI < 137` for back and forward.
  With mouse reporting off, the terminal does what it does with such a
  press on the cells, such as starting a rectangular selection.
- **The surface hears nothing of it.** No `press`, whatever `p` asked for,
  no `contextmenu`, no `dragstart`, and no `click` or `auxclick` on its
  release. It takes no focus, starts
  no selection, and opens no hyperlink. The surface under the pointer is no
  longer hovered: the pointer has left its window (§9.4).
- **The keyboard** goes back to the terminal, as on a click on the cells
  (§10.1): a surface that had it sends `blur`.
- **The gesture is the program's until the release.** Every move and the
  release go where those of a press on the cells go, over any surface, and
  none of them reaches a surface.
- **The press decides,** and the keys held later change nothing. A drag
  that a press without Alt began stays the surface's when Alt is pressed
  during it (its `mods` then have Alt, §9.1). A gesture that a press
  with Alt began stays the program's when Alt is let go.
- **On macOS, Alt is Option**, whether or not the terminal makes Option
  type as Alt for keys (Ghostty's `macos-option-as-alt`, say). That setting
  is about text, and a press has none.
- **Mouse and pen only.** A tap is a click whatever the keys held, and a
  touch with Alt held scrolls (§9.1).
- **Shift gives the terminal its buttons.** A press of any button but the
  primary with Shift held is the terminal's, even over an element with
  `contextmenu`, `aux` or `rightbutton` in its `data-on`, and over a text field: the host
  handles it as that press on the cells beneath the surface, and the
  terminal does what it does with one, such as opening its own menu, with
  copy and paste, for the secondary button, or pasting for the middle one,
  where its paste goes (§11). Shift is the terminal's way past a
  program's mouse reporting too. The surface hears nothing of it, as of a
  press with Alt, and the program no `contextmenu`, `auxclick` or drag.
  It moves no keyboard: a
  surface that has it keeps it. A primary press with Shift held is as
  without it, except Control with the primary button on macOS, a gesture
  for a context menu (§9), which Shift gives the terminal as it gives the
  secondary button.

### 9.3 Where the pointer passes through

A surface that only shows something, such as a frame drawn around cells,
should not keep the pointer from them. On a host with the feature
`passthrough` (§4), a surface takes the pointer only where an element is
there for it: where CSS hit testing finds an element at the point, as a
browser's does. Hit testing skips every box whose `pointer-events` is
`none`; the property inherits, so `html { pointer-events: none }` makes a
surface take no pointer, and an element in it with `pointer-events: auto`
takes it back over its own box.

Where a window takes no pointer, the pointer **passes through** it, as if
the window were not there:

- **To what is below:** the topmost other window at that point that takes
  the pointer there, or else the cells. Over the cells, the terminal does
  what it does with the pointer over cells: with mouse reporting on, the
  program hears presses, releases and motion as it hears them over cells
  (the SGR encoding, say), and the pointer has the shape the terminal
  gives the cells (the one the program set with OSC 22, for instance).
- **The press decides,** as in §9.2: a gesture whose press passed through
  is not the surface's until its release, wherever the pointer goes, and a
  gesture whose press a surface took (a drag, §9.1) stays that surface's
  over the parts that take no pointer.
- **The surface hears nothing of it:** no `press`, whatever `p` asked for,
  no `contextmenu`, no `dragstart`, no `click` and no `auxclick`; it takes no focus and starts no selection.
  A press passing through takes the keyboard back as a click on the cells
  does (§10.1). The pointer there hovers nothing in the surface, and
  `:hover` matches nothing under it: it is out of the window (§9.4).
- **Gestures that scroll** reach the cells as everywhere (§9).

A host without `passthrough` gives a window the pointer wherever it is
(§5.3). A program that relies on the cells under a surface hearing the
pointer checks for `passthrough`, and otherwise keeps its surfaces off the
cells whose pointer it needs.

### 9.4 Hover

Hover stays local (§9): `:hover` and the pointer's shape need no program.
A program that asks, with `v=1` on the surface (§5.2), also hears where the
pointer is over the window, element by element: to show a hint of its own
for what is under it, or to know that the pointer has gone from what the
program draws itself, such as cells it lit while the pointer was over them.

- **Over the window.** `hover` is sent each time the element the pointer
  is over changes. `t` is the nearest element with an `id`, from the one
  under the pointer outward (the innermost one `:hover` matches), and
  absent where none has an id. The detail is `{"c": int, "r": int}`, the cell
  of the surface under the pointer, counted as for drags (§9.1): from the
  surface's top left cell, not its window's.
- **Out.** `hover` with no `t` and the detail `{"out": true}` is sent
  when the window loses the pointer. A window has the pointer while it
  receives it (§5.3): the pointer is in it, it is the topmost window there,
  and on a host with `passthrough` it takes the pointer at that point
  (§9.3). It loses the pointer when the pointer:
  - moves onto the cells, or onto another window;
  - moves onto a part of it that lets the pointer through (§9.3);
  - leaves the terminal's window, or the host loses it otherwise;
  - is pressed with Alt (§9.2): the gesture is the program's, and hovers
    nothing until its release.

  The pointer is in at most one window at a time. Moving from one window
  to another, the first one's out comes before the second one's `hover`.
- **Only changes.** A `hover` is sent when `t`, or whether the window has
  the pointer, differs from what the program last heard: neither a move
  within an element nor a new cell sends one. A surface starts from out
  when `v` is turned on. A host **MAY** send only the last of the changes
  between two frames it draws, so at most one per surface per frame.
- **A held button holds hover.** From a press a surface takes to its
  release, no surface sends `hover`: the pointer is the gesture's, and a
  drag reports its own targets (§9.1). At the release, the surface reports
  where the pointer is now, if that differs from what the program last
  heard, after every other event of the release (`dragend`, `click`, `auxclick`,
  `change`, `focus`, `blur`). A window the pointer is then in, another one
  included, reports it at the pointer's next move. A press itself sends no
  `hover`.
- **Mouse and pen.** A touch's moves scroll (§9), drag (§9.1), or make a
  gesture (§9.8), and hover nothing. At a tap's release, or the lift that ends a touch's drag,
  a host **MAY** report what the finger was on, as browsers leave `:hover`
  on what a tap touched.
- **Not the keyboard's.** Focus moving, to the surface or away from it,
  changes nothing: a window reports the pointer whether or not it has the
  keyboard (§10).
- **Under a pointer that does not move.** When a delta, a new document, a
  resource, or a new placement changes what lies under a pointer that has
  not moved, a host **MAY** report it only at the pointer's next move.
- **Lifetime.** It holds until the program turns `v` off (§5.2), across
  placements and documents. Hidden, or scrolled out of view, a surface
  sends none, and goes on from what the program last heard once it is
  drawn again (§9): an element with the same id under the pointer is not
  reported again. A detached surface sends none (§5.5); once a document
  makes it the program's again, it hears how the pointer differs from
  what it heard last.
- **Where in an element: `move`.** An element with `move` in its
  `data-on` hears where the pointer is over it while no button is held,
  as a drag hears it while one is: a whiteboard's arrow follows the
  pointer between clicks, the shape it would bind to lights up, an eraser
  shows what it would take. It needs no `v`.
  - **`move`** is sent when the pointer moves over the element, or over
    an element inside it: `t` is the nearest element with `move` in its
    `data-on`, from the one under the pointer outward, and where it has no
    `id` nothing is sent. The detail is `{"c": int, "r": int, "mods":
    int, "pointer": str}`: the pointer's cell, counted as a drag's are
    (§9.1), the modifier keys held, and the kind of pointer (§9); on an
    element with `data-steps`, `x` and `y`, its step, measured as a
    drag's are.
  - **The modifiers.** A key that changes the modifiers held while the
    pointer is over the element sends a `move` too, with the new `mods`:
    Ctrl held over a whiteboard turns an arrow's binding off before the
    pointer moves.
  - **At most one a frame,** the last of the moves between two frames
    the host draws, and on a paced surface as the program's answers allow
    (§9.10).
  - **Out.** When the pointer leaves the element, `move` with its `t` and
    `{"out": true}`: onto an element outside it, onto the cells or another
    window, out of the terminal's window, to a part that lets it through
    (§9.3), or when a button is pressed, before the press's own events.
    It needs the feature `hover` (below). While a button is down no
    `move` is sent, as no `hover` is (below), and the press's own events
    say where the pointer is.
    After the release, the next move over an element with `move` sends
    one.
  - **A mouse and a pen.** A pen that hovers moves the pointer, and a
    touch moves none: a finger's moves scroll, drag or make a gesture.
  - Over a backdrop (§5.2), or where the pointer passes through (§9.3),
    none is sent.
- **Detection.** The feature `hover` (§4). Where it is absent, a program
  never hears that the pointer has left for a surface, and does not keep a
  state of its own that waits for it: it clears it on the next thing it
  hears instead, a key or a press.

### 9.5 View

Scrolling is local (§5.3). A program that marks elements with
`data-on~=view` hears which of them are in view, as a browser's
`IntersectionObserver` tells a page: to mark the section a reader is in, as
a table of contents does, or to fetch what comes into view.

- **In view.** An element with `view` in its `data-on` and an `id` is in
  view while some of its border box is shown: inside the window (§5.2), and
  neither scrolled away nor clipped by a box that holds it (§5.3). One that
  is not rendered (`display: none`, `visibility: hidden`) is not in view,
  and one without an `id` is never reported. Where it is shown counts,
  what the host shows of a drag, a gesture, a coast or the wheel included
  (§9.11).
- **Near the view: `data-view-margin`.** On an element with `view` in its
  `data-on`, it grows the box the element is in view of, as
  `IntersectionObserver`'s `rootMargin` does: one to four values in `px`
  or `%`, in the order CSS's `margin` takes them, a percentage being of
  that box's height for the top and the bottom and of its width for the
  left and the right. That box is the nearest one around the element that
  clips it (a scroll container, or `overflow` `hidden` or `clip`), else
  the surface's window. Only it clips such an element: a box around it
  that clips too, or scrolls it out of view in turn, does not, as boxes
  beneath an `IntersectionObserver`'s root would clip the margin away. So
  a sentinel at the edge of what the program sent is in view a margin
  before the user sees past it. A value that is not such a list grows
  nothing.
- **The event.** `view`, with no `t`, carries `{"in": {str: area},
  "end": bool}`: each element in view, by its id, with its area as a
  click's (§9), the whole of it however little is shown; and `end`,
  `true` when the document's root is scrolled as far down as it goes, as
  a root that does not scroll down always is. It names every element in
  view, not what changed.
- **When.** A host sends `view` once the document is laid out in a
  placement, and then each time what it would carry changes: an element
  comes into view or leaves it, an area changes, or `end` does. It sends
  at most one per surface per frame it draws, with the layout drawn in
  it. A document with no element that asks sends none.
  - **While something moves:** a scroll, a gesture with its momentum or a
    smooth scroll, or what the host shows of a drag, a gesture, a coast or
    the wheel (§9.11). The areas change in every frame, so the host sends
    `view` only in a frame where an element comes into view or leaves it,
    with the areas as drawn in that frame, as `IntersectionObserver`
    reports in the middle of a scroll. Areas that only move, and `end`
    alone, send nothing until it rests, and then one `view`. A scroll
    rests as the platform says, a wheel 150 ms after its last event
    (§9.11), a drag when the hold of its release ends, at the answer, and
    a coast at its rest or when it is cut short.
  - On a paced surface with a round out, such a `view` is held and merged
    as any (§9.10), which is what a margin is for.
- **Lifetime.** It holds while an element asks, across placements and
  documents. Hidden, or scrolled out of view, a surface sends none, and
  reports how what it would carry differs from what the program last
  heard once it is drawn again (§9). A new document sends one once it is
  laid out, if an element in it asks. A detached surface sends none
  (§5.5).

### 9.6 Touch in the cells

A touch drag over the cells scrolls (§9), and on the alternate screen the
program hears it as its wheel. A program that draws a slider in its cells
and reads the mouse to move it can be dragged with the mouse but not with a
finger. It names the cells where a finger drags instead, as a document does
with `touch-action` (§9.1):

```
ESC ] 7279 ; a=touch ; <base64 msgpack {"areas": [area]}> ST
```

- **An area** is `{"c": int, "r": int, "w": int, "h": int, "drag": str}`:
  - `c` and `r`, the first column and row it covers, counted from 0 at the
    screen's top left cell (a mouse report counts from 1);
  - `w` and `h`, the columns and rows it spans, at least 1 each;
  - `drag`, which way a finger drags in it: `"x"` across, `"y"` up and
    down, `"xy"` either. A horizontal slider is `"x"`, as `touch-action:
    pan-y` makes one on a surface. A swipe the other way still scrolls.

  An area past the screen's edge covers what of it is on the screen. Where
  areas overlap, the last listed decides. A body with more than 256 areas,
  or one that is no such map, is `EINVAL`.
- **They last** until the program sends others, or `a=touch` with no body,
  which leaves none. The main screen and the alternate screen each keep
  their own, as edit commands are kept (§10.6): leaving the alternate
  screen drops its areas, and a full reset (RIS) drops both. They are cells
  of the screen, not of its text. When its lines scroll, the areas stay
  where they are, so a program that moves what it drew sends them again. A
  program that ends clears them, as it clears its menu (§10.7).
- **Only while the program reads the mouse.** An area does something only
  while the program has the terminal report the mouse's buttons, in any
  mode and encoding, and the terminal shows the screen rather than its
  scrollback. Otherwise a touch in it does what it does in any other cell.
- **A touch that drags.** A touch that begins in an area, without Alt held
  (§9.2), is decided as one on a surface is (§9.1). Once it goes past the
  host's tap slop, its way is the larger of the two deltas, and a tie
  counts as a pan.
  - If that way is one the area drags, the touch is the mouse's primary
    button. It is pressed on the cell where the touch began, moved with
    the finger, and released on the cell where the finger lifts. The
    terminal reports each of these as it reports the mouse's, in the
    program's mode and encoding, with the modifier keys held on a
    keyboard. A modifier with which the terminal keeps a mouse press for
    itself, such as Shift for selecting text, is left out. When the
    finger is by then on another cell, a move to it follows the press.
  - Otherwise the touch pans, as §9 says, and stays a pan to its end.
- **The finger is the program's until it lifts,** as the pointer is in a
  drag (§9.1). Every move goes to the program as the mouse moving with its
  button held: over a surface too, and past the screen's edge, where the
  terminal reports it as it reports a mouse dragged there. None of it
  reaches a surface, and nothing is selected.
- **A tap** in an area is a touch that lifts before going past the slop. It
  is the primary button pressed and released on its cell at the lift, so a
  slider jumps to where it was tapped. A long press is whatever the host
  makes of one anywhere, and never drags.
- **What ends a drag early.** A second finger, or the host losing the
  touch, releases the button on the cell the finger was last on. What the
  host does with the rest of the gesture is its own. A second finger
  before a touch drags makes it no drag. Nothing else ends a drag, new
  areas included.
- **Surfaces come first.** A touch that begins on a surface, where its
  window takes the pointer, is the surface's (§9.1): where it pans, it
  scrolls as §9 says, whatever areas lie beneath. A touch that passes
  through a window (§9.3) begins in the cells, and an area there applies.
  Where a touch lands is as the platform decides it, and a browser may
  give a touch just off a window's edge to the window.
- **Only a finger.** The mouse and a pen reach the program as they always
  have, and a touch outside every area is the terminal's, as it always
  was: its drag scrolls (§9).
- **A multiplexer that relays the mouse** to its panes sends the terminal
  the areas of the panes it shows whose programs read the mouse. It moves
  each to where its pane is, and cuts it to the part of the pane that
  shows: not past the pane's edges, nor under what the multiplexer draws
  over it, such as a menu or a dialog. It adds areas of its own where it
  drags in its cells, such as a border between panes. It sends them again
  whenever any of this changes. The drag then reaches the multiplexer as
  the mouse's does, and it passes the drag to the pane as it would the
  mouse's.

A host that takes no touch accepts `a=touch` as any host does, and nothing
comes of it.

### 9.7 What a cell holds: `a=hit`

```
ESC ] 7279 ; a=hit:s=<name>:c=<col>:r=<row>[:n=<n>] ST
```

A program asks which element of its surface is at a cell, as a page asks a
browser with `elementFromPoint`. It needs to while it carries something of
its own over the surface: a multiplexer that drags a pane in its cells
hears the pointer as mouse input, over a surface too, and the surface
hears nothing (§9.1), so nothing turns the cell into the row beneath it.

- **The cell.** `c` and `r` count from the surface's top left cell, as an
  event's do (§9.1), and may fall outside it. Each is a whole number in
  decimal, with a `-` before it where it is negative, above the surface or
  to its left. A missing or other `c` or `r` is `EINVAL`.
- **The answer** is `a=ok` with the body `{"t": str, "tx": int, "ty":
  int}`. `t` is what a `drag` would name with the pointer at the centre of
  that cell (§9.1): the nearest element with an `id` and `drag` or `drop`
  in its `data-on`, from the one there outward. Where `t` has `drop` and
  steps, `tx` and `ty` are its steps at that point, as a `drag`'s are. Each
  is absent where a `drag` would have none, outside the window (§5.2)
  included. A surface that is not placed, or is hidden, answers with none.
- **The surface's own document,** laid out and scrolled as the user sees
  it, whatever is drawn above that cell: another surface, or the cells. A
  backdrop (§5.2) answers as any surface, though it takes no pointer.
- **Always answered,** as a query is (§3.5): a program numbers its hits
  with `n` to match each answer to its cell.
- **It changes nothing:** no focus, no hover, no `:hover` style, no event.
  The program draws any mark of its own, with a delta.
- **Errors:** `ENOENT` for no such surface, `EDETACHED` for a detached one
  (§5.5), and `ENOTERM` from a multiplexer with no terminal attached, which
  never keeps one (§3.6).

### 9.8 Gestures

An element opts in to gestures with `gesture` in its `data-on`. Two or
more fingers on it are a **gesture**: one transform, from which the program
takes what it needs, a pinch's scale, a turn's rotation, or the moving
centre of a two-finger pan. A touchpad's pinch over it is one too (below).
The names and the values are those of Safari's `GestureEvent`.

- **Three events:**
  - `gesturestart`, once a second finger has touched the element, or an
    element inside it, while the first is still down, and one of the two
    has gone past the tap slop since. `t` is the element: the nearest one
    with `gesture` in its `data-on`, from the one the first finger touched
    outward. Where it has no `id`, there is no gesture, and each finger
    is as §9.1 has it.
  - `gesture`, each time the transform changes, at most one a frame.
  - `gestureend`, once, when fewer than two fingers are left, or when
    what ends a drag early (§9.1) ends the gesture too: its placement
    going away, a new document, or the host losing a finger.
- **The detail.**
  - `gesturestart`: `{"c": int, "r": int, "fingers": int, "mods": int,
    "pointer": str}`. `c` and `r` are the cell under the fingers' centre
    where they were when the second touched, counted from the surface's
    top left cell as a drag's are (§9.1), on past its edges; `fingers`, how
    many are down; `mods`, the modifier keys held (§9); `pointer`, the
    kind (§9): `"touch"`, or `"mouse"` for a touchpad. On an element with
    `data-steps`, `"x": int` and `"y": int` are the centre's step in it,
    measured against its box as a drag's steps are against the element
    dragged, and clamped.
  - `gesture`: `{"scale": float, "rotation": float, "c": int, "r": int,
    "fingers": int}`, with `x` and `y` as for `gesturestart`. `scale` is
    the fingers' spread over their spread at the start, 2 for fingers twice
    as far apart. `rotation` is how far they have turned since the start,
    in degrees, clockwise as the user sees it, and counted on past a whole
    turn: a turn and a half is 540. `c`, `r`, `x` and `y` are where their
    centre is now. The centre is the mean of the fingers down, and the
    spread and the turn are between the first two of them.
  - `gestureend`: as `gesture`, with the transform when it ended, whether
    or not a `gesture` reported it, and the fingers that made it: `fingers`
    counts the one that lifted. It also carries `"translation": [float,
    float]`, how far the centre moved from `gesturestart` to the end,
    across and down, in the surface's CSS pixels, as a `dragend`'s
    translation (§9.1), and `"origin": [float, float]`, where the centre
    was at `gesturestart`, in CSS pixels from the top left of the
    element's border box as the document lays it out, before any
    transform, the root's scale included (§9.11): the frame CSS's
    `transform-origin` uses. A drag the gesture
    grew from reports its own (It takes over, below). So a program commits
    a gesture, a pan and a zoom about where the fingers were, with no
    steps. The centre at `gesturestart` is where the fingers were when
    the second touched, as its `c` and `r` say, before either went past
    the slop; `scale` and `rotation` count from there too.
  - **`rotation` and `angle`.** A host sends `rotation` in a session of
    0.12 or later, and `angle`, the same value, in a session of 0.11 or
    earlier, which has none of `gestureend`'s `translation` and `origin`
    either (§15). An SDK reads whichever its session's version has.
- **It takes over.** A first finger that drags or pans when the gesture
  starts ends that first: its drag ends early, with a `dragend` with `cut`
  (§9.1), or its scroll stops where it is, with no momentum. Then
  `gesturestart`. So a map pans with one finger and pinches with two, and
  a whiteboard's one finger draws until a second lands. What the host
  shows of the drag on a paced surface stays, and the gesture adds to it
  (§9.11).
- **A quick second finger is a tap.** One that lifts before either finger
  has gone past the slop since it touched is a tap (§9.1), and makes no
  gesture. The first finger goes on as it was.
- **More fingers.** A third finger that touches the element joins the
  gesture, and a finger that lifts leaves it while two are left;
  `fingers` follows. `scale` and `rotation` go on from where they were, the
  spread and the turn measured from then on between the first two fingers
  down, so neither jumps. A finger that touches outside the element does
  nothing until it lifts.
- **After it.** With one finger left, the surface hears nothing more of
  the touch until every finger lifts: the finger left neither drags nor
  pans.
- **The host gives it up.** Over an element with `gesture`, two fingers
  are never the host's: a pinch does not zoom and a two-finger pan does not
  scroll (§5.3), as `touch-action: none` keeps a pinch from a browser.
  Elsewhere they are the host's, as §9.1 says.
- **One finger is unchanged.** `touch-action` still decides what a single
  finger does on the element (§9.1): `pan-y` on a chart with `gesture`
  scrolls the page up and down with one finger, and pinches the chart with
  two.
- **A touchpad.** A touchpad's pinch or rotation over the element, where
  the platform reports one (a trackpad's magnify and rotate on macOS, a
  touchpad's pinch on Linux), is the same gesture, with `fingers` 2 and
  `"pointer": "mouse"`. `t` is found from the element under the pointer.
  It starts when the platform's pinch begins, with no slop, and ends when
  it ends. Its centre starts at the pointer, and moves as the fingers move
  where the platform says how they move; where it does not, the centre
  stays. Until it ends, the pointer is the gesture's, as in a drag (§9.1).
  Over any other element, the pinch is the host's.
- **Across surfaces,** there is no gesture: fingers on two surfaces are
  each as §9.1 has them.

### 9.9 The wheel

An element opts in to the wheel with `wheel` in its `data-on`, as a canvas
does that pans and zooms what it draws: the wheel over it is the
program's, in pixels, where elsewhere a program that does not scroll hears
only the terminal's wheel, a cell at a time (§5.3).

- **What it takes.** A wheel or a touchpad's scroll over the element, or
  an element inside it, is the element's: `t` is the nearest element with
  `wheel` in its `data-on`, from the one under the pointer outward.
  Nothing scrolls, the document around it included (§5.3), and nothing
  reaches the terminal. Where the element has no `id`, nothing is
  reported. The wheel with Ctrl held is the element's too, whatever the
  host does with it elsewhere, such as a zoom: a browser reports a
  touchpad's pinch to a page as Ctrl with the wheel. A touch is no wheel:
  a finger's pan over the element is as §9.1 and §9.8 say.
- **The event.** `wheel`, with `t`, carries `{"dx": float, "dy": float,
  "c": int, "r": int, "mods": int, "pointer": str, "precise": bool}`:
  - `dx` and `dy`: the CSS pixels the wheel would have scrolled, positive
    to the right and down. A wheel that the platform gives in lines counts
    a line as a cell's height down and a cell's width across (§4,
    `cellcss`), and one in pages counts a page as the element's height or
    width.
  - `c` and `r`: the pointer's cell, counted as a drag's are (§9.1); on an
    element with `data-steps`, `"x": int` and `"y": int`, its step there,
    measured against the element's box as a drag's are.
  - `mods`: the modifier keys held (§9).
  - `pointer`: the kind (§9), always `"mouse"`, for a wheel and a
    touchpad alike.
  - `precise`, always sent: `true` where the device scrolls by pixels, a touchpad or a
    mouse whose wheel turns freely, and `false` for a wheel's notches. A
    host that is not told guesses, as pages in a browser do, and keeps a
    gesture's first guess to its end, so that a canvas that zooms on
    notches and pans on pixels does not switch in the middle of a swipe.
- **Summed, at most one a frame.** The host adds up the wheel's moves and
  sends them at most once a frame. One event never sums two elements, two
  values of `mods` or of `precise`: a change sends what was summed first.
- **A gesture's route** (§5.3) holds: a wheel gesture that began over the
  element stays the element's until it ends, and one that began elsewhere
  does not become its.
- **Moved by the host.** On a paced surface, the wheel moves an element
  with `data-wheel="move"` on the host, and Ctrl with the wheel scales it,
  until the program answers; its `wheel` then carries `offset`, and its
  rest sends `wheelend` (§9.11).
- **No momentum of the host's.** What the platform sends after a fling, a
  touchpad's momentum, is reported as it comes, and the host adds none: a
  program that wants its canvas to coast after a flick of the touchpad
  hears that from the platform's moves.

### 9.10 Pacing

A pointer can move a thousand times a second, and a pen or a touchpad
often does. A program that renders slower than that, or runs far away
over SSH, can't read its events as fast as they come: the rest queue in
the pty and on the link, and the screen trails the hand by what is
queued. A surface placed with `pace=1` (§5.2) has its frequent events
paced by the program's answers instead. The host holds what the program
hasn't asked for yet, and merges it without losing a point, much as a
browser aligns `pointermove` to its frames and keeps every point in
`getCoalescedEvents()`.

- **Rounds.** The host sends a paced surface's events in rounds. A round
  is one or more events it sends the surface at once, and it is **out**
  from when the host sends it until the program answers it (below).
- **What is held.** While a paced surface has as many rounds out as its
  window allows (below), at least one, or has rounds out and sent one
  less than a frame ago, the host holds the surface's next `drag`, `move`, `wheel`, `gesture`, `aim`, `hover`,
  `caret`, `view`, `fit` and `input`: the **held kinds**. A `hover` or a
  `move` with `out` is never held, so a window's out still comes before
  the next one's `hover` (§9.4). When the program answers, the host sends
  everything held as one round. An event of any other kind, such as a
  `dragstart`, `click` or `focus`, is never held (Order, below), and the
  round it goes in is out like any other. So the program answers every
  round, a round of discrete events included: an unanswered `dragstart`
  holds the whole stroke after it.
- **How each kind merges.** A new event merges only into the newest event
  held for its surface and finger, when that one is of the same kind and
  element (for `hover`, any element), with the same `mods`, and for a wheel the same `precise`.
  Otherwise it is held after it. A `caret` merges into a held `input` of
  its field, as its `sel`. Nothing is lost:

  | kind | merged as |
  | --- | --- |
  | `drag` | the last: its `c`, `r`, `x`, `y`, `tx` and `ty`. A precise one (§9.1) also has every point since the last one sent, in `pts`, with their `pressure` |
  | `move` | the last |
  | `wheel` | summed, as within a frame (§9.9) |
  | `gesture` | the last: its scale, rotation and centre count from its start (§9.8) |
  | `aim` | the last: it says a state (§9.11) |
  | `hover`, `caret`, `view`, `fit` | the last: each says a state. A merged `hover` whose `t` is the one the program last heard is not sent (§9.4) |
  | `input` | the last: its `value`, `rev` and `sel` |

- **Answers: `ack`.** The host counts the events it sends each surface:
  every `a=ev` with the surface's `s`, of a held kind or not, paced or
  not, from the `a=doc` that creates the surface (§5.1), a merged event
  as one whatever it merged. Replies are not counted. A command that names
  a surface carries `ack`: how many of those events the program is done
  with. On a paced surface, it answers every round whose events are all
  within its `ack`, and one command can answer several rounds.

  ```
  ESC ] 7279 ; a=ready:s=<name>:ack=<n> ST
  ```

  - **`a=ready`** answers and changes nothing. The program sends it when
    it has read events and has nothing else to send the surface. It is
    replied to as §3.6 says: only errors, unless asked.
  - **Any other command** to the surface answers too, by its `ack`: a
    delta, a placement, an `a=field`, an `a=focus`, whether it succeeds
    or fails. A delta that a timer, a peer or a caret's blink sends
    carries the count as it stands, and answers what that count covers.
    An `ack` no greater than the last one the host heard for that count
    answers nothing, and is no error. A command without `ack` answers
    nothing. A count starts again at 0, with its last `ack` at 0 and no
    round out, when its surface is created, and for the terminal's stream
    at each reply to a query.
  - **Done, not handled.** An event counts once the program has read it,
    or dropped it unread, or merged it with another. A program that
    counts as it decodes, before its handlers run, answers early, which
    only lets the next round go sooner.
  - **Every round.** A program **MUST** answer each round of a paced
    surface once it is done with its events: unanswered, a round holds
    the surface's held kinds indefinitely. One answer after several
    rounds read together answers them all. An SDK keeps the count and
    puts it on every command (SDK.md), so a program never counts.
  - **An `ack` past the events sent** is taken as all of them, and the
    host keeps as heard the count it sent, not the value. It is no error:
    a relay that miscounts must not stall a surface. An `ack` to a
    surface that is not paced, or an `a=ready` to one, does nothing and is
    no error.
  - `ack` is a whole number from 0 to 2^53 − 1 (§3.3), in decimal without
    leading zeros, in the control, which a chunked command carries in its first chunk (§3.4);
    the command answers at its last chunk. Any other value is `EINVAL`,
    and the command is not applied. A malformed or aborted message (§3.7)
    answers nothing.
- **Turning it on and off.** `pace=1` turns pacing on and `pace=0` off,
  and the surface keeps it until the program sends it again, as `p`, `f`
  and `v` (§5.2). Off, the host sends what it holds at once, as one round
  that needs no answer, and holds nothing after. The count goes on either
  way.
- **The window.** A host **MAY** keep more than one round out: one round
  out at a time bounds a far program's events to one a round trip, where
  the link would carry more. How many it keeps out is its own estimate,
  from how long answers take and how often they come, and changes as the
  link and the program do (HOST.md §6). With more than one round out, it
  sends at most one new round a frame. A program sees no difference,
  except that it may read several rounds together. Locally, or for a
  program slower than its link, one round out is the most that helps.
- **Order.** Everything else the host sends the program sends, before
  itself, what is held, for every paced surface and the terminal's stream
  (below), in the order held: an event not of a held kind, and anything
  the host writes to the program's input, a key's bytes, a paste or a
  mouse report. It does so whatever the window allows, so a merged event
  never jumps one, and an Escape typed to cancel a move never arrives
  before the move. A `dragend` sends its finger's held `drag` first, and a
  precise `dragend` carries in its own `pts` the points since then.
- **The terminal's stream.** An `a=edit` with `pace=1` (§10.6) paces a
  held key's repeats the same way. The terminal's events, those with no
  `s` (`command`, `caps`, `pointer` and zone events), are one stream, counted from each
  reply to a query (§4), paced or not, and from nothing else. Its held kind is a repeated `command`, merged into one with
  `times`, how many key presses it stands for; repeats of two names or two
  keys never merge. It holds only while the screen in use has `pace=1`. A
  command that is no repeat sends the held one first, and so does a switch
  of screen or an `a=edit` that changes `take` or turns `pace` off. A
  command with `ack` and no `s`, such as `a=ready:ack=<n>`, answers the
  stream.
- **Through a multiplexer** (§15), the terminal holds and merges, the
  multiplexer relays and translates, and each count is its own hop's.
- **Since 0.11.** A program sends `a=ready`, `ack` and
  `pace` only in a session of 0.11 or later. A 0.10 session paces nothing:
  `pace` and `ack` are keys it does not know, and ignores, and `a=ready`
  is `EINVAL` (§15).

### 9.11 Local feedback

A program answers a drag a round trip after the hand moved: a frame or
two locally, and later over SSH or through a relay. So on a paced surface
the host shows the drag itself, in the ways below, and keeps showing it
until the program's answer replaces it. The program's document stays the
truth, as a browser's page is, and what the host shows is never part of
it: no `inspect`, no morph (§6.2) and no delta sees or changes it. A host
that does this has the feature `feedback` (§4).

- **Only on a paced surface.** What the host shows lasts until an answer,
  and only a paced surface's program answers (§9.10). So this section is
  for a surface placed with `pace=1`, in a session of 0.12 or later
  (§15). On any other, the host shows none of it, sets none of the
  properties and attributes below, sends no `aim`, `coastcancel` or
  `wheelend`, and ignores `data-ink`, `data-release`, `data-zoom` and
  `data-wheel`: an element moves only by the program's deltas, a round
  trip after the hand.

#### The hold

- **What the host shows lasts until the answer.** What it shows for a
  drag lasts from its `dragstart` until the program answers the round
  that carried its `dragend` (§9.10), and the host drops it in the frame
  that applies that answer. So the answer's delta and the end of the
  host's feedback show together, and nothing flashes back to where the
  drag began.
  - The answer is any command that answers that round by its `ack`: a
    delta that moves the element to where it was let go, which then stays
    put, or `a=ready`, which refuses the move, so the element goes back.
  - `pace=0` sends what is held as a round that needs no answer (§9.10),
    and ends every hold of the surface at once.
- **A gesture holds** as a drag does, from `gesturestart` until the
  answer to the round that carried its `gestureend`. A coast holds as
  The coast (below) says, and the wheel's moves until the answer to
  `wheelend`'s round (Wheel moves, below).
- **A `dragend` with `cut` holds nothing:** what the host showed ends at
  once, unless a gesture takes the drag over (Gestures, below).
- **Holds add up.** A new drag of an element that still holds adds to
  what it holds, and the answer to each drag's round drops that drag's
  part.
- **`aria-busy` while it waits.** From a release until its answer, the
  host sets `aria-busy="true"` on the element, unless the program set
  `aria-busy` on it itself. A release is a `dragend` without `cut`, a
  `gestureend`, or the wheel's rest (`wheelend`). It stays while any hold
  of the element is unanswered, a coast's and its `coastcancel`'s round
  included, and goes when the last is answered. The document styles the
  element as waiting, and assistive technology reads it.

#### What the host writes

- **Its properties.** While an element is dragged, has a gesture, coasts
  or is moved by the wheel, and while it holds, the host sets these custom
  properties on it, as if in its inline style, each a unitless number:

  | property | value |
  | --- | --- |
  | `--hotty-translate-x`, `--hotty-translate-y` | the translation, across and down, in the surface's CSS pixels over the root element's scale (The root's scale, below). A drag's is the pointer's travel from where the drag began, as `dragend`'s `translation` counts it (§9.1) |
  | `--hotty-scale` | the scale: a gesture's `scale` (§9.8), or the wheel's (Wheel moves, below). An element's zoom, not the capability `scale` (§4), which is the display's device pixels per CSS pixel |
  | `--hotty-rotate` | the turn in degrees, clockwise: a gesture's `rotation` (§9.8) |
  | `--hotty-origin-x`, `--hotty-origin-y` | the point the scale and the turn are about, in CSS pixels from the top left of the element's border box as the document lays it out, before any transform, the root's scale included: the frame CSS's `transform-origin` uses |

  - **Names.** The events' fields are nouns, as Safari's and UIKit's are
    (`translation`, `rotation`, `scale`, `origin`); the properties are
    verbs, as CSS's are (`translate`, `rotate`, `scale`).
  - Unitless works in any `calc()`, as `--hotty-px` (§8) does, and
    becomes a length with `* 1px` and an angle with `* 1deg`.
  - The host writes them in every frame where what it shows changed,
    whether or not an event goes (§9.10). It sets them on the element
    `dragstart` or `gesturestart` names, or the wheel moves, and on no
    other.
  - Outside a hold they are not set, so a document writes
    `var(--hotty-translate-x, 0)` and `var(--hotty-scale, 1)`.
  - A program's own value for one of them, in a `style` attribute or a
    rule, loses to the host's while the host's is set.
  - So any property can follow a drag, by the document's CSS: `translate:
    calc(var(--hotty-translate-x, 0) * 1px) 0`, an opacity that fades with
    the distance, or `round()` that puts a shape on a grid.
- **One transform.** What a drag, a gesture, a coast and the wheel show of
  an element at once is one transform, M, and the host writes the
  properties so that they reproduce it. `--hotty-origin-x/-y` is the
  latest pivot: a gesture's centre at `gesturestart`, or the pointer of a
  Ctrl wheel. `--hotty-scale` and `--hotty-rotate` are M's scale and turn,
  and `--hotty-translate-x/-y` is M(origin) − origin. So a pan of
  (0, −30), then ×2 about (100, 40), writes origin (100, 40), scale 2 and
  translate (0, −60). A document shows M with:

  ```css
  #map {
    transform-origin: calc(var(--hotty-origin-x, 0) * 1px)
                      calc(var(--hotty-origin-y, 0) * 1px);
    translate: calc(var(--hotty-translate-x, 0) * 1px)
               calc(var(--hotty-translate-y, 0) * 1px);
    rotate: calc(var(--hotty-rotate, 0) * 1deg);
    scale: var(--hotty-scale, 1);
  }
  ```

  CSS applies `translate`, `rotate` and `scale` in that order, about
  `transform-origin`, so what is under the fingers stays under them.
- **The root's scale is left out.** Where the document's root element is
  scaled, by its `transform` or its `scale`, the host divides
  `--hotty-translate-x` and `--hotty-origin-x` by its scale across and
  `--hotty-translate-y` and `--hotty-origin-y` by its scale down, so an
  element inside it stays under the pointer and zooms about it.
  `gestureend`'s `origin` (§9.8) and a `wheel`'s `offset` (Wheel moves,
  below) are divided as `--hotty-origin-x/-y` is, in the same frame. A
  multiplexer that shows a surface at another size than its program laid
  it out for scales the root so, and the program's CSS does not know.
  - Only the root's: where another element around it is scaled, as a
    canvas the program zooms is, the document divides by that itself.
  - Not for the root itself, which its own `translate` moves unscaled.
  - An event's `translation`, `velocity`, `dx` and `dy` stay in the
    surface's CSS pixels. A program that scales its own root divides
    them, and then adds `translation` to `origin` for the fingers' final
    centre.
- **`data-hotty-moving` while it moves.** From the press that starts a
  drag until its release, through a gesture and a coast, and from the
  wheel's first move until it rests (`wheelend`), the host sets
  `data-hotty-moving`, with an empty value, on the element, for every
  kind of pointer. As with the properties, the program never sees it. A
  document turns its transitions off on it, so the element follows the
  hand exactly, and its transitions animate the release and the program's
  answer. A document does not rely on `:active` for this: a browser drops
  it on a touch that moves.
- **The document registers them, if at all.** The host registers none of
  these properties, so they inherit and take any value, as custom
  properties do. Every element inside the one the host writes then
  restyles in each frame they change, which in a canvas of many tiles is
  most of the frame. Such a document registers them with `@property`,
  not inherited and with no initial value, so that `var()` fallbacks
  still apply. The element that shows the move, inside the one the host
  writes, takes them with `inherit`, and one static wrapper between it
  and the many elements keeps the restyle from them:

  ```html
  <style>
    @property --hotty-translate-x { syntax: "*"; inherits: false; }
    @property --hotty-translate-y { syntax: "*"; inherits: false; }
    @property --hotty-scale { syntax: "*"; inherits: false; }
    .world {
      --hotty-translate-x: inherit;
      --hotty-translate-y: inherit;
      --hotty-scale: inherit;
      translate: calc(var(--hotty-translate-x, 0) * 1px)
                 calc(var(--hotty-translate-y, 0) * 1px);
      scale: var(--hotty-scale, 1);
    }
  </style>
  <div id=view data-on="drag gesture wheel" data-wheel=move>
    <div class=world><div class=tiles>…</div></div>
  </div>
  ```

  A host that registered them would break every document that moves a
  child of the element without the `inherit`, so the choice is the
  document's.

#### Ink

- **A stroke under the pointer.** An element with `data-ink` and `drag`
  in its `data-on` gets a provisional stroke while it is dragged: the line
  through every position the platform reported since `dragstart`, as the
  Ink API's delegated ink trail draws under a pen.
  - `--hotty-ink: <length> <color>`, in the element's style, gives its
    width and colour; without it, `2px` and the element's `color`.
  - It is drawn over the element's content, clipped to its border box,
    with round caps and joins, at the positions the user sees, scrolling
    included.
  - Each finger's drag has its own stroke.
  - **Variable width (0.13).** With `data-ink="variable"`, multiply the
    base width at each sample by `0.25 + 0.75 * p`. Use reported pen
    pressure, including zero, clamped to [0, 1]. Without pressure use
    `p = 1 / (1 + speed)`, where speed is the Euclidean distance from the
    previous sample in CSS pixels divided by elapsed milliseconds. Take
    speed as zero at the first sample or for nonpositive elapsed time.
    Keep the computed widths through a chunk trim. Other values and
    earlier sessions use constant width. Drag events are unchanged.
- **It commits in chunks.** When the program answers a round of the drag,
  the host trims the stroke to the points that round did not carry,
  keeping the last one it did, so the line has no gap. The program draws
  what it heard in its answer, so its stroke grows a round behind the
  pointer, and only the last round's points are provisional. `path`
  (§9.1) gives the program every one of them. The answer to `dragend`'s
  round ends the stroke.

#### Where a release settles

- **`data-release`.** An element with `drag` in its `data-on` may say
  where a release settles, so the host settles it at once and the program
  confirms or corrects:

  | `data-release` | on release |
  | --- | --- |
  | `stay` | it stays where it was let go, and does not coast. The default |
  | `coast`, `coast(fast)` | it stays where it was let go, carried on as it moves (The coast, below) |
  | `return` | it goes back to where it began |
  | `grid(<n>)` | on n-pixel steps: the host rounds `--hotty-translate-x/-y` to multiples of n, while dragged too |
  | `dismiss(<axis> <d>)` | off the side it was thrown towards along `x` or `y`, when its projected travel there is past `d`; otherwise back |
  | `snap(<axis> <--p>: <v>, …)` | onto the value of the program's property `--p` nearest its value plus the projected travel along `x` or `y` |

  - **One policy.** `data-release` holds exactly one of these policies.
    Anything else in it is ignored, and of two policies the first wins:
    `coast(normal) return` is `return`. A gesture's end settles by
    `data-zoom` (Zoom, below).
  - **Projected** travel is `translation` plus `velocity` times 150 ms
    (§9.1).
  - **Values.** `n`, each snap `v`, and `d` where it is not a
    percentage, are unitless numbers of CSS pixels. A percentage `d` is
    of the element's border box along the axis. `--p` is read as a
    number, 0 when unset.
  - **`dismiss`** measures the border box where it was at `dragstart`. A
    dismissal sets the other axis's translation to 0, and the translation
    that puts the element's border box just past the surface's edge on
    that side: for `right`, its left edge on the surface's right edge, and
    likewise for the others. Going back sets both to 0.
  - **`snap`** writes `--p` on the element, as the host writes the
    properties, and sets the axis's translation to 0.
  - **The host settles** in the frame of the release: it writes the
    result into the properties. The document's transitions animate it,
    since `data-hotty-moving` has gone.
  - **The hold** keeps what it wrote, and `aria-busy`, until the answer,
    as for any drag. A program confirms by sending the same result (a
    `remove` for a dismissal, or a `var` with the snap), so nothing moves
    when the hold ends, or corrects by sending something else, which the
    transitions animate.
  - **`to`.** A `dragend` of an element with `dismiss` or `snap`
    carries `"to": str`: `"left"`, `"right"`, `"up"`, `"down"`, or
    `"back"` for going back, for `dismiss`; the snap value as written,
    trimmed, for `snap`.
- **Where it is aimed: `aim`.** An element with `dismiss` or `snap` and
  `aim` in its `data-on` hears `aim` while it is dragged, and only then,
  each time the `to` a release would give changes, with `{"to": str}`.
  The host works that `to` out again in every frame of the drag, from the
  translation and the velocity then, so a pointer held still, whose
  velocity falls to 0, can change it without a move.
  It goes after the `drag` of the same move, if there is one, in the same
  round, and none is sent for the `to` the drag began with. So a sheet
  pulled up loads its list while the finger is still down.

#### Gestures

- **A gesture moves too.** While an element has a gesture (§9.8), and
  while it holds, the host sets `--hotty-scale` and `--hotty-rotate` from
  the gesture's `scale` and `rotation`, `--hotty-translate-x/-y` from the
  travel of the fingers' centre since `gesturestart`, and
  `--hotty-origin-x/-y` to where that centre was at `gesturestart`, as
  `gestureend`'s `origin` (One transform, above).
- **A drag a gesture takes over** (§9.8) ends with a `dragend` with `cut`
  that carries its `translation`, but what it showed is not dropped: the
  gesture composes with it, and holds it until the answer to
  `gestureend`'s round. The program composes the two.

#### The coast

- **`coast`**, a release policy (`data-release="coast"`), on an element
  with `drag` in its `data-on`: after a release that is moving, the host
  carries the element on along `velocity` and slows it at a fixed rate,
  writing `--hotty-translate-x/-y` each frame until it rests. The rate is
  a value, as iOS's `decelerationRate` is: `coast` keeps 0.998 of the
  speed each millisecond, `coast(fast)` 0.99. A drag under any other
  policy (`stay`, `return`, `grid`, `dismiss`, `snap`) does not coast, and
  neither does a gesture's end, a zoom snap's included.
- **Its rest is known at the release.** A coast of rate r has travelled
  `velocity × (1 − rᵗ) / −ln r` along each axis after `t` ms, so it rests
  at `translation + velocity / −ln r`. It ends in the first frame where
  what is left, `|velocity × rᵗ / ln r|`, is under half a CSS pixel on
  both axes, and that frame writes the rest exactly. Time, not frames,
  sets it, so every host rests on the same point, and a program answers
  `dragend` with that point at once.
- **The hold.** An answer that comes during the coast moves the element
  to the rest; from that frame the host shows the coast less the rest,
  which comes to 0 at the rest, where that part drops. An answer that
  comes after the rest drops it then, as for any drag.
- **Cut short.** A press anywhere on the surface, the wheel, a key, or a
  new document stops a coast where it is, as a touch stops a fling. The
  press is taken by it: no click, though a drag from it goes on. The host
  then sends `coastcancel`, with `t` the element and `{"translation":
  [float, float]}`, where it stopped, counted as `dragend`'s was, and
  holds what it shows until `coastcancel`'s round is answered: the program
  moves the element to where it stopped. A coast that rests sends
  nothing.

#### Wheel moves

- **`data-wheel="move"`**, on an element with `wheel` in its `data-on`
  (and `"move hold"`, below):
  the wheel and a touchpad's scroll over it (§9.9) move it on the host, as
  a drag does, and Ctrl with the wheel scales it about the pointer.
  - **Pan sensitivity (0.13).** On a paced surface where the host moves
    this element, `data-pan-gain` is a finite decimal from 0.1 to 10
    inclusive, default 1 when absent or invalid. Multiply both axes of a
    precise scroll without Ctrl by this gain once, before integration
    and merging. Report those same scaled deltas and resulting translation
    through `wheelend`. Leave notches, pinch, Ctrl zoom, ordinary scrolling,
    unpaced surfaces and earlier sessions unchanged.
  - A scroll of `dx, dy` adds `−dx, −dy` to its translation, as a scroll
    moves content the other way.
  - Ctrl with the wheel multiplies its scale by `exp(−dy / 100)` where
    `precise`, and by `exp(−dy / 500)` for a wheel's notches, about the
    pointer, which becomes the pivot (One transform, above). It adds no
    translation of its own: the translate properties carry only what the
    pivot makes of it, M(origin) − origin. A touchpad's
    pinch is a gesture (§9.8) where the host gets it as one; a browser
    host gets it as Ctrl with the wheel, `precise`, and moves the element
    so.
  - The program hears each `wheel` as before, merged by round and summed
    (§9.10). Its detail also carries `"offset": [float, float]`: the
    pointer less the top left of the element's border box as the document
    lays it out, in CSS pixels, before any transform, the root's scale
    included, so the program zooms about the same point. It is in the frame
    of `gestureend`'s `origin`, and on a Ctrl wheel it is what
    `--hotty-origin-x/-y` becomes. (`x` and `y` are its steps, §9.9.)
  - Until the wheel rests, the element has `data-hotty-moving`, so a
    document's transitions do not animate each step. It goes at
    `wheelend`, so the transitions animate what the rest settles under a
    policy or a snap.
- **Round by round.** The host shows what the program has not answered:
  when a round is answered, it takes that round's wheels out of what it
  shows, as ink commits in chunks, and the program moves the element by
  the sums it heard.
- **The rest: `wheelend`.** The wheel rests 150 ms after its last event
  over the element, for `view` (§9.5) as here. On an element with
  `data-wheel="move"` or `"move hold"`, and on no other, the host then sends
  `wheelend`, with `t` the element and `{"translation": [float, float]}`:
  the sum of the `−dx, −dy` it showed since the wheel began to move the
  element after its last rest, in CSS pixels, as `dragend`'s, the plain
  wheel's alone: a Ctrl wheel adds nothing to it. The answer
  to its round ends the hold, as for a drag.
- **`data-wheel="move hold"`** holds the plain wheel's moves as a drag's
  are, not taken out round by round: the element shows the whole scroll
  since its last rest until the program answers `wheelend`'s round, and
  the program moves it then, by `wheelend`'s `translation`. A touchpad's
  scroll then pans as a finger's drag does, with a delta at the rest
  rather than one each round. The program still hears each `wheel`, and
  answers it without moving the element; Ctrl with the wheel scales it
  round by round as above, and adds nothing to the translation held.
  The program has not yet moved the element by what is held, so the host
  shows such scaling beneath the held translation, and such a `wheel`'s
  `offset`, and the `--hotty-origin` it scales about, are the pointer
  less the translation held: the program zooms about the point under the
  pointer. A plain `wheel`'s `offset` stays the pointer. At the rest it scales to
  `wheelend`'s `to`, if any, first, and then moves by its `translation`.
- **A release policy settles the rest.** On an element whose
  `data-release` settles a drag where it goes (`return`, `grid`,
  `dismiss` or `snap`), the wheel's moves are held as a
  drag's are, not taken out round by round, and its rest settles like a
  release with that policy, the projected travel being the translation
  alone. `wheelend` then carries `to` as `dragend` would. So a touchpad's
  swipe dismisses a toast with `data-release="dismiss(x 40%)"`, as a
  finger's throw does. A precise Ctrl wheel's rest settles as a pinch's
  `gestureend` does, on zoom snaps and at a zoom bound (Zoom, below).

#### Zoom

- **`data-zoom="<--p> minimum-scale=<min> maximum-scale=<max> [bounce]
  [snap(<v>, …)]"`**, in the viewport meta's words, on an element with
  `gesture` in its `data-on` or `data-wheel` (`"move"` or `"move hold"`), says how far a pinch
  and a Ctrl wheel scale it and where they settle. `--p` is the program's
  property that holds the scale it shows the content at, read as a
  number, 1 when unset. Its parts go separated by spaces or by commas, as
  the viewport meta's are.
- **Zoom bounds: `minimum-scale` and `maximum-scale`.** The host keeps
  `--p` × `--hotty-scale` within [min, max] in every frame it shows,
  through a pinch, a Ctrl wheel and a snap, and composes the translation
  with the scale it kept. The scale stops at the bound, but the gesture
  goes on moving: the point of the content under the fingers' centre
  stays under it as the centre moves, as without a bound, with the scale
  held there; under a Ctrl wheel, the point under the pointer stays
  put.
  - A document's CSS that clamped the scale itself would leave the host's
    translation composed for a scale it did not show, so the bound is the
    host's.
- **Zoom snaps: `snap(<v>, …)`.** At a pinch's `gestureend`, and at the
  rest of a precise Ctrl wheel (a touchpad's pinch in a browser, Wheel
  moves, above), the host picks the snap nearest `--p` times the whole
  `--hotty-scale` it shows then, held parts of earlier gestures and
  wheels included, nearest by ratio (on a log scale).
  - It scales what it shows by snap ÷ (`--p` × that) about the fingers'
    final centre, `origin` plus `translation`, or for a Ctrl wheel about
    the pointer, so what is under them stays, and writes the result as
    always (One transform, above): `--hotty-scale` is snap ÷ `--p`, the
    origin the gesture's or the pointer's, and the translation M(origin)
    − origin.
  - A snap settles about the latest gesture's final centre (its origin
    plus its own translation), or a precise Ctrl wheel's pointer, not the
    pivot carried through earlier held parts.
  - `gestureend` carries the fingers' own `scale`, `translation` and
    `origin`, not the snapped ones, and `"to": str`, the snap as
    written: the program takes the zoom from `to` about the final centre.
    A Ctrl wheel's `wheelend` carries `to` the same way, and the program
    zooms about the pointer, the `offset` of its last `wheel`.
  - A wheel's notches (not `precise`) never settle on a snap: each notch
    is already a step, and they stop at a bound.
  - The hold is as for any release.
  - With `data-release="coast"` beside it, a drag coasts (The coast,
    above) and a pinch snaps: so a canvas is
    `data-release="coast" data-zoom="--zoom minimum-scale=0.25
    maximum-scale=4 snap(0.25, 0.5, 1, 2, 4)"`.
- **Bounce: `bounce`**, in `data-zoom`
  (`data-zoom="--zoom minimum-scale=0.25 maximum-scale=4 bounce"`), as
  iOS's `bouncesZoom`. While a pinch, or a touchpad's Ctrl wheel
  (`precise`), holds the scale past a bound, the host shows it there with
  resistance rather than stopping it. For S, `--p` times the fingers' own
  scale, it shows min × (S / min)^0.3 below min, max × (S / max)^0.3
  above max, and S between them. It writes that, over `--p`, as
  `--hotty-scale`, and composes the translation with the scale it shows,
  so the point under the fingers or the pointer stays put.
  - At the release, a pinch's `gestureend` or a precise Ctrl wheel's
    rest, the host eases `--hotty-scale` back to the bound over 250 ms,
    ease-out, about the gesture's final centre or the pointer. The point
    there stays put, and the hold goes on as any release's until the
    answer.
  - With zoom snaps, the ease ends on the snap nearest the bounded
    scale, at a pinch's `gestureend` and a precise Ctrl wheel's rest
    alike, and `to` names that snap.
  - A wheel's notches (not `precise`) stop at the bound, as without
    `bounce`.
  - `gestureend`'s `scale`, `translation` and `origin` stay the fingers'
    own. The program commits the bound, as without `bounce`: it knows the
    bounds, since it wrote them.
  - Without `bounce`, the bound holds in every frame.

### 9.12 Moving a stage

A stage (§5.6) maps input to actions locally. At rest pick the last view
with a `hit` map and positive opacity containing the point after projection,
scroll and clipping. Use the same geometry for input and paint. A view
without a map takes no input. Over exposed live cells the terminal keeps
ordinary input, including selection and scrolling, unless an overlying
region claims it. A stage may take a pinch to reveal or zoom. An input
sequence has one owner through release or cancellation, even when the
pointer leaves its starting region. Preserve terminal keyboard input.
Never pass a captured sequence on to a preview or replay it to the grid.

| key in `hit` | action |
| --- | --- |
| `tap` | activate on a click or tap without a drag. A route is optional |
| `left`, `right`, `up`, `down` | scrub the named route along the dominant direction of the drag or content movement in a scroll |
| `tip` | show the route's views over the pose on hover, including a hovering pen. Remove them on exit. They are inert and send no action |
| `reorder` | drag with a mouse, or hold then drag with touch or pen. Release over a different reorder region to report its action as `drop` |
| `resize` | drag a divider. Append `L` or `R` to the action for its negative or positive preview route. Report the unsuffixed action and the displacement |

- A camera lets the user pan the world by dragging or precise scrolling
  and zoom about the pointer or pinch centre by wheel notches, Ctrl with
  the wheel or pinch. Clamp the scale to §5.6. When a wheel's zoom in
  reaches 1.5, activate the `tap` of the world view hit at the zoom
  centre, if any. An input that holds the camera (`phase` `"held"`,
  below) activates nothing at 1.5, neither then nor when it is let go,
  and neither does a wheel meanwhile: the program decides at the lift,
  whose report has the scale.
  A plan's `reveal` can scrub a prepared route by zooming out. In a scroll group with no
  directional action, scroll vertically to reveal the clipped content.
  Bound the offset between zero and the greatest excess of a member's
  bottom over its clip's bottom. A host **SHOULD** group a touchpad
  burst, including momentum, so one gesture does not visit twice.
- Project both poses before interpolating. Use one progress value for
  all views. While scrubbing a directional route, divide signed travel
  along the chosen direction by at least one CSS pixel of `distance`
  and clamp to [0, 1]. Reversing retraces the same path. Commit on
  release with positive travel at least `threshold`. Below it, on
  cancellation or on loss of capture before release, return without
  an action. Recognizing holds, pinches, slop and the end of a burst
  follows platform input conventions.
- Match by `id`. Interpolate rectangle, opacity and clip continuously
  at sub-cell precision, using a missing clip's rectangle when the
  other pose clips. At progress 0.65 switch to the destination source
  if specified. Until then keep the starting image, including a frozen
  grid. With no destination source keep that image through the move.
  Draw departing unmatched views behind the destination order. Translate
  departing views by progress times `shift` and arriving ones by
  (progress − 1) times `shift`, clips included. With zero shift fade
  them out and in instead.
- The host runs the move, reversal and finish on its clock. A program
  update uses `ms`. A prepared action can still animate when updates
  are instant (default finish 300 ms). Respect reduced motion by
  skipping timed interpolation. Neither a round trip nor a stream of
  program frames may be required to complete a prepared move.
- Send one `a=ev:s=scene:e=motion:t=next` on commit, naming the stage
  and action. The detail is `{"rev":int,"travel":[float,float],"drop":str,
  "camera":[float,float,float]}`. Give the initiating revision, signed
  displacement in CSS pixels ([0, 0] for a tap), an empty string except
  on a drop, and the current camera or [0, 0, 1]. For an action without
  a preview keep showing the current pose.
- Hold the result and take no further stage actions until the program
  answers with a higher revision or ends the plan. The program **SHOULD**
  answer even if it declines the action. With `ack` equal to the action,
  finish the local move once, even on an early answer, and settle at
  the supplied pose without replay. A different new plan may correct
  the pose. Use `rev` to discard events from superseded plans.
- Coalesce changes of camera (about 120 ms between reports) and report
  the final camera with `a=ev:s=scene:e=camera`, no target and detail
  `{"rev":int,"camera":[float,float,float],"phase":str,"cut":bool}`. Neither event
  clocks animation frames. Visit history, Back, pane relationships and the
  preview update schedule belong to the program and its embedding.
- `phase` says what has the camera, so that a program can tell a pause
  from the end:
  - `"held"`: an input that can move the camera is down on the stage, a
    finger, a button or a touchpad's direct scroll or pinch. It is held
    until the last finger or button is up, or the platform says that the
    direct scroll or pinch has stopped. A pause is no end, and neither is
    one of two fingers lifting.
  - `"coast"`: the input was let go and the camera moves on by itself.
  - `"rest"`: neither. An input that is cancelled or whose capture is lost
    ends here too, with `"cut":true` in that report, as a drag's end has it
    (§9.1): nobody let go, so a program that acts on a lift does nothing.
    With several fingers down the last to end decides, lifted or
    cancelled. The host leaves `cut` out otherwise.

  Report each change of phase at once, even where the camera is as it was
  in the last report, and in place of a report that waits. So a press
  brings `"held"` before anything moves, and a lift `"coast"` or `"rest"`.
  Where a new plan or a committed action ends an input or a coast, the
  camera is at rest, no report says so, and that input brings no more
  reports, though its fingers may still be down. An input that a host takes
  during a plan's timed move is reported with that plan's revision and
  camera. For a wheel whose stop the host can't tell, leave `phase` out.
  A host from before `phase` never sends it.
- A new plan can end what the user does with the camera. So a program that
  answers a change of camera with a plan, such as its world drawn again
  for another scale, **SHOULD** send it at `"rest"`, and not while the
  last report says `"held"`. It **MAY** send it during a coast, which that
  can end too. Once it has sent a plan it **SHOULD** take the camera to be
  at rest until a report with that plan's revision says otherwise. A host
  may miss a lift, so a program **MAY** stop waiting for `"rest"` after a
  time of its own. After a report without `phase` it can only go by a
  pause in the reports.

### 9.13 Input over cells

A program that reads the mouse can take a swipe, a gesture or a modified
wheel in a rectangle of terminal cells. The rectangle draws nothing,
takes no focus and claims only the requested input. This is optional in 0.13.
Use it only after a query answered in 0.13 with `zones` in `features`.
A host that supports swipes from direct, phased touchpad scrolling
also reports `padswipe` with `zones`. Neither follows from the version.

```
ESC ] 7279 ; a=zones ; <base64 msgpack {"areas": [area]}> ST
```

- **An area** has `id`, a string with the syntax of a surface name (§3.5),
  and `c`, `r`, `w`, `h`, integers as in §9.6. The first
  column and row are nonnegative, the spans positive (§3.3). It asks for one or more
  of `swipe` or `gesture` (boolean, absent means false), or `wheel` (an
  array of distinct integer modifier masks from 1 to 15, absent means
  empty). Give each area a different id. At most 256 areas. A bad list
  or a command without negotiation is `EINVAL` and changes nothing.
- **Replacement.** A list replaces the active screen's list atomically.
  No body or an empty list clears it. Keep the two screens separate,
  clip at their edges and follow the lifetime and mouse-reporting rules
  of §9.6. The list is independent of `a=touch`. Clear both on RIS or
  loss of negotiation. A program clears its list before making way for
  another on the same screen.
- **Routing.** First honor platform-reserved input, existing captures and
  stage actions (§9.12). For a swipe, a surface taking the pointer
  (§9.3) comes first. For a wheel or gesture, a surface comes first
  only when the hit element or an ancestor asks for that kind in
  `data-on`. Otherwise test the areas, even over that surface.
  Test only areas asking for this kind and, for a wheel, this
  exact mask. The last matching area wins. A touch in a §9.6 drag area
  still drags as that section says. Outside a match leave the ordinary
  path intact, including taps, selection, mouse and pen drags, and
  unmodified wheel notches. No synthetic mouse report, scrolling or
  second delivery for an input taken by a zone.
- **Events** use `a=ev:e=<kind>:t=<id>` with no `s`. They count in the
  terminal stream (§9.10) and need no acknowledgement to advance. Cells
  are zero-based screen coordinates. Distances are CSS pixels. The
  program chooses the axis, threshold and action. The host chooses no
  command and changes no terminal geometry.

**Swipe.** An unmodified single finger crossing the tap slop, or direct
unmodified touchpad scrolling on a host with `padswipe`, starts a swipe
at the original contact or pointer. A tap and long press keep their
ordinary meaning. A touchpad that gives the host only wheel events has
no reliable lift. In that case do not infer a swipe from a quiet period.

- Send `swipestart`, then `swipe` on change at most once per frame, then
  exactly one `swipeend`. Each carries `c`, `r` at the start, `pointer`
  (`"touch"` for a finger, `"mouse"` for a pad) and
  `translation: [float, float]`. Start at [0, 0]. Include the motion
  through slop in the first update. Report signed cumulative displacement,
  right and down positive, a pad's content motion being [−dx, −dy] as in
  §9.11. Report reversal through zero. A pause is no end.
- End on lift or the platform's direct scroll stop. Include the last
  delta even on a combined move and stop. Consume the momentum of a
  captured stream without reporting another move or end. On cancellation
  send `swipeend` with `cut: true`, never an ordinary end.
- A `swipeend` that isn't cut also carries `velocity: [float, float]`,
  how fast the finger moved as it lifted, worked out as a `dragend`'s is
  (§9.1), by the times the platform gives its input and not by when the
  host handles it. For a pad it is the platform's or the host's own
  measure at the stop, with the signs of `translation`. Held still for
  100 ms before the lift, it is `[0.0, 0.0]`. A host that can't tell
  leaves it out, and a program then goes by `translation` alone.

**Gesture.** Use `gesturestart`, `gesture` and `gestureend` as in §9.8
for two fingers starting in the same gesture area or a platform pinch
there. The screen replaces the element for coordinates and `origin`.
The start cell is the original centre or pointer. Updates and end
report the current centre. The second finger may arrive while the first
is still within tap slop. Wait for §9.8's slop before starting.
A scroll or drag already delivered to the cells may keep its capture.
Cut a swipe before a gesture takes over. On cancellation add `cut: true` to `gestureend`.
A program can act once on an uncut end using its final scale and the
start cell. A platform that reports only Ctrl+wheel supplies a wheel,
never both events for one input.

**Wheel.** Send `wheel` as in §9.9, with the pointer's screen cell,
`dx`, `dy`, `precise`, `pointer` and actual `mods` (§9). In particular
Command is Super (8), and Ctrl is 4. Match before mouse encoding.
No remapping. Never merge across targets, modifier changes or precision
changes. A native pinch and wheel notches do not begin a swipe.

A wheel stream taken by an area stays with it even if a stage appears
under the pointer. If the area stops taking that input, consume the rest
of the stream silently. With platform phases, use the direct stop or
cancel and discard any momentum, even after a modifier is released or
the list changes. Without phases, the same modifiers and precision
continue the stream until 150 ms of quiet (§9.11). A change of either
starts a new hit test. This timeout applies to wheels only.

**Capture.** Keep the starting owner to the end even outside its area.
Moving the same id preserves capture. Removing its requested input,
a screen change, losing mouse reporting, focus loss or platform cancel
cuts a swipe or gesture once and drains the sequence. On terminal reset
or loss of negotiation discard outstanding input without sending events
into a new session. Do not replay a captured sequence into the
next screen. A multiplexer advertises these features only where it can
clip the areas, map ids and coordinates both ways, and route each
sequence to the owner that started it.

### 9.14 Moving what is on the screen

With `parts` (§4) a program can move panes that are already on the screen
without sending them again, and hand over to live content without a jump.
This is optional in 0.13. Use it only after a query answered in 0.13 with
`parts` in `features`. Where this section is silent, §5.6 and §9.12 hold. A
plan that uses none of it behaves as they say.

**An exchange.** Two panes side by side under a bar of one row, cells of 8 ×
16 CSS pixels. `heads` is one document with both headers. The stage covers
rows 2 to 36, and the bar stays live throughout.

```text
CSI 2;1H
a=cells:s=grid                         a=place:s=grid:c=120:r=35:C=1
a=doc:s=heads                          a=place:s=heads:c=120:r=2:z=1:C=1
a=doc:s=scene
a=place:s=scene:c=120:r=35:z=20:C=1:motion=1
{"rev":1,"views":[
  {"id":"left","cells":"grid","part":[0,2,60,33]},
  {"id":"right","cells":"grid","part":[60,2,60,33]},
  {"id":"left-head","held":"heads","part":[0,0,60,2]},
  {"id":"right-head","held":"heads","part":[60,0,60,2]}]}
```

A click makes the right pane take the whole width. The program writes the new
cells and the new header and sends this plan, all in one synchronized output.
The left pane leaves to the left, and the right one grows.

```text
a=place:s=scene:c=120:r=35:z=20:C=1:motion=1
{"rev":2,"ms":175,"shift":[-480,0],"views":[
  {"id":"right","cells":"grid","part":[0,2,120,33],"pin":"tl"},
  {"id":"right-head","held":"heads","part":[0,0,120,2],"pin":"tl"}]}
```

The pane's own program redraws at the new width a little later, usually while
the move still runs. The program then says so, and the view shows the live
cells from there on:

```text
a=live:s=scene:t=right
```

#### Views

| view field | meaning |
| --- | --- |
| `part` | [c, r, w, h], ints: columns and rows counted from the top left of the surface that `cells` or `held` names. Default: all of it |
| `held` | name of a placed surface with a document, current pose only. The view shows that surface. Not together with `cells` |
| `pin` | `"tl"` or `"bl"`: keep what the view shows at its own size, with this corner on the view's, clipped to the view. Default: stretch it |
| `fill` | `"#rrggbb"`: what a view with `pin` shows around that. Default: the terminal's background for `cells`, nothing for `held` |
| `when` | [a, b] with 0 ≤ a ≤ b ≤ 1: the part of the move's progress in which this view goes from its start to its place here, default [0, 1]. It covers place, clip and opacity, and counts after `ease`. With [0, 0] the view is in place from the start |
| `from` | {`r`, `clip`, `alpha`}: where this view starts if it arrives without a match, in place of the pose's `shift`. Each defaults to the view's own |

- Several views of the current pose may bind cells. They name the same cells
  surface, and each has a `part`. Parts may overlap.
- A view with `held` follows the rules for a view of cells in §5.6: it
  stands on its part, `r` can be left out, and the current pose gives it no
  world, scroll group, clip or opacity. The pose also needs a view of cells.
  The held surface is no backdrop and has a smaller `z` than the stage,
  whose ground hides it during a move.
- A part has a positive size and lies inside its surface and inside the
  stage. The held parts of a pose have at most 16,777,216 device pixels
  together.
- `pin`, `fill`, `when` and `from` belong to the pose a move goes to. A
  plan that turns a move back gives its own.
- A violation gives `EINVAL` and keeps the previous plan.

#### The work area

With `parts` a stage can be placed at any cell of the alternate screen, if it
fits on the screen from there. That rectangle is the work area.

- All coordinates of the plan, the camera and events count from the stage's
  top left.
- The ground, every view and every picture are clipped to it, during a move
  too. Cells and surfaces outside stay live and keep their input.
- At rest, a view of cells or `held` is a hole: everything under the stage
  shows there and takes its input as if the stage weren't there. A program
  that wants its stage at rest to change nothing covers the area with such
  views.
- An input sequence belongs to the stage only if it starts inside: for a
  pinch both fingers, for a platform pinch or a wheel the pointer. It stays
  the stage's when it leaves the area. Input that starts outside never
  becomes the stage's.
- Where another placement overlaps the area, the one above takes the pointer
  (§5.2).
- A plan that moves or resizes the stage ends any move, and shows its own
  pose at once, whatever `ms` says. So does a change of the screen's or the
  cells' size, with the pose the move was going to.
  Capture is released, and the rest of a captured sequence goes nowhere.

#### What a view shows during a move

A move runs from the first change of pose until every view is in place, which
is when it **lands**. A plan, a gesture on the stage or `a=scrub` starts one.

- **Pictures.** As a move starts, the host keeps each view as it was last
  presented, even if the same synchronized output has already replaced its
  cells or its surface. A change shown before the plan came is not kept.
  A picture of cells includes the backdrops (`b=1`) under them. Any other
  surface under the stage is hidden while a move runs, unless a view holds
  it. The view shows that picture until the move lands or a source
  takes over (§9.12). The program's output goes on being processed, unseen.
- **Arriving views.** A view with no match shows its `src` if it has one. A
  view with a `part` and no `src` shows the live content of that part, moved
  with the view. So a pane that slides in needs no copy, if the batch that
  starts the move has written it. The move's first frame already shows
  everything that the program sent before the plan. The move, also that of a
  scrub with `ms`, begins when that frame is on the screen: a late one delays
  it and takes nothing off it.
- **Turning back.** A plan or a scrub that arrives during a move starts from
  what is on the screen, with the pictures that are there. A view that showed
  live content keeps it as it was before that batch.
- A held surface that is changed, hidden or deleted during a move keeps its
  picture until the move lands.
- **Input.** While a plan that uses this section or a scrub moves the stage,
  the pointer, the wheel and swipe zones (§9.13) go where they will go when
  it has landed, by the plan's own pose. So a press can end one move and
  start the next, and a drag over the cells can steer a scrub. Only a gesture
  of the stage itself (`hit`, `camera`) keeps its input.

#### Another way there: `via`

A plan moves straight to its own pose, and what leaves goes by `shift`. With
`via`, a pose in the shape of a route, the move runs to that pose first and
then lands in the plan's. It gives each leaving view its own end, and an
order among the others. Here the left pane stands until the arriving one
touches it, and the squares leave to the right:

```text
{"rev":3,"ms":140,"ease":[0.3333,0.3333,0.6667,1],
 "via":{"views":[
   {"id":"left","r":[-480,32,480,528],"when":[0.5,1]},
   {"id":"squares","r":[960,0,64,560]},
   {"id":"new","cells":"grid","part":[0,2,120,33],"from":{"r":[960,32,960,528]}}]},
 "views":[{"id":"new","cells":"grid","part":[0,2,120,33]}]}
```

A view in `via` may name `cells` or `held` with a part. It then shows its
picture, or the live content if it arrives, at any `r`, `clip` and `alpha`.
`r` defaults to where the part is. The program makes `via` end where the
plan's pose begins, or the landing is a jump.

#### Handing over to live content

A picture gives way to the live content when the move lands, or earlier if
the program says that the content is ready. The two may differ: a program
redraws after a resize, or a pane has printed during the move.

| plan field | meaning |
| --- | --- |
| `ease` | [x1, y1, x2, y2], the curve of `ms` as in CSS `cubic-bezier()`, x from 0 to 1 and y from −1 to 2. Default: the host's |

- `a=live:s=<stage>:t=<view>` says that a view's live content is ready, and
  without `t` that every view's is. The view shows it as soon as everything
  that the program wrote before the command is on the screen, during a move
  too, moved and pinned as the picture was. Until then it keeps its picture,
  and the move doesn't land, for a second at most. It counts for the last
  accepted plan. A view the pose doesn't have, or one that shows live content
  already, is ignored. Without a plan it gives `EINVAL`.
- At landing every other view shows its live content.
- Input is the live content's from landing on, as at rest.
- A plan or a scrub that comes meanwhile starts from what each view shows.
- When a move is over, the stage sends `landed` with {`rev`: the plan's}. It
  does so for a plan that uses this section or comes after a scrub, and for a
  scrub, if its `ms` isn't 0, also where reduced motion skipped the way. It
  sends none for a move that another plan or scrub cut short. A program that
  deletes a source, or sends the next plan, by a clock of its own can cut a
  late move short. It waits for `landed`.

#### Steering a move: `a=scrub`

A program that follows a drag itself puts a route at a point of its progress:

```text
a=scrub:s=scene:t=back  {"at":0.42}
a=scrub:s=scene:t=back  {"at":0,"ms":175}
```

| field | meaning |
| --- | --- |
| `at` | required, 0 to 1: the progress to go to |
| `ms` | int from 0 to 2000, default 0: how long to take from where the route is now |
| `ease` | as in the plan |

- `t` names a route of the current plan, else `EINVAL`. A newer scrub
  replaces an older one at once, and the host shows the newest in each frame.
  Another route starts from the current pose.
- At 0 the current pose is at rest again. At 1 the route's pose stays until
  the next plan.
- A host **SHOULD** paint the sources of a plan's routes while the stage is at
  rest, before the first scrub.
- No `motion` event is sent. To commit, send the new cells and a plan whose
  `ack` names the route: it runs on from where it is to its end, in the
  plan's `ms` and `ease`, and lands in the plan's pose. A route that was
  never scrubbed runs from its start. A steered stage takes no gesture of its
  own until then.
- While the user has a gesture on the stage, or the stage waits for an answer
  to an action (§9.12), a scrub is ignored.

## 10. Keyboard and focus

### 10.1 Who has the keyboard

A surface **has the keyboard** when the user clicks an element in it that
takes focus, or the program gives it with:

```
ESC ] 7279 ; a=focus:s=<name>[:t=<element id>] ST
```

- **With `t`:** the element is focused (`ENOTARGET` if there is none). A
  text field keeps its selection (§10.2). An element that is not
  focusable (below: it takes no focus and has no `tabindex`), or is
  disabled, inert or not rendered, is not focused, and that is no error:
  the surface takes the keyboard, and an element that had focus keeps
  it, as HTML's `focus()` leaves it; with none, nothing is focused.
- **Without `t`:** the surface's focused element keeps focus, or else the
  first of the elements that take focus (below) receives it.
- **Echo:** no `focus` event is sent for focus the program gave.
- **A prefix ends** (§10.5) with either form, whether or not focus moves.
- **The host says where the user puts focus.** Each time the user focuses
  an element of a surface, by a click or with Tab (§10.2), whether the
  surface had the keyboard or not, the host sends `focus`. Its `t` is the
  id of the nearest element that has one, from the focused element
  outward, and absent if none has. So a program knows which element the
  keys it is given come from (§10.2, *Keys for the program*). The `change`
  that focus leaving a text control commits comes first, and a click's
  `press` before both (§9).
- **A click** is a press of the primary button without Alt (§9.2), a
  tap, or a touch that becomes a drag (§9.1).
- **Elements that take focus** on a click, unless they are disabled:
  - `input`, `select`, `textarea` and `button`;
  - links with an `href`, except hyperlinks (§9), which are the terminal's
    whatever their `tabindex`;
  - the first `summary` of a `details`;
  - editing hosts (`contenteditable`);
  - any element with a `tabindex` of 0 or more.

  A click on a `label` is a click on its control.
- **A click on anything else takes nothing.** On a surface with no such
  element a click never takes the keyboard, and no `focus` is sent: every
  key would reach the program anyway (§10.2). A program that needs to know
  the user went to the surface all the same places it with `p=1`, and
  hears `press` (§9).
- **A click elsewhere gives the keyboard back** to the terminal: on the
  cells, on another surface, or inside this one on an element that does not
  take focus. The host sends `blur`.
- **A surface placed with `keep=1`** (§5.2) keeps the keyboard while one of
  its controls that take text has the focus: a text field or an editing
  host. A press of a finger or a pen on the cells, on another surface, or
  in this one on what takes no focus moves no focus, commits nothing and
  sends no `blur`, and the control keeps its caret and what is selected in
  it. So a phone's on-screen keyboard stays as it is. The press is
  otherwise what it is without `keep`: a mouse report, `press`, `click` or
  any other event. A program that wants the keyboard to go on such a press
  sends `a=blur`.
  - **What such a press focuses.** In every surface, a button, a link, a
    `summary`, a checkbox, a radio button and an element that takes focus
    only by its `tabindex` do what a click on them does, and the focus
    stays where it is. Any other control takes the focus as without `keep`:
    another text field, a `select`, a slider.
  - **Only a finger's and a pen's press is held off.** A mouse's takes the
    keyboard as without `keep`: in a browser the same step gives the focus
    and begins a selection, and a user marks text elsewhere while a field
    has the focus. `tab` and `shift+tab` (§10.2), `a=focus` and an
    assistive technology that moves the focus move it as ever.
  - **It ends with the placement.** A surface that is hidden, deleted,
    detached or placed without `keep=1` holds nothing from then on.
    Whatever else takes the focus from the control does so as ever, and so
    do the terminal's own ways to take the keyboard, such as its window
    losing the focus.
  - **A keyboard put away stays away.** A press that is held off **MUST
    NOT** bring back an on-screen keyboard that the user has put away.
  - **A multiplexer** decides for the programs in its panes: it **MAY**
    leave `keep` out of their placements, and then **MUST NOT** list the
    feature to them.
- **The focused element goes away.** When the focused element leaves the
  document, or stops taking focus, it loses focus, as in HTML's focus
  fixup. The surface keeps the keyboard with nothing focused (§10.2).
  - **Leaving the document:** a delta removes it or what holds it (§6),
    or a new document replaces the one it was in (§5.1).
  - **Stopping taking focus:**
    - **No longer focusable:** it is none of the elements that take focus
      (above) and has no `tabindex`: a link whose `href` is removed, an
      editing host no longer `contenteditable`, an element whose `tabindex`
      is removed. An element with a `tabindex` that parses as an integer, of
      any value, is focusable, so a focused one whose `tabindex` goes from 0
      to -1 keeps focus, and so does one with `tabindex=-1` that `a=focus`
      gave focus, though no click would.
    - **Disabled,** as HTML has it: its own `disabled`, or a disabled
      `fieldset`'s, unless it is inside that fieldset's first `legend`.
    - **Inert:** made `inert`, or inside an element made `inert`.
    - **Not rendered:** `display: none`, its own or an ancestor's, which
      a `hidden` attribute gives too; inside an element whose content is
      skipped (`content-visibility: hidden`, a closed `details`); or
      `visibility: hidden`, which browsers refuse focus though HTML counts
      it rendered.

    `opacity: 0` does not count, nor does anything else that leaves the
    element rendered and focusable in a browser: scrolled out of view,
    clipped, covered, or outside the placement's window (§5.2).
  - **When:** a delta or a document that removes the focused element, or
    makes it disabled, inert or no longer focusable, takes effect before
    the next key or pointer event the surface is offered. What CSS hides
    takes effect at the next layout, which the host runs before it offers
    the next key; a resize lays the document out again.
  - **No `blur`, no `focus`.** The surface keeps the keyboard, which is
    what `blur` would deny, and no element was focused. A text control
    the user changed commits it as focus leaving it does (§9), with its
    `change`, as HTML's fixup does for an element still in the document;
    one removed sends nothing. A program that removed or disabled the
    element knows it did. One whose element layout alone hid is not told,
    and the last `focus` it heard (§10.2, *Keys for the program*) is then
    stale.
  - **With nothing focused,** the keymap is the `body`'s (§10.2, *Keymaps*):
    a key it gives the program, or binds to a scroll action, does that, and
    every other key but a scrolling document's own scrolling keys (§5.3)
    reaches the program. `tab` focuses the first of the elements that take
    focus (above), as `a=focus` without `t` does, and `shift+tab` the last;
    with none, the surface loses the keyboard, as past the last (§10.2). A
    prefix (§10.5) goes on, since the surface kept the keyboard, and so does
    one the body's keymap starts.
- **A detached surface** (§5.5) never has the keyboard: `a=focus` is
  `EDETACHED`, whatever its `t`, and `a=blur` does nothing.
- **A backdrop** (§5.2) never has the keyboard either: `a=focus` on a
  surface whose placement is one is `EINVAL`, whatever its `t`, or
  `EDETACHED` if it is detached as well, and `a=blur` does nothing. A
  surface that has the keyboard gives it back when it is placed as one,
  and the host sends `blur`. A surface with no placement, hidden (§5.4) or
  not yet placed, is no backdrop.

The program takes the keyboard back with `a=blur:s=<name>`. The focused
control commits its value first (a `change` may follow), and then `blur` is
sent.

### 10.2 Keys

While a surface has the keyboard, each key either goes to its focused element
or reaches the program. The surface is offered the key as the user pressed
it, before the terminal's own shortcuts, and then, if it does not use it,
as the program would read it (§10.4). A key the terminal turns into
other input, such as a binding that sends text or a key the user remapped,
is offered the second time as the key that input reads as.

| focused element | keys it uses |
| --- | --- |
| text field: an `input` of type `text`, `search`, `url`, `tel`, `email`, `password` or `number` (or a type the host does not know, which is `text`), a `textarea`, an editing host (`contenteditable`) | the keys its keymap binds, and printable characters (below) |
| an `input` of a date or time type | characters, `space`, `backspace`, `delete`, the arrows, `home`, `end`, `page_up`, `page_down`, `enter`, unmodified or with `shift` only |
| `select` | characters, `space`, `arrow_up`, `arrow_down`, `home`, `end`, `page_up`, `page_down`, `enter`, unmodified or with `shift` only |
| `button`, an `input` of type `button`, `submit` or `reset`, `a`, `summary`, checkbox, radio button | `space` and `enter`, unmodified or with `shift` only |

- **`tab` and `shift+tab`** move between the elements of the surface that
  take focus (§10.1), and the host sends `focus` for the one they move to.
  Past the last one, or before the first, the surface loses the keyboard:
  the host sends `blur` and the terminal has the keyboard again. The one
  exception is `tab` in a text field whose keymap gives it the program
  (below, *Text fields*).
- **`escape`** is never used by the surface, except by a select's open list
  (below). It reaches the program, which decides, for instance by sending
  `a=blur`.
- **After a prefix** (§10.5), every key reaches the program, before
  anything below.
- **A key the element gives the program**, bound to `program` or
  `prefix`, reaches it, whatever the element or the scrolling (§5.3) would
  do with it (below, *Keys for the program*), as a command it takes where
  the key is one (§10.6).
- **A key the element binds to a scroll action**, and does not use, scrolls
  the surface's document (below, *Scrolling keys*).
- **Every other key** reaches the program as ordinary terminal input, in the
  keyboard encoding the program has enabled, or as an edit command it takes
  (§10.6). A program's own keymap therefore keeps working while a surface
  holds the keyboard. So do `shift+f10` and `context_menu`, the keys that
  open a context menu, unless the host reports them as `contextmenu` (§9):
  the program, which knows the focused element from the last `focus`
  (§10.1), opens the menu it would open on a `contextmenu`.

#### Keymaps

A **keymap** binds keys to actions: a text field's editing actions
(*Text fields*, below), `program` and `prefix`, which give a key to the
program (*Keys for the program*), the scroll actions (*Scrolling keys*),
and `default`, which gives a key back to the host (*A key given back*). A
program writes keymaps in two attributes:
- **`data-keys`** is the element's own. It holds only while that element
  is focused.
- **`data-keys-inner`** holds while something inside the element is
  focused, and never while the element itself is. A key meant for both
  is written in both.

The focused element's keymap is, in order:
1. the default keymap, for a text field only (*Text fields*);
2. the `data-keys-inner` of each element from the document's root down to
   the focused element's parent, not the focused element's own;
3. the focused element's own `data-keys`.

Each overrides what came before it key by key: a binding replaces the
earlier binding of its key, and leaves the others as they were. A program
sets its fields' keymap once, in the `data-keys-inner` of an element that
holds them. A field that needs one key otherwise says only that, in its
own `data-keys`.

Both attributes are a list of bindings separated by ASCII white space
(space, tab, line feed, form feed, carriage return), as HTML's
space-separated tokens are. A binding is `key=action`, split at its last
`=`: the key is read as §10.4 reads one (`ctrl+a`, `mod+s`,
`alt+arrow_left`; `alt+==line-start` binds `alt+=`), and the action is
one of the editing actions (*Text fields*), a scroll action (*Scrolling
keys*), `program`, `prefix`, or `default`. A host **MUST** ignore:
- a binding whose key does not parse or whose action it does not know;
- a binding to `default` in `data-keys-inner`;
- bindings of `shift+tab` and `escape`, and of `tab` to anything but
  `program` or `default`, which keep their meaning above.

**Each reader takes what it has a use for.** A keymap is read by the
focused element, by the surface with nothing focused, and by a selection
in the document (§11). A binding its reader does not take is as if it
were not there: it neither acts nor overrides the bindings before it.

| reader | takes |
| --- | --- |
| a text field | the editing actions, `program`, `prefix`, and `tab=program` |
| any other element | `program`, `prefix` and the scroll actions |
| the surface, with nothing focused | what any other element takes |
| a selection in the document | `copy`, with `program` and `prefix` as overrides of it (§11) |

- **`program`, `prefix` and `default` are overrides for every reader,**
  `default` from an element's own `data-keys` only (above). A nearer one
  replaces a farther binding of its key to any action, the selection's
  `copy` included: under `mod+c=program`, `ctrl+c` on Linux does not copy
  a selection (§11).
- **A key the focused element uses** it takes to `program` or `prefix`
  from its own `data-keys` only, never from a `data-keys-inner`. For a
  text field these are the keys it types: a character or `space`, with no
  modifier but `shift`. For any other element they are its row of the
  table at the start of §10.2: a button's `space` and `enter`, a select's
  characters and moves, a date input's keys. A list or a pager that gives
  `j` or `space` to the program in its `data-keys-inner` leaves its fields
  typing them, its buttons pressing on `space`, and its selects picking
  with `j`. A text field's editing keys are not among them: an
  `arrow_down=program` in `data-keys-inner` reaches a field inside it,
  which takes the key back with `arrow_down=default` in its own
  `data-keys`.
- **With nothing focused,** the keymap is the `body`'s, as HTML makes the
  body the active element then. The body stands for the whole document,
  so its keymap is the `data-keys-inner` of the root and of the body, then
  the body's own `data-keys`, read as any other element's.
  A program writes them on its `body`: `<body
  data-keys-inner="mod+k=prefix">` in an `a=doc` payload, a whole document
  or a fragment, gives the body that attribute, as the HTML parsing
  algorithm does (§5.1). A payload with no `<body>` gives the body no keys
  of its own, and only the root's `data-keys-inner` holds; a second
  `<body>` in one adds only the attributes the body does not have yet. A
  delta's HTML never sets the body's attributes, since `<body>` is ignored
  where a fragment is parsed for an element: to change the body's keys
  later, a program gives the body an `id` and sets them with `attr`
  (§6.1), or sends a new document.
- **A selection's keymap** is the default keymap, then the
  `data-keys-inner` of the root and of the body, of which it takes
  `program` and `prefix` only, then the body's own `data-keys`. It takes
  `copy` from the body's own `data-keys` alone, and reads no other
  element's keymap (§11).

#### Selects

A focused `select` picks an option with its keys, as a browser's closed
select does on Linux and Windows. Each pick is heard at once (§9): `input`,
with `data-on~=input`, then `change`.
- **Up and Down** pick the option before or after the picked one; **Home**
  and **End** the first and the last.
- **A character** picks the next option after the picked one whose label
  starts with it, ignoring case, going round to the first. A host **MAY**
  match several characters typed in quick succession, as browsers do.
- **Page Up and Page Down** move further, by as much as the host likes.
- Disabled options are passed over, and a key with no option to go to picks
  nothing.

**The list** is the host's to show or not:
- A host **MAY** show no list. The select then works by its keys alone, and
  Space and Enter do nothing. A program that wants a list on every host
  draws its own: a button, and a surface at a higher z (§5.2) placed by the
  `area` its click reports (§9).
- A list a host shows opens as a browser's does, on a click or a key, and
  may be drawn past the surface's rectangle, over the cells and other
  surfaces, as a browser draws one past the page. While it is open it has
  every key, Escape and those the keymap gives the program included, and
  it closes on a pick, on Escape, and when the select loses focus.

#### Text fields

A text field's **keymap** binds keys to editing actions: the default
keymap, then what the program writes (*Keymaps*, above). It takes no
scroll action (below, *Scrolling keys*).

**A field may give the program `tab`.** `tab=program` holds in a text
field's keymap, wherever in it the binding stands, and only there:
- The field gives the program `tab`, as any key bound to `program` (*Keys
  for the program*, below). The program decides what it does: it completes
  what was typed with `a=field` (§6.4), or moves focus itself with
  `a=focus`.
- `shift+tab` still moves focus back, and `escape` still reaches the
  program, so the user always has a way out of the field.
- Outside a text field a host ignores it, as every binding of `tab`, and
  focus order stays the host's. A field inside an element whose
  `data-keys-inner` binds it gives the program `tab`. A button beside it
  moves focus on `tab` as before, and so does a field inside it that binds
  `tab=default` in its own `data-keys` (*A key given back*, below).

The default keymap is the keys every host binds, then those of the host's
platform modifier, `Mod` (§10.4), then the host's edit shortcuts. Every
host binds:

| key | action |
| --- | --- |
| `arrow_left`, `arrow_right` | `char-backward`, `char-forward` |
| `alt+arrow_left`, `alt+arrow_right` | `word-backward`, `word-forward` |
| `home`, `end` | `line-start`, `line-end` |
| `backspace`, `delete` | `delete-char-backward`, `delete-char-forward` |
| `alt+backspace`, `alt+delete` | `delete-word-backward`, `delete-word-forward` |
| `arrow_up`, `arrow_down` | `line-previous`, `line-next` |
| `page_up`, `page_down` | `page-up`, `page-down` |
| `enter` | `submit` in an `input`, `newline` in a multi-line field |

Where `mod` is `ctrl`:

| key | action |
| --- | --- |
| `ctrl+arrow_left`, `ctrl+arrow_right` | `word-backward`, `word-forward` |
| `ctrl+home`, `ctrl+end` | `input-start`, `input-end` |
| `ctrl+backspace`, `ctrl+delete` | `delete-word-backward`, `delete-word-forward` |

Where `mod` is `super`:

| key | action |
| --- | --- |
| `super+arrow_left`, `super+arrow_right` | `line-start`, `line-end` |
| `super+arrow_up`, `super+arrow_down` | `input-start`, `input-end` |
| `super+backspace` | `delete-to-line-start` |
| `ctrl+a`, `ctrl+e` | `line-start`, `line-end` |
| `ctrl+b`, `ctrl+f` | `char-backward`, `char-forward` |
| `ctrl+p`, `ctrl+n` | `line-previous`, `line-next` |
| `ctrl+h`, `ctrl+d` | `delete-char-backward`, `delete-char-forward` |
| `ctrl+k` | `delete-to-line-end` |

The **edit shortcuts** are the host's, and the user's to change; a host
reports them as `edit` (§4). The same keys send a program in the cells the
edit commands it takes (§10.6). Unless the user changes them, they are:

| key | action |
| --- | --- |
| `mod+a` | `select-all` |
| `mod+c` | `copy` |
| `mod+x` | `cut` |
| `mod+v` | `paste` |
| `mod+z` | `undo` |
| `mod+shift+z`; `ctrl+y` where `mod` is `ctrl` | `redo` |

These are a text field's keys in a browser on Linux and Windows, where
`mod` is `ctrl`, and on macOS, where it is `super`: the Command key is
`super`, the Option key `alt` (§10.4), and `ctrl+a` and the keys after it
are Cocoa's. Shift selects with each move (below). A program that wants
one of them binds it to `program`. A host that sees only what the program
would read (§10.4) can offer a key only as that: in the legacy encoding a
terminal may send Control with Backspace as `0x08`, which is `ctrl+h`, and
a macOS terminal sends Command with the left arrow as `0x01`, which is
`ctrl+a`. It also names a character only by what it types, so a binding of
a physical key of the writing system (`ctrl+key_w`) holds only where the
host sees the key itself: one that should hold everywhere names the
character (`ctrl+w`).

A key goes to the field's keymap:
- **Bound:** the field does the action. A key bound to `program` or
  `prefix`, or to an action the field does not have (a multi-line one in
  an `input`, or `copy`, `cut` and `paste` where they have nothing to do,
  below), reaches the program.
- **Not bound, with `shift`:** a key that is not a character is looked up
  again without `shift`, so `shift+arrow_left` does what `arrow_left` does,
  and selects (below). A character with `shift` is not: `shift+g` is a key
  of its own, as `G` is in a browser.
- **Not bound, a character or `space`,** with no modifier but `shift`: the
  field types it at the caret. It types the text the key types: the
  character, a letter with `shift` as its capital, and a space.
- **Otherwise** the key reaches the program.

So a field uses only the keys its keymap names, and the characters it types:
a key the program did not give the field stays the program's.

The actions:

| action | what it does |
| --- | --- |
| `char-backward`, `char-forward` | moves the caret one character back, or forward |
| `word-backward` | moves the caret back over spaces, then over the word before them, to its start |
| `word-forward` | moves the caret forward over spaces, then over the word after them, to its end |
| `line-start`, `line-end` | moves the caret to the start, or the end, of its line |
| `delete-char-backward`, `delete-char-forward` | deletes the character before the caret, or after it |
| `delete-word-backward`, `delete-word-forward` | deletes from the caret to where `word-backward`, or `word-forward`, would move it |
| `delete-to-line-start`, `delete-to-line-end` | deletes from the start of the caret's line to the caret, or from the caret to the end of its line |
| `line-previous`, `line-next` † | moves the caret to the row above, or below, as near as it can to the place along the row where a run of these moves began; from the first row to the start of the value, from the last to its end |
| `page-up`, `page-down` † | moves the caret as many rows up, or down, as the field shows, the same way |
| `input-start`, `input-end` | moves the caret to the start, or the end, of the value |
| `select-all` | selects the whole value: the anchor at its start, the caret at its end |
| `copy` | puts the selected text on the clipboard, and leaves it selected |
| `cut` | puts the selected text on the clipboard and deletes it |
| `paste` | types the clipboard's text in place of the selection |
| `undo`, `redo` | undoes the field's last edit, or redoes the last one undone (below) |
| `newline` † | types a line break |
| `submit` | commits the field (§9 `change`), then submits its form, if it is in one (§9 `submit`): what Enter does in a text `input` |
| `program` | nothing: the key reaches the program |
| `prefix` | nothing: the key reaches the program, and so does every key after it (§10.5) |
| `default` | gives the key back to the host: what it does with no keymap (below, *A key given back*) |

† Multi-line fields only: a `textarea` and an editing host.

- **Characters** are grapheme clusters (Unicode UAX #29, extended), and a
  line break (CR LF, LF or CR) is one. The caret stops at the value's ends.
- **A space** is a character whose first code point has the Unicode
  `White_Space` property; a line break is one. **A word** is a run of
  characters that are not spaces.
- **A line** is the text between line breaks; an `input`'s value is one
  line. A **row** is a line as the field lays it out: a line that wraps is
  several rows.
- **A password field** (`type=password`) is one word: the word actions move
  to, or delete to, the start or the end of the value.
- **A selection** runs from its anchor, the end where it began, to the
  caret. The user makes one with the pointer, with Shift (below) or with
  `select-all`. It comes first: typing replaces it, and a delete action
  deletes it and nothing else. A move without Shift starts from its start
  when it goes back or up, and from its end otherwise, and the selection
  goes; `char-backward` and `char-forward` stop there.
- **Shift selects.** The moves are `char-backward`, `char-forward`,
  `word-backward`, `word-forward`, `line-start`, `line-end`,
  `line-previous`, `line-next`, `page-up`, `page-down`, `input-start` and
  `input-end`. A move done by a key whose name has `shift` (§10.4), bound
  with `shift` or looked up without it, moves the caret from where it is
  and keeps the anchor, which is where the caret was if nothing was
  selected. `shift+arrow_left` selects the character before the caret.
  `ctrl+shift+arrow_right`, `shift+end` and, in a `textarea`,
  `shift+arrow_down` go on by a word, to the line's end and by a row. When the
  caret comes back to the anchor, nothing is selected.
- **Where the caret starts:** at the end of the value, when the field
  enters the document and when the program sets its value with a delta
  (§6.2). A field keeps its selection while it is not focused, and
  `a=focus` gives it back as it was (§10.1). A program that puts the caret
  elsewhere sends `a=field` (§6.4).
- **Every edit** is an edit for the `input` and `change` events (§9), and
  for the field's `rev` (§6.4).
- **The clipboard** is the host's: the platform's, where there is one. A
  field has no `copy` or `cut` with nothing selected, nor in a password
  field, and no `paste` on a host that cannot read the clipboard: the key
  reaches the program, so Control+c on Linux still interrupts it. An `input` drops the
  line breaks from what it pastes, as HTML's does.
- **Undo.** Each text field keeps a history of its edits, as a browser's
  does, for as long as it is in the document:
  - Typing characters one after another is one edit, and so is deleting
    them one at a time, with `delete-char-backward` or
    `delete-char-forward`. The run ends with any other action, when the
    pointer moves the caret, and with `a=field` (§6.4). Every other edit,
    a cut, a paste and a change by `a=field` among them, is one of its
    own.
  - `undo` puts back the value and the selection from before the last
    edit, and `redo` those from after the edit last undone. A new edit
    drops the edits undone.
  - With nothing to undo, or to redo, the key is still the field's, and
    does nothing.
  - A value the program sets with a morph (§6.2, *Controls whose values
    the program sets*) clears the history. A change by `a=field` keeps
    it.

#### Keys for the program

A key that the keymap (*Keymaps*: the focused element's, or with nothing
focused the body's) binds to `program` or `prefix` reaches the program,
before the element uses it and before the surface scrolls with it (§5.3),
whatever the element. It takes a key it uses so only from its own
`data-keys` (*Keymaps*). It reaches it as terminal input, which names no
element: the last `focus` does (§10.1), or the program's own `a=focus`. A
key of an edit command the program takes reaches it as that command
instead (§10.6), since a key bound to `program` or `prefix` is one the
surface does not use.
- **Every focused element has a keymap** (*Keymaps*, above). Only a text
  field starts from the default keymap. A key with `shift` that is not a
  character and is not bound is looked up again without it.
- **Outside a text field,** an element takes only `program`, `prefix` and
  the scroll actions (below), and `default` in its own `data-keys`, and
  never `tab` (*Text fields*, above). A `data-keys-inner`'s `program` or
  `prefix` of a key the element uses it does not take: a button keeps
  `space` and `enter`. Its other bindings are as if they
  were not there, such as the editing actions a program gives its fields
  in a `data-keys-inner` above it, and the element uses those keys as the
  table at the start of §10.2 says.
- **With no element focused,** as after focus fixup (§10.1), the keymap is
  the `body`'s (*Keymaps*). A program that wants keys in a surface with
  nothing to focus writes them on the body, whose keymap holds with
  nothing focused; one that gives an element a `tabindex` and focuses it
  writes them in that element's own `data-keys`.

**A key given back.** `key=default` in an element's own `data-keys` gives
the key back to the host's own meaning, for that element, as if no element
above had bound it. A `data-keys-inner` binding to `default` is ignored
(*Keymaps*). An element needs it only for a key it does not use as the
table at the start of §10.2 has it, since a key it uses no
`data-keys-inner` gives the program: a text field's editing keys, and a
key that would otherwise scroll.
- **In a text field** the key does what the default keymap has it do, or
  types if it is a character, as in a field under no keymap of the
  program's.
- **Outside one** the key is the element's as the table at the start of
  §10.2 has it, then the surface's scrolling keys' (§5.3), and otherwise
  the program's as ordinary terminal input: `space` presses a button, and
  an arrow scrolls.

So a list whose rows take focus gives `space` and `backspace` to the
program in its `data-keys-inner`, to toggle and delete them. A button in a
row presses on Space, and a field in a row types a space, with no binding
(*Keymaps*). A field in a row that edits a name takes `backspace` back with
`backspace=default` in its own `data-keys`. A browser's page does the same
in script by not calling `preventDefault`; `default` is that, as data.

So a program that works a list, a menu or a table with the arrows binds
them in the `data-keys-inner` of the element that holds it, for the rows
that take focus, in its own `data-keys` where that element is the one
focused, and in both where focus goes to either. On a button in a
scrolling surface,
`data-keys="arrow_up=program arrow_down=program"` sends the arrows to the
program, where they would otherwise scroll the surface.

#### Scrolling keys

A focused element's keymap may bind keys to scroll actions, so that the keys
a program scrolls its cells with, such as a pager's `j` and `k`, scroll its
surfaces where the host scrolls them (§5.3):

| action | scrolls |
| --- | --- |
| `scroll-up`, `scroll-down` | up, or down, as far as the host scrolls with `arrow_up` and `arrow_down` |
| `scroll-left`, `scroll-right` | left, or right, as far as with `arrow_left` and `arrow_right` |
| `scroll-page-up`, `scroll-page-down` | up, or down, as far as with `page_up` and `page_down` |
| `scroll-half-page-up`, `scroll-half-page-down` | up, or down, by half the height of the box it scrolls (its scrollport) |
| `scroll-start`, `scroll-end` | to the top, or the bottom, as `home` and `end` |

- **What scrolls** is the nearest element that scrolls (the root, or an
  element whose `overflow` is `auto` or `scroll`), from the focused element
  outward, itself included, wherever the binding stands; with nothing
  focused, the root, so in a document whose root does not scroll, as one
  that scrolls a `main` inside it, such a key does nothing until an
  element inside the scroller is focused. Where it cannot move that way,
  the key goes
  outward as a gesture does (§5.3), as far as `overscroll-behavior` lets
  it, and never past the root: a key never scrolls the terminal. Where
  nothing it may reach can move, the key is used, and does nothing, unlike
  a key a browser scrolls with, which then goes on to the program (§5.3).
- **Order.** A key bound to `program` or `prefix` is the program's
  (above). Any other key the focused element uses (the table at the start
  of §10.2) stays the element's: `space` on a button presses it, and a
  character on a select picks. A key the element does not use and its keymap binds to a scroll
  action scrolls, before the surface's own scrolling keys (§5.3), and does
  not reach the program.
- **Along an axis the document does not scroll** (§5.1 `scroll`), a scroll
  action does nothing, and the key goes on as if its keymap did not bind
  it.
- **A text field takes no scroll action** (*Keymaps*). A binding to one
  neither acts nor overrides the bindings before it, so a field inside an
  element that scrolls with `j` still types `j`, and a `textarea` keeps
  `page-down` on `page_down`. A field's own text follows its caret (§5.3).

So a program that pages its cells with `j`, `k`, `g`, `G`, Space and `b`
binds the same keys on the element that scrolls on a surface:
`data-keys="j=scroll-down k=scroll-up g=scroll-start shift+g=scroll-end
space=scroll-page-down shift+space=scroll-page-up b=scroll-page-up"`
(`shift+space`, or it would page down as `space` does), for when it is
focused, and the same in its `data-keys-inner`, for when a link inside it
is. Where the root scrolls, its `data-keys-inner` alone does both, since
it holds with nothing focused too. Its buttons keep `space`, and its
fields type every letter.

A program that keeps the keyboard, or scrolls only on a condition of its
own, scrolls by the same steps with the `scroll` op (§6.1).

### 10.3 Key releases

hotty has no key events of its own. A program that needs to know when a key is
released (a game, say) enables the kitty keyboard protocol with *report event
types*. That is an ordinary terminal feature, and works the same with or
without hotty.
- The alternate screen keeps its own stack of keyboard flags, so a
  full-screen program enables them after switching to it.
- A surface that does not have the keyboard does not affect the keys at all.

### 10.4 Key names

A key is named as *myelin key names* 0.1 names it
([myelinkey/SPEC.md](https://github.com/neuroplastio/myelin/blob/myelinkey/v0.1.0/myelinkey/SPEC.md)
at the tag `myelinkey/v0.1.0`), in Ghostty's vocabulary: its modifiers,
each followed by `+`, then a physical key, a character or a modifier key.
`a`, `shift+a`, `?`, `enter`, `arrow_left`, `ctrl+a`, `alt+backspace`,
`ctrl+shift+arrow_right`, `super+enter` and `shift` are keys. That
document is part of this one for:
- **The names** (its §2):
  - the modifiers `super`, `ctrl`, `alt` and `shift`, written in that
    order, `super` being the platform's command key (Command on macOS,
    Super or the Windows key elsewhere), which the W3C calls Meta;
  - a physical key, a place on the keyboard: its W3C code value in snake
    case (`page_down`, `key_w`, `numpad_enter`);
  - a character, what the key types, as the layout makes it: a letter
    written small, with `shift` as a modifier (`shift+g`), and any other
    character with Shift in it (`?`);
  - a modifier key, a modifier tapped on its own (`shift`, `ctrl+shift`).

  The space bar, Enter, Tab, Backspace and Escape are physical keys only
  (`space`, `enter`, `tab`, `backspace`, `escape`), Caps Lock is no
  modifier, and `+` is the plus key (`ctrl++`).
- **Matching** (its §3): two keys are the same exactly when their names
  are, and keys of different kinds never match.
- **Reading** (its §4.1 and §4.4): a host reads a key a program writes
  (`data-keys` and `data-keys-inner`, §10.2; a menu, §10.7) with the
  default reading and the
  command modifier. It takes the modifiers in any order and case, with
  `cmd`, `opt` and `control`; physical keys as W3C code values
  (`PageDown`) and as `esc`, `pgdn`, `up` and the like; and a letter in
  either case, so `G` is `g`, not `shift+g`. It refuses `meta`, which some
  programs use for `super` and others for `alt`. Neither strict reading
  nor shifted capitals applies.
- **`mod`** is the command modifier (its §4.4), the platform's modifier
  for commands: `super` on macOS and `ctrl` elsewhere, unless the user
  sets it otherwise. A host reports which as `mod` (§4), and reads a
  binding with `mod` standing for it, so `mod+c` is `super+c` on macOS and
  `ctrl+c` on Linux. A binding with `mod` and `super` or `ctrl` as well
  is refused, so a keymap reads on every platform or on none. No key
  pressed is named with `mod`.

A host offers a surface that has the keyboard each key at most twice
(§10.2), named as below each time. The surface uses a key that its focused
element uses, `tab` and `shift+tab`, which move focus (but `tab` a field
gives the program, §10.2), and a key it scrolls
with (§5.3), but none after a prefix (§10.5). A press with two names, a
physical key and a character, or a sided modifier key and a modifier key,
is looked up by its physical name first, as myelin key names §3 has it:
the surface uses the press if it uses either name, and where a keymap
binds both, the physical binding wins. A press the surface gives the
program as pressed, by a binding of either name to `program` or `prefix`,
stays the program's when it comes again as bytes, whatever its one name
then is bound to: in a field, `ctrl+key_a=program` sends `ctrl+a` to the
program, though the field selects all with `ctrl+a`, and a `prefix`
binding starts its prefix.
- **As pressed, first.** A host that sees the key the user pressed (a
  terminal emulator, a browser) offers it before the terminal's own
  shortcuts and before the bindings that translate keys, named from the key
  itself: the modifiers held, with the platform's command key (Command on
  macOS, Super or the Windows key elsewhere) as `super`; the physical key;
  and the character it types, when it types one (a browser's `code` and
  `key`, myelin key names §7). It does so for the keys that type no text:
  a key that is only physical (`arrow_left`, `home`, `backspace`,
  `enter`), and a key with `ctrl` or `super`, which has both names
  (`ctrl+key_w` and `ctrl+w`, on a US layout). A modifier tapped on its
  own is named on its release, as its sided key and as a modifier key
  (`shift_left`, `shift`), and goes no further: a key reaches the program
  as bytes, from which a host names no modifier key (below), so a tap
  bound to `program` or `prefix` does nothing. Typing goes only the
  second way, through the platform's input methods. If the surface uses the key, it is the
  surface's, and the terminal does nothing with it, not even a shortcut
  bound to it. A host **MAY** keep keys it reserves for itself, as a
  browser keeps `ctrl+t`.
- **As the program would read it, otherwise.** A key the surface does not
  use goes on as it would with no surface: the terminal's shortcuts take
  the keys they bind, and the rest is what the terminal would send the
  program, the bytes of the keyboard encoding the program has set (legacy,
  xterm's `modifyOtherKeys`, or the kitty keyboard protocol) after the
  terminal's own bindings. The host names it from those bytes, read as
  this table says, with one name: the character the bytes carry, or the
  physical key the table names. Input that is several keys (a binding that
  sends text) is each of them in turn. A host that has only those bytes,
  such as one that runs as a program in a terminal, offers keys this way
  alone.

| input | key |
| --- | --- |
| a printable character: one grapheme cluster, in UTF-8 | that character, as myelin key names writes it: a capital letter is `shift` with its letter (`A` is `shift+a`) |
| `0x20` | `space` |
| `0x00` | `ctrl+space` |
| `0x01`–`0x1a`, but those below | `ctrl+a` … `ctrl+z` |
| `0x08` | `ctrl+h` |
| `0x09`, `0x0d`, `0x1b`, `0x7f` | `tab`, `enter`, `escape`, `backspace` |
| `0x1c`–`0x1f` | `ctrl+\`, `ctrl+]`, `ctrl+^`, `ctrl+_` |
| `ESC` before one of the above | that key, with `alt`: `ESC b` is `alt+b`, `ESC 0x7f` is `alt+backspace` |
| `CSI A`, `B`, `C`, `D`; `SS3 A` … `D` | `arrow_up`, `arrow_down`, `arrow_right`, `arrow_left` |
| `CSI H`, `SS3 H`, `CSI 1 ~`, `CSI 7 ~` | `home` |
| `CSI F`, `SS3 F`, `CSI 4 ~`, `CSI 8 ~` | `end` |
| `CSI 2 ~`, `CSI 3 ~`, `CSI 5 ~`, `CSI 6 ~` | `insert`, `delete`, `page_up`, `page_down` |
| `CSI Z` | `shift+tab` |
| `CSI 1 ; m X`, for each `X` above; `CSI n ; m ~` | the key above, with the modifiers in `m` |
| `CSI 27 ; m ; c ~` (`modifyOtherKeys`) | the key whose code is `c`, with the modifiers in `m` |
| `CSI c [: s [: b]] [; m [: e] [; t]] u`, and the kitty protocol's `CSI 1 ; m : e X` and `CSI n ; m : e ~` | the key whose code is `c`, with the modifiers in `m`; a release (`e` = 3) is no key |

- **Modifiers `m`:** absent, empty or below 2, no modifier. Otherwise
  `m` − 1 is a sum of bits: 1 `shift`, 2 `alt`, 4 `ctrl`, and 8 and 32
  `super` (8 is xterm's Meta and the kitty protocol's Super, 32 the kitty
  protocol's Meta). Other bits (Hyper, Caps Lock, Num Lock) name no
  modifier.
- **Codes `c`:** 9 is `tab`, 13 `enter`, 27 `escape`, 8 and 127
  `backspace`, and 32 `space`. Another code below 57344 is the character
  with that code point, a capital without Shift being its small letter, as
  Caps Lock makes it. Of the kitty protocol's codes from 57344, those of
  its keypad name what a legacy terminal sends for the key: 57399–57408 the
  digits `0` … `9`, 57409–57413 `.`, `/`, `*`, `-` and `+`, 57414 `enter`,
  57415 `=`, and 57417–57426 `arrow_left`, `arrow_right`, `arrow_up`,
  `arrow_down`, `page_up`, `page_down`, `home`, `end`, `insert` and
  `delete`. Its other codes, its modifier keys' among them, are no key: a
  host that reads bytes names no modifier key.
- **A character with Shift:** a letter with Shift is `shift` and the
  letter (`CSI 97 ; 2 u` is `shift+a`). Any other character is the one
  Shift types, without `shift`: the shifted key `s` when given, else the
  text `t` when given. When neither is, it is `shift` and the character
  `c` (`shift+1`). The base layout key `b` names nothing here.
- **`ESC [` and `ESC O`** begin CSI and SS3. Alone, they are `alt+[` and
  `alt+shift+o`.
- **Anything else,** such as a sequence this table does not name, is no key
  a field uses: it reaches the program.

### 10.5 Key sequences

A program reads its key sequences itself, a leader and the keys after it,
or `g g`, with the keymap it uses in its cells, and shows
which keys can follow one with its menu (§10.7). On a surface it needs two
things of the host: the keys after the first, whatever is focused, and a
place to show the menu.

**A prefix.** A key that the keymap binds to `prefix` (§10.2,
*Keymaps*: the focused element's, or with nothing focused the body's)
reaches the program, as one bound to `program` does, and so does
every key after it, whatever the focused element or the scrolling (§5.3)
would do with it: `tab`, `shift+tab` and `escape` too.

```html
<main data-keys-inner="mod+k=prefix">
  <ul id=files tabindex=0 data-keys="g=prefix">…</ul>
</main>
```

Above, `mod+k` with focus anywhere inside `main`, and `g` with the list
focused, hand the program the keys that follow. A leader for the whole
document goes in the `body`'s `data-keys-inner`, which holds with nothing
focused too (§10.2, *Keymaps*).
- **The keys** reach the program as any key the surface does not use
  (§10.2, §10.4): after the terminal's own shortcuts, as terminal input in
  the encoding the program enabled, or as an edit command it takes
  (§10.6).
- **It lasts** until the program sends `a=focus` to the surface, with or
  without `t` (without it, focus stays where it is, §10.1), or `a=blur`;
  until the surface loses the keyboard; or until the user focuses an
  element of it with a press. The program hears of each that is not its
  own command (`blur`, `focus`, §9), so it always knows where its keys
  come from.
- **Nothing waits in the host.** The program keeps the sequence's time, and
  once it ends, by a key, a timeout or Escape, gives the keys back with
  `a=focus`. The keys typed before that are the program's.
- **A multiplexer that relays the surface** needs no word of it: the keys
  the surface uses never reach it, so while the surface has the keyboard it
  gives the pane every key it reads, after its own shortcuts, as it does in
  the cells.

### 10.6 Commands in the cells

A program in the cells reads keys as bytes, and to it an edit shortcut
(§10.2) is a key like any other: `ctrl+c` interrupts, `ctrl+v` quotes the
next key. A program that selects, edits or undoes in its cells, as a text
field does on a surface, takes the edit commands instead:

```
ESC ] 7279 ; a=edit:take=copy,paste,undo,redo[:pace=0|1] ST
```

- **`take`** names the commands, the actions of the edit shortcuts
  (`select-all`, `copy`, `cut`, `paste`, `undo`, `redo`), comma-separated.
  Each `a=edit` replaces what the last took, and one with an empty `take`,
  or none, takes nothing. A host **MUST** ignore a name it does not know.
- **Per screen.** The main screen and the alternate screen each keep their
  own, as the kitty keyboard protocol keeps its flags (§10.3): a
  full-screen program takes its commands after switching to the alternate
  screen, and leaving it drops them. A full reset (RIS) drops both.
- **A key of a command taken,** one of the host's edit shortcuts (`edit`,
  §4), reaches the program as the event `command`, in place of its bytes,
  and so does each of its repeats. Its release sends nothing (§10.3).

  ```
  ESC ] 7279 ; a=ev:e=command ; <base64 msgpack detail> ST
  ```

  The detail is `{"name": str, "key": str}`, with `"times": int` for
  a held key's repeats merged (below): the command, and its key as
  §10.4 names it from the bytes the program would have read for it, one
  name: `ctrl+c`, never `ctrl+key_c`, whichever name of the press the
  shortcut binds. A `paste` also has `"text": str`, the text on the
  clipboard, and none when the clipboard holds no text or the host cannot
  read it.
- **Paced repeats.** An `a=edit` with `pace=1` asks the host to pace a held
  key's repeats by the program's answers, as a paced surface's events are
  (§9.10). While the terminal's stream has a round out, the host holds
  the next repeat and counts on: when the program answers, it sends one
  `command` with `times`, the key presses it stands for, 2 or more, and
  none for one. A program **MUST** do the command `times` times, or what
  that many would do, such as moving a page of lines at once. `pace=0`,
  or an `a=edit` without `pace`, sends each repeat as it comes. Like
  `take`, `pace` belongs to the screen.
- **The program decides** what the command means. It copies what it has
  selected, and with nothing selected takes the command as its key, as a
  text field does (§10.2): `ctrl+c` still interrupts.
- **The terminal's selection comes first.** While the user has text
  selected in the cells, a key of `copy` copies it, as the terminal's own
  copy does, and is not sent. A surface's selection is copied as §11 says.
- **A surface that has the keyboard** is offered the key first (§10.2). A
  key it does not use reaches the program as the command, and so does one
  the keymap gives the program, bound to `program` or `prefix` (§10.2,
  *Keymaps*; §10.5): `ctrl+c=program` on Linux, with `copy` taken,
  sends `copy` with `"key": "ctrl+c"`, which the program with nothing
  selected takes as its key.
- **The terminal's menus,** such as an Edit menu or a context menu, send
  the command they name, with no `key`, where its key would send one. Their
  copy copies the terminal's selection first, as above. A pick from the
  program's own menu (§10.7) is one of them, and is sent whether or not
  the program takes the command it names.
- **In order.** A command reaches the program on its input, among the keys
  typed around it, as every event does (§9): a paste never overtakes what
  was typed before it. The terminal's own paste, by a key that is no edit
  shortcut, still sends the clipboard as it would without hotty, as a
  bracketed paste where the program asked for one.
- **A host that takes `a=edit`** reports its edit shortcuts as `edit`
  (§4). When they change, or `mod` does (§10.4), as when a multiplexer's
  viewer changes to one on another platform, it sends `caps` (§9).

### 10.7 Menus

A program tells the host what it can do now by sending its menu: its
actions, with the keys that reach them where keys do.

```
ESC ] 7279 ; a=menu ; <base64 msgpack menu> ST
```

- **The menu** is one msgpack map (§3.3), `{"label": str, "items":
  [item]}`: what it is for, and its items in the order to show them. Each
  item is `{"key": str, "label": str, "name": str, "enabled": bool,
  "items": [item]}`:
  - `key`, the key that reaches it after its group's, as §10.4 names it,
    `mod` included; none for an item no key reaches;
  - `label`, what it does;
  - `name`, the command a pick sends (below); none for an item only its
    keys reach;
  - `enabled`, whether it does anything now; an item without it is
    disabled;
  - `items`, the items after it, which make it a group; an empty list
    makes none.

  It is a keymap's key sequences, each group the keys that can follow
  the keys before it, with a name for each binding. The top level's
  items are one deep, and items nest at most eight deep: a deeper menu is
  `EINVAL`.
- **It lasts** until the program sends another, or `a=menu` with no body,
  which leaves it none. The main screen and the alternate screen each keep
  their own, as edit commands are kept (§10.6), and a full reset (RIS)
  drops both. A program that ends clears its menu, as it pops the keyboard
  flags it pushed.
- **A pick.** An item that has a name can be picked from a list of the
  menu. A multiplexer **MAY** offer a pane's menu in a palette of its own,
  or give it to whatever drives the pane, such as an agent. A terminal
  **MAY** list the items where it already lists commands of its own, such
  as its command palette, and adds no list for them. Each item is offered
  under its groups' labels, with the keys that reach it if keys do, its
  name where it has no label, and one that is not enabled as disabled,
  which is not sent. A pick sends `command` (§10.6) with the item's name
  and no `key`, as the terminal's own menus send theirs. An item that no
  key reaches is picked only so.

**Showing a level.** While a sequence waits for its next key, or whenever
it wants to say which keys do what, a program shows the level that the
keys typed reach:

```
ESC ] 7279 ; a=menu:show=1 ; <base64 msgpack {"seq": [str]}> ST
```

- **`seq`** is the keys typed so far, as §10.4 names them, `mod` included,
  read against the items' keys as the host reads a binding (§10.4). With
  none, or no body, the level is the menu's top one.
- **The host shows it** over its cells and surfaces, where it likes: the
  items of the group the keys reach that have a key, each its key, read as
  `mod` says (§10.4), and its label, a group's marked as one, and one that
  is not enabled as disabled. It **MAY** show only as many items as fit,
  and **MAY** wait a moment before it shows a level, so that a sequence
  typed quickly shows none. Keys that reach no group show nothing, and
  stay the keys shown: a menu sent later that has the group shows its
  level, and since nothing shown lists a key, any key hides it.
- **Until** the program shows another, or sends `a=menu:show=0`, which
  hides it. Another value of `show` is `EINVAL`. The host also hides it on Escape, on a key the level does not
  list, when the screen changes and on a full reset (RIS), so that a
  program that ends while it waits leaves none behind. The keys still go
  where they would without it. A menu sent while a level shows replaces it
  with the same keys' level of the new menu.

A host that takes menus has the feature `menu` (§4). One that does not
answers `a=menu` with `EINVAL`, as an action it does not take, and a
program shows its menu itself: in its cells, or as a surface at a higher
`z` (§5.2).

## 11. Text

A surface is drawn as pixels, but it is never only pixels: the host holds its
document, and therefore its text.

- **Selecting** in a surface selects the text of its document, as in a
  browser: from a press, by dragging; a word, with a double click; a
  block, with a triple click. A text field selects with its keys too
  (§10.2). Where the platform has a primary selection, as X11 and Wayland
  do, a host **SHOULD** put the text there once it is selected, as
  browsers do.
- **There is one selection,** the terminal's on its cells or a surface's.
  A press anywhere else, on the cells or on another surface, drops a
  surface's, and a press on a surface drops the terminal's. A field that
  keeps the keyboard through the press keeps its own (`keep`, §10.1).
- **Copying** is the `copy` action (§10.2), by the keymap, as cutting and
  pasting are. A focused text field's selection is copied by a key its
  keymap binds to `copy`, and a password field's never is.
- **A selection in a document,** outside a text field, is copied by a key
  that the selection's keymap binds to `copy` (§10.2, *Keymaps*): the
  default keymap; then the `data-keys-inner` of the root and of the body,
  of which it takes `program` and `prefix`; then the `body`'s own
  `data-keys`, of which it takes `copy`, `program`, `prefix` and
  `default`. It reads no other element's keymap, and no `copy` from a
  `data-keys-inner`, so the edit shortcuts a program gives its fields never
  copy a selection: on macOS, `ctrl+c=copy` for the fields leaves `ctrl+c`
  to the program while text is selected. A REPL's `mod+c=program` in the
  body's `data-keys-inner` holds for its fields and its selections alike.
  The host offers the selection each key first, before the surface that
  has the keyboard and the terminal's own shortcuts, whether or not the
  surface has the keyboard. A key its keymap does not bind to `copy`,
  `program` included, goes on as if nothing were selected: under
  `mod+c=program` in the body's `data-keys`, `ctrl+c` on Linux reaches the
  program while text is selected, as its bytes, which interrupt it, or as
  `copy` where it takes that command (§10.6).
- **The terminal's own copy** and paste, from its own keys, its menu or
  a middle press (§9), are the user's whatever the keymaps say. Its copy **SHOULD** copy a
  surface's selection, so that no document makes its text uncopyable, and
  while a text field has the keyboard its paste **SHOULD** type into the
  field as `paste` does, and not reach the program. Its own selection on
  its cells it copies as it would without hotty.
- **`user-select: none`** is the document's to set, as in a browser. A host
  **MUST NOT** start a selection on an element whose `user-select` is
  `none` (its used value, CSS UI 4: the elements inside one with `auto`
  included), or on one that opts in to drags (§9.1). It **SHOULD** leave
  their text out of a selection that crosses them.
- **Wherever the host extracts the screen as text** (scrollback search, "copy
  all", a serialised buffer), it **SHOULD** use for each row a surface covers
  the text of the elements laid out on that row. `data-hotty-text` on an
  element replaces its text there: a chart can say what it shows.
- **The footprint** is the program's choice (`c` and `r`, or `r=auto`), so
  the terminal's grid stays a grid whatever the host draws inside it.

## 12. Security

A surface's markup comes from the program's side of the pty, which may be a
remote machine, or a file someone `cat`s. Hosts treat it as untrusted.

A host **MUST** ensure that:

- **no script runs:** no `<script>`, event-handler attributes, `javascript:`
  URLs, or script inside SVG;
- **nothing is fetched** except `cid:` resources, `data:` URLs, and what the
  network policy allows (§7.2). This covers references from attributes and
  from CSS (`url()`, `@import`, `@font-face`, `image-set()`). Prefetch and
  preconnect hints and nested documents (`<iframe>`, `<object>`, `<embed>`)
  are never fetched;
- **nothing navigates:** links, forms and `<meta http-equiv=refresh>` have no
  effect beyond the events of §9, and a host that opens a link (§9) opens it
  outside the surface. `<base>` only sets the base URL (§7.3);
- **nothing opens a window, dialog or popup;**
- **a surface cannot take the keyboard** from the terminal on its own
  (`autofocus`): only the user or the program gives it the keyboard (§10);
- **a surface cannot draw outside its rectangle**, `position: fixed`
  included;
- **a surface cannot read** the screen, the clipboard, other surfaces, or
  anything about the terminal beyond what §8 gives it. Events carry only the
  program's own ids and what the user entered into the program's own
  surface;
- **a session cannot reach another's resources** (§7.1), by name or by
  content.

**Defence in depth:**
- Two independent layers are recommended: a sanitizer that removes what can
  run, navigate or load before markup reaches a live document, and an engine
  or policy that cannot fetch beyond the network policy even if the
  sanitizer misses something.
- The second layer must hold on its own: a sanitizer working on attributes
  misses requests carried by CSS (`url()`, `@import`, `@font-face`).
- A host built on a web engine inherits the policies of the page that embeds
  it. Its documentation must say what that page has to allow.

## 13. Limits

- A host reports its limits under `limits` (§4) and refuses commands that
  would exceed them with `EQUOTA`. Hidden surfaces (§5.4) count: a program
  that keeps many deletes the ones it needs least.
- A host reports a message-size limit as `limits.message`: the most bytes it
  accepts for one reassembled message, decoded (§3.4). A host that reports
  none enforces none; one with a limit **SHOULD** accept at least 1 MiB. A
  message past the limit is malformed (§3.7), not `EQUOTA`. A resource is
  one message (§7.1), so this limit also caps how large a resource the host
  takes.
- Rendering must not stall the terminal. A host **MAY** abandon a render
  that exceeds its time budget and report `EBUDGET`: pathological CSS such
  as huge blurs, deep nesting, or enormous documents. A multiplexer with no
  terminal to lay a surface out answers `ENOTERM` instead (§5.2): nothing
  took too long, and nothing can yet.

## 14. Degradation

A program **SHOULD** work without a host.
- When detection (§4) finds none it can use, it paints its interface as
  terminal text (until a late answer finds one, §4), and should not send
  hotty commands to a terminal that is not a host.
- The same program can use hotty where it is available and text where it is
  not, with no change to how it runs.

Between the two, a **polyfill** host can serve terminals that show images:
- It sits on the pty between the program and the terminal, and passes every
  byte through except hotty messages.
- It renders surfaces itself and sends them as pixels: kitty graphics
  placements anchored where the cursor was, updated as frames change. A
  window is a placement of part of the image.
- It answers `a=q` on the terminal's behalf.

Because it runs next to the terminal, a program on the far side of SSH needs
no change. Pixels lose what a native host keeps: sharpness under zoom, and
the text of §11.

## 15. Versioning and extensions

- `v` in the capabilities is the protocol version, a string `major.minor`.
  From 1.0 on, a change that breaks existing programs or hosts gets a new
  major version, and additions that old hosts and programs can ignore get a
  new minor version. **Until 1.0, any minor version may break the previous
  one**: versions 0.x are drafts.
- **A program and a host agree on a version** before either reads the
  other (§4): the program's query lists the versions it speaks, and the host
  answers in the highest it speaks too, or with `EVERSION`. With none in
  common, the program falls back (§14). A host or a program **MAY** speak
  several versions.
- **A session is its version's.** A host that speaks several speaks to a
  program in the version it answered in: the events it sends, the fields
  of their details, and the words of `data-on` it reads (§9) are that
  version's, and a word an earlier version did not have is not read in its
  session. What a surface's CSS matches of the device, its media features
  (§8), is the device's in every session.
- **A multiplexer that passes hotty through** answers each pane's program
  in the highest version the program and the terminal both speak, so a
  pane's session can be older than the multiplexer's own with the
  terminal. It passes the terminal's events on as they come: an older
  program ignores the kinds and fields it does not know. It translates
  nothing, but for four things a program would act on:
  - it sends the `pointer` event (§9) only to a program whose session has
    it;
  - for a program whose session is 0.11 or earlier, it names a gesture's
    `rotation` `angle` (§9.8);
  - for a program whose session has no `finger` (§9.1), it drops a drag
    whose `finger` is above 0, so that the program hears one drag at a
    time. Its first finger's drag goes on to its lift, where the older
    version would have ended it at the second finger;
  - it keeps each hop's pacing apart (§9.10): it paces nothing for the
    terminal, and passes `pace`, the events and the answers on, and turns
    each answer's `ack` into the count of what that terminal sent. An
    event of one terminal it merges with another's, or drops, it counts
    for that terminal as read, and a terminal that attaches late starts
    from 0 at the `a=doc` it is sent. Toward its programs it is the
    host: each program's surfaces, and each program's terminal stream,
    have counts of their own, while it asks its terminal for pacing once
    for all of them, and takes what it consumes itself, such as its own
    keys, as read at once. An event it passes to a program whose stream
    or surface is not paced, or whose session is 0.10, counts for the
    terminal as read once passed; one it passes to several programs is
    read once every paced one has read it.
- **A field keeps its type,** from 0.2 on: a version that needs another type
  for it adds a field under a new name, as 0.3's `cellcss` took the place
  of 0.2's `cell`. A reader then never meets a field it knows with a type
  it does not.
- A host **MUST** ignore control keys it does not know. An unknown action or
  delta op is `EINVAL`. A program **MUST** ignore event kinds and fields of
  an event's detail (§9), capability fields and features (§4) it does not
  know.
- `host` and `version` (§4) only name an implementation. A program **MAY**
  use them to avoid a known bug of some of its versions, and falls back as
  if the bug were there when either is absent. What a capability field
  says, a program learns from the field, never from the name.
- **Extensions** by an implementation use a vendor prefix:
  - control keys `x-<vendor>-<name>`;
  - attributes `data-<vendor>-<name>`;
  - custom properties `--<vendor>-<name>`.

  An extension **MUST NOT** be required for a document or program to work on
  another host.
- `--hotty-*`, `data-hotty-*` and unprefixed control keys belong to this
  specification, and so do the unprefixed attributes hotty reads:
  `data-on`, `data-keys`, `data-keys-inner`, `data-steps`, `data-drag`,
  `data-release`, `data-zoom`, `data-wheel`, `data-ink` and
  `data-view-margin`.

## 16. Conformance

A host conforms to hotty version 0.13 when:
- it meets every **MUST** of this document;
- it passes `conformance/vectors.json` (`conformance/README.md`).

The vectors check replies, error codes, every delta op, morph, context
parsing, `a=field` and revisions, resources, drags and their steps, precise drags' points, steps on clicks and presses, presses with Alt, context menus, other buttons and their drags, long presses and the drags they start, a drag per finger, gestures, the wheel, the kind of pointer, `fit`, hover, `move`, pacing (`pace`, `ack` and `a=ready`),
`area`, scrolling and scroll snapping, `reveal`, `scroll` and `view`, motion plans, native cell bindings, local feedback (its holds, release policies, coasts, ink, pan gain, wheel moves and zoom), `hit`, input zones and touch in the
cells, backdrops, focus fixup, prefixes, edit commands, menus, keymaps and the envelope,
and their `keys`, `keymap` and `edit` sections a host's key names (§10.4), keymaps and
actions (§10.2). They inspect documents and events, not pixels. The vectors
marked with a feature (`"passthrough"`, `"hover"`, `"count"`, `"menu"`,
`"backdrop"`, `"feedback"`, `"motion"`, `"cells"`, §4) apply to a host that has it, those marked `"commands"` to
a host with a terminal that takes edit commands (§10.6), those marked
`"mouse"` to a host with a terminal that reports the mouse (§9.6), and
those marked `"middle-paste"` to a host whose terminal's middle press
pastes (§9), those marked `"menu-key"` to a host that reports the menu
key (§9), those marked `"control-click"` to a host on a platform where
Control with the primary button is a context click (§9), those marked
`"pinch"` to a host whose platform reports a touchpad's pinch (§9.8), and
`"pinch-pan"` where it also says how the fingers move, and those marked `"paste-field"` to a host whose terminal's
paste reaches the text field that has the keyboard (§11).

To be tested, a host exposes a way to *inspect* an element, reporting:
- its tag;
- its attributes with the program's values (§7);
- its text;
- its child elements as `[tag, id, text]`.

It also lets a test move a mouse's pointer to the centre of an element, or
of a cell of a surface, press and release its primary button there, or press and
release its secondary button and its other buttons (the middle, back and forward), with modifier keys held, turn its wheel there, by pixels or by
a notched wheel's lines, take the pointer out of the
terminal's window, and press keys where the keyboard is. A host that takes
touch also lets a test touch a cell of a surface, or of the screen, with
one finger or several, each on its own, move each, hold one where it is
until the host takes it as a long press, and lift each, and tells it
whether a touch went on to the terminal as a scroll. One whose platform
reports a touchpad's pinch lets a test pinch and turn it where the
pointer is, and move its fingers where the platform would say so. One whose terminal reports the mouse also tells
the test what the terminal reported of the mouse's primary button for a
touch in the cells (§9.6), and of the mouse's buttons for each press and
release. A host
with `passthrough` or `backdrop` also tells the test whether each of those
reached the surface or passed through it, and whether a wheel or a key went
on to the terminal. A host with `menu` also tells a test the level of the
program's menu it shows, and lets it pick an item by its name. A host
with `feedback` also tells a test the custom properties and the
attributes it sets on an element (§9.11), and whether it draws a stroke
of ink on it, once what it shows has come to rest if the test asks; and
lets a test let go of a drag while the pointer moves, or after holding
it still.

A host lets a test keep its window of rounds (§9.10) at one, so that what
a paced surface holds does not depend on its estimate.

This is a test interface, not part of the wire protocol.

A library that speaks hotty for programs, an SDK, conforms when it meets
[SDK.md](SDK.md) and passes the vectors' SDK sections: `build`, `encode`,
`decode`, `scan`, `detect`, `keys` and `keymap`, and `edit` where it edits
fields (SDK.md §4.6), and `pace`, the `ack` it keeps (SDK.md).

A multiplexer that is a host itself (§2) conforms as a host. One that
passes hotty through conforms when it does what this document says of
one (§2, §3.6, §4, §5.2 to §5.4, §5.6, §7.1, §9's `pointer`, §9.6, §9.7, §10.5 to
§10.7, §13, and §15's multiplexer).
The vectors do not test it.

---

## Appendix A. Examples

Detection (payload shortened):

```
program → ESC ] 7279 ; a=q:n=1:v=0.13 ST  CSI c
host    → ESC ] 7279 ; a=ok:n=1:re=q ; haF2pDAuMTOnY2VsbGNz… ST  CSI ? 62 ; 22 c
```

A card placed below the prompt, asking for the rows it took, then a delta
and an event:

```
program → ESC ] 7279 ; a=doc:s=card ; PGJ1dHRvbiBpZD1nbz5HbzwvYnV0dG9uPg== ST
          (<button id=go>Go</button>; no reply, as nothing went wrong)
program → ESC ] 7279 ; a=place:s=card:c=40:r=auto:n=2 ST
host    → ESC ] 7279 ; a=ok:n=2:s=card:re=place:c=40:r=2 ST
program → ESC ] 7279 ; a=delta:s=card:q=2 ; gaNvcHORg6JvcKR0ZXh0oXSiZ2+hdqVTdGFydA== ST
          ({"ops": [{"op": "text", "t": "go", "v": "Start"}]}: the button
           now reads "Start")
host    → ESC ] 7279 ; a=ev:s=card:e=click:t=go ; gaRhcmVhhKFjAKFyAKF3BKFoAQ== ST
          ({"area": {"c": 0, "r": 0, "w": 4, "h": 1}}: the user clicked it)
```

A page that asks for images from its own site, on a host whose policy grants
that origin (`"net": {"img-src": ["https://example.com"]}` in its
capabilities):

```
program → ESC ] 7279 ; a=doc:s=post ; … ST
          (<base href="https://example.com/blog/">
           <meta name="hotty-network" content="img-src https://example.com">
           <img src="cover.png"> <a href="../about">About</a>)
          (the host fetches https://example.com/blog/cover.png)
host    → ESC ] 7279 ; a=ev:s=post:e=click ; g6RhcmVhhKFjDKFyA6F3BaFoAaRocmVmqC4uL2Fib3V0o3VybLlodHRwczovL2V4YW1wbGUuY29tL2Fib3V0 ST
          ({"area": …, "href": "../about", "url": "https://example.com/about"}:
           the user clicked the link, and the program decides where it goes)
```

Values that change every frame, cheaply, in one delta that the host
applies as one:

```
program → ESC ] 7279 ; a=delta:s=dash:q=2 ; gaNvcHOShKJvcKN2YXKhdKNjcHWha6FwoXaiNDKDom9wpHRleHShdKVjbG9ja6F2qDEyOjAwOjAx ST
          ({"ops": [{"op": "var", "t": "cpu", "k": "p", "v": "42"},
                    {"op": "text", "t": "clock", "v": "12:00:01"}]}:
           --p: 42 on cpu, and the clock reads 12:00:01)
```

A field that completes what the user types, `<input id=q data-on=input>`,
focused, when the user presses a key the program takes for completion:

```
host    → ESC ] 7279 ; a=ev:s=find:e=input:t=q ; gqV2YWx1ZaJzcqNyZXYC ST
          ({"value": "sr", "rev": 2}: the user typed "sr")
program → ESC ] 7279 ; a=field:s=find:t=q ; hKNyZXYCpGZyb20AonRvAqR0ZXh0pHNyYy8= ST
          ({"rev": 2, "from": 0, "to": 2, "text": "src/"}: the field reads
           "src/", and the caret is at its end)
```

Had the user typed another character first, the host would have changed
nothing and answered `ESTALE` with `3`, and the program would complete from
the `input` it hears next.

A multiplexer that cards its panes, on a host whose `features` list
`backdrop`: one surface the size of the screen, its canvas and a card for
each pane, placed at the top left as a backdrop, under the panes' cells:

```
program → ESC 7  ESC [ 1 ; 1 H  ESC ] 7279 ; a=place:s=canvas:c=80:r=24:b=1:C=1 ST  ESC 8
          (each pane's text stays in the cells, on the default background,
           so its card shows under it; a pane that moves, splits or takes
           the focus is a delta to the canvas)
```

## Appendix B. Rationale

- **Why an OSC.** Terminals parse OSC sequences and ignore the ones they do
  not know, which makes probing safe. An APC or DCS would serve as well on
  the wire, but more of the software between a program and a terminal drops
  or mangles them.
- **Why `:` between keys**, not `;`: some terminals limit the number of
  `;`-separated OSC fields.
- **Why base64 always.**
  - Many terminals drop C0 bytes inside an OSC, so a `<pre>` would lose its
    newlines.
  - Raw bytes are at the mercy of every parser on the way.
  - zlib on markup more than pays for base64's third.
- **Why 4096-byte chunks:** some terminals ignore longer strings, and some
  multiplexers discard a string that takes too long to arrive.
- **Why values are ASCII.** A byte of UTF-8 may be 0x9C, which a parser that
  reads 8-bit controls takes for ST, and ends the sequence there. Neovim's
  input parser is one. An id cut to `_` is a smaller loss than an event cut
  in two.
- **Why msgpack, inside the base64.** A host's bodies were JSON until 0.2.
  - JSON has one kind of number, so a count of cells written `2.0` had to
    be read as `2`, and every SDK carried that rule. msgpack keeps ints
    and floats apart, and has a type for time.
  - Where a language has a codec generated from types (Go's msgp, Rust's
    serde), it reads a body, and no one writes a reader by hand. Where it
    has none, a decoder is under 200 lines.
  - Its maps are keyed by name, as JSON's are, so a version adds a field
    that an older reader ignores (§15).
  - It stays inside the base64, since its bytes include ST and BEL.
  - A document stays text, as it is HTML. A delta is msgpack since 0.3,
    since its ops are fields, and a menu is.
- **Why hosts do not compress.** Replies and events are small, and zlib
  would be a second dependency a program needs only to read them.
  Programs keep it for what they send, where documents are large.
- **Why ids and deltas.**
  - Addressing by id keeps a delta's effect predictable, and makes an update
    cost what it changes.
  - `morph` without a target also serves programs that redraw their whole
    tree (immediate mode) while keeping what the user was doing.
  - **One delta, many ops.** Until 0.3 each op was a message of its own,
    with an envelope and a control: 49 bytes to set `--p: 42`, and 755 for
    a frame of fifteen small changes, which zlib could not shrink, since it
    sees one message at a time. As one list they are 184. A frame's changes
    to a surface are one unit, so the host never shows half of them, with
    no synchronized output around them. And a target is a string in a
    body, so an id outside ASCII is addressed as it is.
  - **Ops are maps keyed by name,** as every body is: a later version adds
    a key an older host ignores. Positional arrays would save a dozen bytes
    an op, which zlib mostly saves anyway.
- **Why no script:** it keeps the sandbox small enough to defend, and the
  program in charge.
- **Why `fit` tells, and the host does not resize.** A document's height can
  change after its placement is answered: an image arrives, a font loads, a
  stylesheet is replaced. A host that grew the placement on its own would
  cover the cells below it, which are the program's (§11). `fit` tells the
  program the rows the content needs now; the program decides where they
  come from. It is opt-in so a program that never sizes by content hears
  nothing new.
- **Why a zoom keeps the layout.** A zoom is the user's, for the moment:
  the terminal's text grows, and a surface over it should grow with it,
  as a kitty image placed over cells does, but drawn again so it stays
  sharp. Growing the CSS cell instead would grow only what is sized in
  cells or rem, and leave images, borders and gaps at their old size in
  a bigger box. It would also lay the document out again, send `fit` and
  `caps`, and make a cell size the program read stale. Viewers of one
  pane in a multiplexer, each at its own zoom, would each lay it out
  differently. A browser zooms a page in a frame the same way: the frame
  keeps its size in CSS pixels, and its document its layout. A new font
  is different: the cell changes in CSS pixels, and the document is laid
  out for it.
  - **The cell in CSS pixels.** Until 0.3 the capabilities gave the cell in
    device pixels, beside `scale`, so a new font sent `resize` to every
    surface and the program asked again for the cell, while a zoom changed
    `scale` and told nothing, leaving a program that drew device pixels
    from it wrong. The cell in CSS pixels changes only with the font, and
    `caps` says so once. What needs a device pixel, a hairline or a box
    snapped to the screen's pixels, is the document's, and `--hotty-px`
    gives it there, right after every zoom.
- **Why the host grants and the document asks.** Markup can come from
  anywhere, a file someone `cat`s included, and every fetch tells a server
  who looked and where. So only the host (its user, or the page that embeds
  it) can allow the network. A document names what it needs, can only get
  less than the host allows, and fetches nothing unless it asks.
- **Why a link click is an event.** The program is the application: a click
  may mean another page in the program, not a URL to load. Hosts still give
  links the gestures users expect of links, the way terminals open OSC 8
  hyperlinks.
- **Why synchronized output for transactions:** it is the terminal's
  existing mechanism for showing a batch of output at once, and programs use
  it for flicker-free text.
- **Why windows:** full-screen programs scroll content that holds surfaces:
  a transcript, a document. Without a window, a surface at the edge of the
  scrolling region can only disappear or cover the program's frame. With
  one, the program shows the part in view, as a kitty placement shows part
  of an image, and the document is not laid out again as it scrolls.
- **Why detach.** Events arrive on whatever reads the terminal's input, and
  a host cannot tell when the program that drew a surface has gone: after it
  exits, a shell would read them as typed text. Only the program knows when
  it is done with a surface, and printing a document is the common case,
  hence `d=1`. A program that crashes cannot detach. What ran it can, if it
  knows the surfaces' names, and a multiplexer deletes those of the
  program a pane runs when it ends (§5.4); otherwise they keep reporting
  until they are deleted or leave the scrollback, as a crashed program can
  leave mouse reporting on.
- **Why a late answer.** A multiplexer can run a pane with no terminal
  attached: restored after a reboot, or started from a script. Detection
  then finds no host, and a program that settled on text at its start
  would stay text after a terminal that is a host attaches. The late
  answer is asked for, so a program that expects no reply after its fence
  never gets one, and it comes once, so it is not a stream of changes.
  Terminals report what changes later in the same way, such as the colour
  scheme (mode 2031) and the window's size (mode 2048): the program asks,
  and hears when there is something to say.
- **Why the query names versions.** Until 1.0 a version may change how
  bodies are read, as 0.2 did (§3.3), and a program that took a reply in a
  version it does not speak for a host would read nothing right. The
  capabilities alone cannot tell it, since a program may not be able to
  read them. The host, which reads the query whatever its version, decides,
  and an error is the one answer every version takes as no host.
- **Why `press`.** A program that shows several surfaces moves its own
  selection to the one the user goes to: a dashboard selects the card
  pressed, and a multiplexer that draws its panes and tools as surfaces
  focuses the one pressed, as it does for a press on cells through mouse
  reporting. A surface takes every press, and `focus` and `click` cover only
  what takes focus or has a handler, so a press on text or empty space
  told the program nothing. `data-on~=click` on a document's root would
  cover the program's own documents, but only on the release, and not a
  multiplexer relaying another program's documents, which it would have to
  rewrite.
  - **Asked for, not always sent**, because events reach whatever reads the
    input: a document printed by a program that exits without detaching
    (§5.5) would otherwise type an event into the shell on every click on
    its text. The programs that ask are those that read events.
  - **On the surface, until the program says otherwise,** so a program
    that places its surfaces every frame, as a multiplexer does, sends
    each once, and never loses them the one time it forgets. Until 0.3
    they belonged to the placement, and every placement had to repeat
    them. A multiplexer asks for every surface it relays, and passes a
    `press` on only to a program that asked for it.
  - **First**, as a browser's `pointerdown` comes before the focus moves: a
    program hears where the user went before it hears what that did.
- **Why drags.** A spreadsheet selects a range by dragging across it, and
  fills by dragging its handle. Clicks cannot stand in for either. The
  terminal's mouse reporting can, but it does not reach over a surface,
  where the pointer is the surface's.
  - **Opted in, element by element,** because elsewhere a mouse's drag
    selects text, which the reader of a document expects of it.
  - **Elements, not pixels.** An event for each element crossed is a few
    for each cell of a grid, which a round trip over SSH can carry; one for
    every move would not be.
  - **The cell in the detail** says what elements cannot: where the
    pointer is past the surface's edge, which a program that scrolls during
    a drag needs. Cells are the one unit that the program and every host
    share (§5.3). They are counted from the surface, not the screen, so a
    multiplexer relaying a surface passes its events on unchanged.
  - **The pointer is held,** as a browser's `setPointerCapture` holds it,
    so a drag that leaves the window still ends, and the program hears
    where.
  - **Steps say where in an element.** A slider, a splitter or a scrubber
    needs the pointer's place along one element, finer than a cell, and
    still after the pointer has left it, as a browser's range input keeps
    following. A cell cannot say it: the program does not know where the
    element is, since the layout is the host's. Pixels would cost an event
    for every move, so the program names the steps it can use instead. It
    hears one event for each, and the step is already the slider's value.
    They are measured against the element the drag started on, as
    `offsetX` is against the element that captured the pointer, and
    clamped, as a range input's value is.
  - **Touch only where an element opts out of panning,** because a touch
    drag scrolls (below): a surface that took every touch drag would trap
    the finger. `touch-action` is the web's switch for it, which maps,
    sliders and canvases already use, so the trap is per element and only
    over its area, and a swipe the element still allows scrolls. A tap is
    still a click.
  - **A long press where the element is all of a row.** A list whose rows
    are dragged has no way a finger may swipe without dragging one, if
    its rows opt out of panning, and no way to drag one, if they do not.
    `data-drag="hold"` is what touch platforms do there: the finger that
    moves scrolls, and the one that rests picks the row up. It takes the
    long press from the row's context menu, since one hold cannot mean
    both, and a mouse loses nothing by it.
  - **No text selection,** because one gesture cannot select both text and
    cells.
  - **In a browser's order:** the press is reported before the focus moves,
    as `pointerdown` comes before it, and the release before the click, as
    `pointerup` does. A browser clicks only where a press and its release
    meet, so a drag that ends elsewhere is no click.
  - **Not HTML's drag and drop** (`draggable`, `DataTransfer`). It moves
    data between pages and applications, through script, which a surface
    does not have. The program already holds the data.
- **Why a `hit` query.** A program can't tell which of its elements is at
  a cell, since the host lays the document out. During a drag of its own,
  such as a pane a multiplexer carries in its cells, the pointer is the
  terminal's, and the surface beneath hears nothing (§9.1).
  - **What a host already resolves.** Every host finds a drag's `t` for
    its own pointer, so `hit` asks for that, at a cell the program names.
    It is one round trip each time the pointer enters another cell, and a
    layout that changes between the query and its answer gives a `t` the
    program can drop until the next cell.
  - **Not an outside drag.** A command that told the host a drag of the
    program's was over the surface would have it send `drag` and
    `dragend` with drop targets and their styles, at the cost of a second
    drag beside pointer capture in every host. `hit` leaves room for it.
  - **Not geometry events.** Reporting the boxes of every drop target
    would put a layout on the wire, and bytes on every relayout.
- **Why hover is reported.** A multiplexer draws its own controls in cells
  next to the surfaces it relays, and lights them while the pointer is over
  them, from mouse reporting. When the pointer goes from such a control
  straight onto a surface, mouse reporting stops, and the control stays lit.
  A program that shows hints of its own for what is under the pointer, in
  a box that may reach past the surface, needs to know what that is.
  `:hover` alone can do neither.
  - **Asked for**, like `press` and for the same reason: events reach
    whatever reads the input. A multiplexer asks for the surfaces it
    relays, and passes `hover` on only to a program whose own placement
    asked.
  - **Elements, not moves,** as for drags: an event for each element
    crossed, which a round trip over SSH can carry. The id is the
    program's handle; the program wrote the document, and knows what its
    elements mean without being told their attributes.
  - **Out is said,** not left to the next event: going onto the cells, a
    program with mouse reporting hears motion there, but going onto
    another program's surface, or out of the terminal, it hears nothing.
  - **Not while a button is held,** because the gesture has the pointer
    (§9.1), and a drag already reports what it crosses.
  - **`v`,** because `h` is the window's rows.
- **Why a press with Alt passes a surface.** A surface takes every press
  in its window (§5.3), so a program could not start a gesture of its own
  over one. A multiplexer that draws its panes and tools as surfaces moves
  them with Alt and a drag, as a window manager moves windows, and a pane
  or a tool is mostly surface. Terminals already pass a layer this way:
  Shift takes a press past a program's mouse reporting, to the terminal's
  selection. Alt takes it past a surface, to the program.
  - **Alt,** because the other keys are taken. Ctrl, or Cmd on macOS, is
    the hyperlink gesture (§9). Shift is the terminal's way past mouse
    reporting, and Super is often the window manager's. A browser does
    little with an Alt-click (some save a link), and a surface has no
    downloads.
  - **As on the cells,** so the program hears it as it hears every other
    press: a report at a cell, with Alt set, then the moves and the
    release. A program that reads no mouse loses nothing a surface would
    have told it.
  - **No `press`,** whatever `p` asked for: the press is not the surface's,
    and the program hears it already, through its mouse reporting. Hearing
    it twice, it would act on it twice, such as focusing a pane and then
    moving it.
  - **The press decides,** because a gesture has one owner from its press
    to its release, as a drag holds the pointer (§9.1). A gesture that
    changed hands when a key did would leave each side half of it.
  - **Option on macOS,** because it is the key a Mac user holds for Alt.
    Ghostty reports it as Alt to mouse reporting whatever
    `macos-option-as-alt` says. That setting chooses what Option types,
    and a press types nothing.
- **Why the DOM's names.** Each event that has a DOM event's name means
  what that one means, so a program's author who knows the web reads a
  handler right: `click` is activation, from any device or a key;
  `contextmenu` is the gesture for a context menu, whatever made it;
  `auxclick` is a click of another button; `dragstart`, `drag` and
  `dragend` are a drag's start, its moves and its end; `focus`, `blur`,
  `input`, `change` and `submit` are a form's. `press` has no DOM name: it
  is a `pointerdown` of the primary button alone (below, *The terminal
  keeps the rest*). The physical button and the menu's gesture are apart,
  as in the DOM: `rightbutton` takes the secondary button as a button,
  and an element that has it gets no menu from that button, as a page
  that cancels the DOM's `contextmenu` gets none (below).
  - **Where hotty differs from the DOM,** each for a reason given here:
    - `rightbutton` takes the secondary button before any `contextmenu`:
      the element hears no `contextmenu` from it, where the DOM sends one
      for the page to cancel, and without `rightbutton` there is no
      `auxclick` 2, where the DOM sends one beside the menu;
    - one button at a time (*Why other buttons*), where the DOM reports a
      second button as a `pointermove`;
    - Control-click on macOS is a `contextmenu` without `ctrl`, and no
      `press` or `click`, where browsers send `pointerdown`, a
      `contextmenu` with `ctrlKey` and `button` 0, and in Safari a `click`
      (*Why `contextmenu`*);
    - on Windows the `contextmenu` is the press's element's, not the
      release's (*Why `contextmenu`*);
    - an `auxclick` has no `count`, where the DOM's `detail` counts;
    - nested elements with `aux`: the nearest at the press must be the
      nearest at the release, where the DOM's `auxclick` goes to the
      press's and the release's common ancestor;
    - a touch's `press` comes at a tap's lift (§9.1), where `pointerdown`
      comes at contact, as it has since 0.1.
- **Why `contextmenu`.** A file list or a list of notifications has a menu
  for the row under the pointer, and a native application opens it from
  the secondary button, a long press or a key. A surface took only the
  primary button, and a secondary press over it was the terminal's, so a
  program could not offer a row its own menu.
  - **The DOM's event,** not a press with a button. 0.7 made it a `press`
    with `button` 2, but the gesture is not always a button: Control on
    macOS, a long touch, a pen's barrel and a key make it as well, and the
    DOM names it by its use for that reason. Its detail is 0.7's without
    the button, which said nothing a program used. This breaks the
    programs of 0.7 and 0.8, which is allowed below 1.0 (§15); a 0.9 host
    that spoke 0.8 as well kept 0.8's press in a session of it.
  - **`contextmenu` in `data-on`, not `secondary`.** Each word that asks
    for one event is that event's name, as `click`, `input`, `caret` and
    `view` are, so the word and its handler read alike, and a program that
    moves to 0.9 changes both together. A document meant for an 0.8
    session as well carried both words, each version reading its own.
    `aux` keeps its name: it names buttons, not an event,
    and with `drag` it brings their drags too.
  - **`rightbutton`, a word of its own,** because a program may want the
    secondary button for itself, and taking it is a separate act. In the
    DOM, a listener of `auxclick` takes no menu: only `preventDefault` on
    `contextmenu` does. A word for the other buttons that took the
    secondary button too would take the terminal's menu from every
    element that wants a middle click: a tab that closes on one, and
    writes `aux contextmenu` to open its own menu on the secondary
    button, would hear that menu as an `auxclick` at the release, the
    wrong time on Linux and macOS. So `aux` is the middle, back, forward
    and later buttons, and `rightbutton` the secondary as a plain button,
    whose presence is the `preventDefault`. A 3D view writes `aux
    rightbutton drag`, orbits on a secondary drag, and opens its own menu
    on an `auxclick` with `button` 2. It keeps `contextmenu` for the
    gestures that are not that button, so a long press, a pen's barrel,
    Control-click and the menu key still open its menu.
  - **The nearer element decides** between `rightbutton` and
    `contextmenu`, as it does for `click`, drags and `aux`: a row's menu
    inside a canvas that takes the button keeps its menu, and a canvas
    inside a list that has menus keeps its button.
  - **The physical button,** which is the left one on a mouse set for the
    left hand; the name follows the common case, as the DOM's numbers do.
  - **When the platform says,** on the press or on the release, because a
    user's hand knows its platform's menus, and a browser on each sends
    the DOM's event when its own menus open.
  - **An opt-in,** because a context menu gesture over an element that did
    not ask is the terminal's, as it always was, and its menu, with copy
    and paste, keeps working over every document. It is a subscription of
    its own, as `click`'s is: an element that wants a menu says so, and a
    `p` for every press would not.
  - **Shift and Alt,** so that the terminal's menu is always within
    reach, as Firefox's is over a page that takes the menu, and as Shift
    already takes a press past a program's mouse reporting. Alt passes it
    to the program, as it does the primary button (§9.2).
  - **The cell,** `c` and `r`, because a menu opens at the pointer. A
    primary press has no such use, and the commonest event stays small.
  - **The program draws the menu,** as a surface of its own at a higher
    `z` (§5.2), placed at the cell or under the element's `area`, as a
    program draws a select's list where a host shows none (§10.2). It has
    the keyboard (§10.1), so its arrows, Enter and Escape are its own, and
    a click elsewhere gives the keyboard back and closes it with `blur`. It
    works on every host and in the cells with one code path, looks like
    the program's other menus, and takes rows a native menu cannot. A host
    that draws a menu from the program's items (§10.7) is a later feature,
    if this is not native enough.
  - **The key, where a host sees it.** `shift+f10` and `context_menu`
    reach the program while a surface has the keyboard, and `focus` names
    the element (§10.1), so a program that binds them works in the cells,
    on every host, and on one that reports the key. A host may report it
    as `contextmenu`, as a browser does, but only where the element asked
    and the key would have been ordinary input, so it takes the key from
    no program that bound it. It is optional because not every host can
    tell the key from the input it passes on.
  - **On macOS, Control** with the primary button is a context click, as
    AppKit makes it. `ctrl` is left out of its `mods`, though browsers
    keep `ctrlKey`, so that a context click's `contextmenu` and the
    secondary button's read alike, and a program needs no check of the platform. It is no `press`
    or `click`, since it is the menu's gesture and not the primary
    button's, and a press the program heard would select what the menu
    is for twice.
  - **The press decides, on Windows too.** The menu is for what the user
    pressed on, as on the other platforms, and the pointer is held from
    the press, as for every gesture a surface takes (§9.4).
  - **Held to the release,** so a menu opened at the press cannot be
    pressed, dragged to an item and released on it, as native menus on
    Linux and macOS allow: the release goes nowhere. A program's menu
    takes the click that follows.
  - **No focus.** The program opens its menu, and focus moving under it
    would send a `blur` and a `focus` it did not ask for.
  - **No feature.** It is part of 0.9, as its press was part of 0.7: a
    feature would only say what the version says.
- **Why other buttons, by number.** A browser closes a tab on a middle
  click, a mouse's back and forward buttons go back and forward through a
  history, and a canvas, a map or a node editor pans on a middle drag. A
  surface took only the primary and the secondary buttons, so a program
  could offer none of these: a middle press over a surface was the
  terminal's.
  - **One word for every button,** not one for each. The context menu has
    an event for its use, because several devices make it: a mouse, a
    pen, Control on macOS, a long touch, a key. No other button is made by
    more than one. The middle button has no touch or pen form. What a
    platform makes one of, such as Linux's three-finger tap on a touchpad,
    is one as far as a program can tell. Back's and forward's other forms,
    a touchpad's swipes, are scrolls here (§9). A word for each button
    would also need a new version for each. So `aux` takes them all but
    the secondary, which has its own word (above), `button` says which as the DOM numbers them, and a later button needs
    nothing new: a program ignores one it does not use.
  - **One event, at the release.** These buttons act on their release: a
    browser closes a tab when the middle button comes up over it, so a
    user who moves off first cancels. A press event as well would be a
    second event for one gesture, and on an element that drags it would
    come before anyone knew whether the gesture was a click or a drag. So
    the release is the `auxclick`, or the slop the `dragstart`, and the
    press says nothing.
  - **Drags with them,** for a middle drag that pans. The element asks
    with both words, `drag` and `aux`, so neither brings the other's
    gestures alone. The slop decides, because these buttons both click and
    drag, as a touch both taps and drags. `button` is in `dragstart` only:
    the rest belong to the gesture it began. A drag ends in no `auxclick`,
    even where it began: a pan that comes back is not a middle click, and
    a tab panned over must not close.
  - **`auxclick`, not `click`.** `click` is activation, which a key makes
    too, and every handler of it would have to check the button: the trap
    the DOM added `auxclick` to avoid. Its detail is a click's, with the
    button and the cell. As the DOM's, it comes for the secondary button
    too, where an element with `rightbutton` takes it (above).
  - **One button at a time,** and no `buttons` field. hotty has no gesture
    of two buttons. A button pressed by chance during a drag should neither
    end the drag nor reach the program. A field can be added if chords are
    ever wanted.
  - **The terminal keeps the rest.** A middle press nobody asked for
    pastes, as it always has over the cells (the primary selection on
    Linux), into the field with the keyboard if one has it (§11). So
    `press` is the primary button's alone, though the DOM's `pointerdown`
    comes for every button: a surface with `p=1` that heard every button
    would either take the middle press from the terminal, so that it no
    longer pasted over the surface, or hear a press the terminal also
    acted on. A text field pastes as a browser's does, and an `aux` around
    it leaves it that: a tab's rename field pastes, and does not close the
    tab.
  - **Shift for every button but the primary,** as for the context menu:
    one rule, though Shift with back or forward does little in a terminal.
  - **A host reports only what it can take whole.** A browser cancels the
    back button's navigation only in some engines. An `auxclick` the
    program heard while the page went back would be worse than none.
  - **Room for touch and pens:** `button` means the same on every device,
    as in Pointer Events. A touch makes only the primary, its long press
    being a `contextmenu`; a pen makes the primary, its barrel makes a
    `contextmenu`, and its eraser would be 5. `pointer` names the device
    beside it, with no change to it.
- **Why the kind of pointer, and no capability.** A program on a phone
  should show touch hints ("hold for options") and big rows, and one on a
  laptop with a touchscreen should follow what the user just used. A
  capability would say what the terminal was when the program asked, but a
  pane moves: a multiplexer sends it to a phone and back to the desk with
  no relaunch, and both may show it at once. So nothing is a capability.
  - **The look follows the device that draws.** The media features are
    the drawing host's, as a browser's are its own, so a pane on the phone
    has the phone's from its first frame there, and one shown on two
    devices has each device's. A program that only styles its surfaces
    needs nothing more, and hears nothing.
  - **What the program hears follows the input.** `pointer` on the events
    that a press, a touch or a wheel makes says what made each, by the
    DOM's names, as `button` took the DOM's numbers. The `pointer` event
    serves a program that draws in its cells, whose mouse reports carry
    no kind, and one that changes its look before any element asks. It
    counts presses, touches and scrolls, never moves alone, because some
    platforms make mouse moves of touches, which would flip it back at
    once.
  - **A touchpad is a mouse,** as in the DOM. A program that must tell
    them apart has `precise` and `fingers`, and no touch before them.
- **Why not every finger.** The browser's model, every touch point on
  every move (Touch Events, or one Pointer Events stream per finger), is
  the most general, but every move would be a message over the TTY, and
  every program would grow its own gesture engine on the far side of an
  SSH link, a round trip for each move. A drag per finger and a gesture
  cover what programs ask for: two thumbs at once, two faders, a pinch, a
  turn, one finger that draws while two pan. A single finger's every point
  is there already: a drag of an element with `data-steps` sends an event
  for each step, so a canvas with `data-steps="1000 1000"` reads a stroke.
  - **`finger` is a small number,** the lowest free, as a program would
    number its own: a mixer indexes its faders by it, and no number
    grows for the life of the session.
  - **Each finger on its own,** where 0.9 ended a drag at the second
    finger, because a game's two thumbs and a mixer's two faders are two
    drags. A finger beside one that drags never pans, because a page
    scrolling under a held fader moves the fader's target from under it.
  - **A tap among fingers is the host's to make,** because a browser makes
    no click of one, and the fire button under the other thumb must still
    fire.
- **Why a gesture is a few numbers.** A pinch, a turn and a two-finger
  pan are one transform of the fingers, and a program takes from it what
  it needs: a chart its scale about the centre, a photo its rotation, a board
  the moving centre. The values are Safari's `GestureEvent`'s, which a
  trackpad gives too, so a touchpad's pinch is the same gesture. At most
  one a frame, as hover and `fit` are: the program answers with a delta,
  and a transform at each frame is all it draws.
  - **The gesture takes over,** because a second finger on a map or a
    whiteboard means the user has stopped panning or drawing with the
    first. The drag it ends says so with `cut`.
  - **The centre where both touched,** in `gesturestart`, as `dragstart`
    has where the press was: where the fingers were when the slop passed
    depends on each host's slop.
  - **A touchpad's centre moves** where the platform says so, since a
    two-finger scroll comes axis-locked from libinput, and a pinch is then
    the only free pan a Linux touchpad has.
- **Why `cut`.** A `dragend` that a gesture, a hide or a new document
  ends looks like one released off every element: both have no `t`. A
  whiteboard that drops a stroke a pinch cut short, and keeps one the user
  let go of off the board, would have to hold every such `dragend` for a
  frame to see whether a `gesturestart` follows. `cut` says it at once.
- **Why a tie drags where no pan is allowed.** A move as far across as
  down counted as a pan, and under `touch-action: none` a pan does
  nothing: about one stroke in a dozen on a whiteboard did nothing at all.
  Where the value allows a pan along an axis, the tie still pans, as
  before.
- **Why `wheel`, and `precise`.** A canvas that pans and zooms needs the
  wheel in pixels over it, which a program that does not scroll never had:
  only the terminal's wheel, a cell at a time, with no element. The
  element asks, as for every other event, and everywhere else the wheel
  scrolls as it did. Ctrl with the wheel is the element's too, because a
  browser reports a touchpad's pinch to a page that way, and an element
  that asked for the wheel is a canvas that zooms. `precise` lets a canvas
  zoom on a wheel's notches and pan on a touchpad's two fingers, as
  drawing programs do; the host knows it, or guesses as pages do.
- **Why the program paces, by answering.** Before 0.11 a drag sent an
  event for each step crossed, a wheel and a gesture one a frame: the
  host's rate, whatever the program could take. A program slower than
  that, or one far off over SSH, read a queue, and the screen trailed the
  hand by seconds once the queue grew (measured on a whiteboard on a 5k
  shapes board: a slow program's stroke trailed by 5 s, paced by 0.1 s).
  A rate the program names, such as `data-rate="30"`, is simpler, but it
  does not follow a render that slows or a link that does, and those are
  where the lag comes from. An answer does, as TCP's acknowledgements
  pace a sender to the slower of the link and the reader. Pacing is asked
  for, with `pace`, since a program that never answers would hold its
  events for ever.
- **Why merge, and keep every point.** Holding events without merging
  them is a queue in the host instead of the pty. Merging the last of
  each loses the path a brush needs, so the element says which it wants,
  as browsers keep `getCoalescedEvents()` beside the frame's one
  `pointermove`: the last step for a box's corner, every point for a
  stroke (§9.1). A point's time counts from the drag's start, as a
  `timeStamp` does, since a batch that arrives at once loses the time its
  arrival told.
- **Why answers carry a count.** Counted in order, one answer a round, an
  answer is ambiguous: a program that reads two rounds at once and
  answers each event it handles gives one round two answers, and the
  second pairs with a later round. On a far link that made the host think
  answers came at once, and keep one round out where four fitted
  (measured at 80 ms). The count says exactly what the program has read,
  so answers pair whatever the program's reads and writes, and a
  multiplexer, which merges and drops its terminals' events, translates
  it per hop.
- **Why a window of rounds.** One round out at a time bounds a far
  program's events to one a round trip: 6 to 11 a second on an 80 ms
  link for a program that keeps up. Keeping several out fills the link,
  as TCP's window does; it is the host's estimate, so the spec allows it
  and leaves the estimate to the host.
- **Why the host shows a drag until the answer.** Paced, a far program
  still moves an element a round trip after the hand, and its first move
  takes two: 170–176 ms on an 80 ms link. Shown by the host, the element
  moves under the hand, and a release settles in one round trip, 83–88 ms
  on the same link. The hold ends in the frame that applies the answer,
  so the two never show apart and nothing flashes back. What the host
  shows is never the document, so the program stays the truth, as a page
  does while a browser scrolls it.
- **Why release policies.** A thrown card, a sheet and a shape on a grid
  move under a mouse, a pen and a finger alike when the host settles the
  release by a rule the document names, and the program confirms it with
  the delta it would send anyway. `to` tells the program what the host
  chose, so it decides nothing twice. A coast's rest follows from the
  release by a formula, not by frames, so the program answers with it at
  once.
- **Why the host registers no property.** On a canvas of 400 tiles,
  registering the properties not inherited, with a wrapper, takes a
  frame's restyle from 6.2 ms to 0.25 ms. A host that registered them
  would break, without a word, every document that moves a child of the
  element it writes without `inherit`; a document that registers them
  knows it has.
- **Why a bounce says nothing.** A rubber band past a scroll's edge and a
  coast after a fling are how scrolling feels on touch devices, and they
  are the host's, as scrollbars and snapping are (§5.3). Browsers fire no
  scroll events for a bounce, and the program never sees an offset past
  the edge, so no program needs to know. A host may do it, so hosts
  agree on what is said and not on the physics.
- **Why an identical resend may change nothing.** A program that keeps
  no record of what the host holds, such as a multiplexer switching tabs,
  sends its stylesheet again, and each surface that links it is styled
  again for the same bytes. A host that compares them first skips that
  work, and the program sees no difference: the same bytes draw the same
  pixels. A redraw that reloads can change what is shown (an animation
  starting again, a frame without the stylesheet, offsets clamped while
  it loads), so that is ruled out whether the host compares or not.
- **Why hide:** sending a document and laying it out costs far more than
  placing it. A program scrolling through many surfaces keeps the ones that
  will come back, and only it knows which those are.
- **Why nothing scrolls unless it asks:** a surface is a rectangle of the
  program's choosing, as an image is.
  - A scroll inside a surface competes with the terminal's for the same
    wheel or drag, and on a touch screen a surface that takes drags traps
    the finger. So the terminal owns scrolling by default, and a surface's
    content is whatever the program lays out.
  - Some content cannot be laid out to fit: a select's list longer than
    the screen, a log beside a form. Paging it by placing windows (§5.2)
    on every wheel step costs a round trip per step. A document that asks
    scrolls locally, as a page's element does, and hands a gesture back
    to the terminal at its end, as a browser chains it to the page.
  - **Except as keys.** On the alternate screen, while the program has no
    mouse tracking on, a wheel that reaches the terminal becomes arrow
    keys, on a terminal with alternate scroll, or nothing, since that
    screen keeps no scrollback. So a gesture handed back at a list's end
    moved the program's own selection, or its page, with the user's hand
    still on the list. Stopping it there loses nothing, so the rule holds
    whatever the terminal's setting, and a host need not know it. A
    browser's frame hands a scroll on only to something that scrolls: the
    rest still chain, as on the main screen, where the scrollback scrolls
    as a page around a frame does.
  - **A route per axis,** as browsers' touchpad rails have it, because a
    swipe often opens with an event along the other axis, and a route
    kept for the whole gesture sent the axis the document scrolls where
    that first event went. Each event goes whole by its main axis, so a
    swipe's small sideways part never reaches a program as a wheel of its
    own.
  - **Per axis,** because a list scrolls down and a wide table across, and
    an axis a document did not ask for keeps the default.
  - **On the document,** because whether content scrolls is the content's
    nature, as `overflow` is, while the placement only chooses where it
    shows.
  - **Scrollbars take pixels, not cells,** so a scrollbar's width, which
    differs between hosts, changes no footprint (§5.3).
- **Why controls take the palette:** a field drawn in an engine's own
  colours looks like a web page pasted into the terminal, and differs
  between hosts (Chromium's and Blitz's greys are not the same). The 16
  colours are the one palette every terminal theme designs for contrast,
  so the host stylesheet draws controls with them and nothing else.
- **Why the ring is the controls'.** Until 0.6 the host stylesheet ringed
  every `:focus-visible` element. A document that focuses a container, to
  take keys or to scroll by them, got a ring round all of it, and a click
  on a scrolling page ringed the whole surface, so every document had to
  take it back (`outline: 0`). The ring shows which control has the
  keyboard; it was never meant for a page, a pane or a list. An editing
  host (`contenteditable`) rings, as §10.2 makes it a text field. Dropping
  the rule instead would leave a document with no sheet of its own showing
  no focus at all, and a keyboard user lost.
- **Why `area`:** a program that shows something next to an element (a
  select's list in a surface of its own, a menu) needs to know where the
  element is, and only the host lays the document out. Terminals call a
  rectangle of cells an area (DEC's rectangular-area operations).
- **Why a field's keys are the program's.** A program that draws a field
  in cells reads its keys from the terminal and edits the field as its own
  keymap says. On a surface the same field is drawn by the host, and should
  edit the same: the same keys, the same moves. The host cannot know which
  keys the program binds, so the program says, in `data-keys`, and what it
  does not give the field stays its own.
  - **Offered as pressed first, then as the program reads them.** A
    focused field on a surface is a GUI control, and gets the keys a GUI
    field gets, before the terminal's shortcuts, as a page gets them
    before a browser's. The terminal's translations exist for programs in
    cells: a macOS terminal sends `ctrl+a` for Command with the left
    arrow, which a field would read as select all. What the field does not use goes on as
    before, so the terminal's shortcuts keep their keys elsewhere, and the
    user's remapping still reaches the program and the field as bytes. In
    cells a program reads only bytes, and Command with the left arrow
    stays `ctrl+a` there.
  - **Inherited where the program says so,** because a program has one
    keymap and many fields: it is set once, in `data-keys-inner`, and
    overridden where a field differs.
  - **A default with a GUI field's keys,** Shift selecting included:
    people's hands know them from every text field, whatever draws it. The
    default takes few of the program's keys: those of a terminal's line
    editor are mostly Control and Alt with a letter, and the one it does
    take, `ctrl+a`, readline's line start, is also Home. A program that
    needs one binds it to `program`.
  - **Readline's actions,** with the words and lines of Bubble Tea's text
    input and text area. Terminal programs share them, more or less, so a
    program's cells and its surfaces can share one implementation
    (SDK.md).
  - **Selection by Shift and `select-all`, from the anchor,** as GUI fields
    select. A program that draws a field in cells shows a selection as it
    shows a selected row, and an SDK's field keeps one (SDK.md §4.6).
  - **Copying, cutting, pasting and undo are the keymap's,** with a
    browser's keys: `ctrl+c`, `ctrl+x`, `ctrl+v` and `ctrl+z` edit in
    every GUI, and where nothing is selected, or outside a text field,
    they keep their terminal meanings (interrupting, nano's exit, quoting
    the next key, suspending). A program that needs one binds it to
    `program`, as a REPL that always interrupts with `ctrl+c`. The
    terminal's own copy and paste stay the user's, so no document makes
    its text uncopyable.
  - **One key per platform, `mod`,** because binding both `ctrl+c` and
    `super+c` takes a key from the program on each platform for nothing.
    The rows around it follow the platform too: `ctrl+a` is a line's
    start on macOS and `super+a` selects all.
- **Why edit commands in the cells.** A program that selects and edits in
  its cells needs the same keys as a field, and those keys mean something
  in a terminal. Neither side can decide alone: the terminal does not know
  whether the program has something selected, and the program cannot read
  the clipboard in order with its keys. So the terminal sends the command
  with its key, the paste with its text, and the program decides, as a
  field decides on a surface. It takes them by name, per screen, as the
  kitty keyboard protocol's flags are taken, so a shell and a full-screen
  editor run in one terminal each get what they asked for.
  - **A key given the program is the command too.** A surface that binds
    `ctrl+c=program` hands the key over, the same key the program would
    get with the surface not there. Sent as bytes, it would mean copy from
    the cells and an interrupt from a surface, and a program with text
    selected would copy in one and lose its selection in the other. The
    command carries the key, so a program with nothing selected still
    interrupts.
- **Why a finger in the cells becomes the mouse.** A program that drags
  with the mouse in its cells already reads presses, moves and releases. A
  finger can give it the same, but not everywhere: a terminal that took
  every touch drag as the mouse's would trap the finger, as a surface would
  (§9.1). Only the program knows where its sliders are, so it names those
  cells and the way each drags, as `touch-action` does for an element. The
  finger then reaches the program through the mouse reporting it already
  reads, so there is no new event to parse. Areas are cells of the screen
  and are kept per screen, as edit commands are, because the cells are
  where the program draws.
- **Why a prefix, and the program resolves sequences.** Leader keys and
  which-key menus are how keyboard programs grow past the keys they have
  (Spacemacs, Neovim, Zed, Helix). On a surface, after a leader, the next
  key could reach a focused text field before the program could take the
  keyboard back. 0.2 closed that race by resolving sequences in the host,
  from `data-key` attributes: a sequence engine in every host, a second
  keymap in the document, and the user's leader in the terminal's
  settings. A prefix closes it with one rule, and the program resolves
  its sequences with the keymap it uses in its cells, labels its menu
  from what it wrote, and keeps its own time.
  - **The menu shows a round trip later,** which which-key's own pause
    hides; the action it leads to needed the program anyway.
  - **Ended by the program,** with `a=focus`, which it already sends, so
    no new command and no state the program cannot see.
- **Why the host draws menus.** A program in its cells would have to draw
  over its own output, and one on a surface a surface of its own. One menu
  drawn by the host serves both, looks the same in every program, and
  tells the terminal which keys do what, which a multiplexer can show
  elsewhere, such as in its palette.
- **Why a menu is what a program can do, not only its keys.** A
  multiplexer's palette lists a program's actions and lets the user pick
  one without knowing its keys, and the multiplexer can give the same list
  to an agent that drives the program. So the menu holds every action the
  program offers now, keyed or not, and a level of it is shown by the keys
  typed: the tree is sent when it changes, and a key of a sequence costs a
  few bytes, where 0.2 sent a whole level for each.
  - **A pick is a command,** as the terminal's own menus send, so a
    program reads one event for a key it took, an Edit menu and a palette.
  - **Kept per screen,** as edit commands are, so a full-screen program's
    actions go with it, and the shell's come back.
  - **No palette of the host's own.** A terminal that has a command
    palette may list the items beside its own commands. One that has none
    adds none for a program's menu: the menu joins what the host already
    has, and the lists that pick from it are a multiplexer's and an
    agent's.
- **Why myelin's key names.** A program shares one keymap between its
  cells, its surfaces and its other tools, and the terminal it most often
  runs in, Ghostty, already has a spelling for keys: modifiers in lower
  case, physical keys by where they are, characters by what they type.
  hotty wrote the W3C's key values until 0.4.
  - **Cited, not copied,** so that hotty and every keymap that reads the
    same names cannot drift: a
    change to the names is a new version of that document, with its
    vectors, and of this one.
  - **Physical keys and characters both,** because some bindings follow
    the layout (`ctrl+w` deletes a word wherever W is) and others the
    place (`ctrl+key_z` is under the same finger on every layout). A press
    with both looks the place up first, as Ghostty does.
  - **Shift written with a letter,** so a binding says whether Shift is
    held, whatever Caps Lock does.
  - **From bytes, one name.** A terminal's encodings carry what a key
    types. Only the kitty protocol says where the key is, for some keys
    and only when asked, so a binding that must hold in cells names the
    character.
- **Why a host may show no select list.** A select's list opens past its
  control, and a surface is a rectangle of cells: drawn inside, a list
  would force small surfaces to grow, and drawn outside, it is something
  the host places over what the program placed.
  - **Programs draw their own lists anyway,** as web apps wrap or replace
    `<select>` with script. In hotty the program plays the script's part: a
    button, and a list in a surface of its own, placed by `area`.
  - **A closed select still works,** with keys as browsers' do, so a
    document that has one loses nothing but the list.
  - **A pick sends `change` at once,** as a browser's select does, rather
    than when focus leaves it: there is nothing more to commit.
- **Why any element can give keys to the program.** A program that works a
  list or a table with the arrows needs them on a focused button too, and
  in a scrolling surface the host would take them to scroll (§5.3). A page
  in a browser stops that with script (`preventDefault`); a surface has
  none, so the document says beforehand, in the keymaps it already reads
  for fields.
- **Why a field may give the program Tab.** A command palette or a picker
  completes what was typed on Tab, as shells and fuzzy finders do, and the
  same program in its cells does. On a surface Tab moved focus, so a
  palette whose field is its only focusable element handed the keyboard
  back to the terminal instead.
  - **Only a text field:** a button or a list has no reason to keep Tab,
    and focus order stays the host's, as a browser's default is until a
    page overrides it.
  - **Shift+Tab and Escape stay,** so a user always has a way out of the
    field. Forward Tab past such a field takes Shift+Tab or a key the
    program binds: an accessibility cost a program takes on by binding it.
- **Why a key given back.** A key an element gives the program in its
  `data-keys-inner` holds for everything inside it (§10.2), but for the
  keys each element uses itself. A list that gives Backspace to the
  program, to delete a row, takes it from a field in a row that edits the
  row's name, since Backspace is an editing key, not one a field types. A
  framework that wrote such a keymap before `default` put stand-ins on the
  element (`space=scroll-page-down`). `default` is the browser's model:
  the default action is the host's, and an inner element keeps it by not
  taking it.
  - **In an element's own `data-keys` only,** as a browser's handler that
    does not call `preventDefault` is the element's own. An element needs
    none for the keys it uses (below).
- **Why an element's own keys, and the keys for what is inside.** Until
  0.9 every `data-keys` held for every focused element inside it, of every
  kind, and a selection's copy read the same chain. So a binding reached
  where it did not belong:
  - `ctrl+c=copy` for the fields of a container also copied a selection
    in the document on macOS, where `ctrl+c` should interrupt;
  - a list's `space=program` reached its buttons and fields, and a
    scope's `j=program` its selects, each of which then needed
    `space=default` or `j=default`;
  - a framework that avoided both wrote the edit shortcuts on every field,
    about 200 bytes a field, and a list's keys on every row. In a
    multiplexer's list of 31 tabs, under its own keys and a leader, that
    was 4.2 KB of `data-keys`, and a change of the leader was a delta of
    31 attribute operations. Written once for what is inside, it is 1.1 KB
    and one operation, with every row's keys the same.

  Inheritance is still needed: a leader anywhere in a view, a list whose
  rows take focus with its arrows on the list, a pager's `j` with a link
  inside it focused, and a pane's shortcuts from any field in it. So it is
  asked for, in an attribute of its own. That attribute is not a marker
  inside `data-keys`: key names already use `+`, and with two attributes
  one value carries one set of keys, so a delta changes one.
  - **Inside only, never the element itself,** so that the two attributes
    do not overlap: an element's own keys are its `data-keys`, the keys
    for what is inside it its `data-keys-inner`, and a key meant for both
    is written in both. One that held for its element too would give a
    list's keys for its rows to the list itself, where the program then
    took them back, and a reader of the document could not tell from the
    element which of its two attributes a key it had came from.
  - **Named `inner`,** as `innerHTML` is an element's content without the
    element: the keys for what is inside it.
  - **Each reader takes what it has a use for.** One rule replaces two: a
    field leaving scroll actions out, and other elements letting editing
    actions override and then do nothing. A program's edit shortcuts go
    once in its body's `data-keys-inner`: its fields take them, its
    buttons do not see them, and a selection never reads them.
  - **`program`, `prefix` and `default` are every reader's,** because they
    say where a key goes rather than what it does there. A selection that
    took only `copy` would copy on `ctrl+c` under `mod+c=program`, where a
    REPL means to interrupt.
  - **An element keeps the keys it uses.** A list's, a scope's or a
    pager's `j`, `k` and Space are for the rows and the page. A field among
    them should type them, a button press on Space and a select pick with
    `j`, as they do in a browser, where a page's handler for `j` or Space
    checks what it is in. As the element's own rule, no program writes that
    check on every element; one that wants such a key for the program says
    so itself. A field's editing keys are not kept: a list's arrows,
    Backspace or Enter given to the program reach a field in a row, as a
    combobox wants them, and the field takes back the ones it edits with
    by `default`.
  - **With nothing focused, the body's,** as HTML makes the body the
    active element then. The body stands for the whole document, so its
    `data-keys-inner` holds as well as its own `data-keys`. A toast that
    closes leaves the keyboard on nothing (focus fixup, §10.1), and a
    leader or a list's arrows bound for the whole document hold all the
    same.
  - **A selection reads the root's and the body's keys alone.** One that
    read the keys around the text it starts in would let a region change
    its copy key, which no program asked for, and would read every field's
    edit shortcuts with it. It takes `program` and `prefix` from the
    root's and the body's `data-keys-inner` too: a program that puts a
    leader there for the whole document puts a REPL's `mod+c=program`
    there as well, and a selection that read only the body's own keys
    would copy on it. It takes no `copy` from a `data-keys-inner`, which is
    where the fields' edit shortcuts go.
- **Why `focus` names the element.** Those keys reach the program as
  terminal input, which names no element, and Tab moves focus inside the
  host. A program with a field and a list could not tell which one the
  arrows came from, after a Tab, and acted on the one it last knew. A
  browser's `focusin` names its target in the same way.
  - **The keys stay input,** so the program reads them in the encoding
    it enabled and with its own keymap, as every other key. An event per
    key would carry a second encoding of them.
  - **Every move, not only the first,** because the surface keeps the
    keyboard while focus moves inside it. A program that only wanted to
    know the surface has the keyboard reads the first `focus` after a
    `blur`, as before.
- **Why focus fixup sends no `blur`.** A component that closes, such as a
  toast whose button had focus, disables or hides what it shows, and the
  host has to do something with the focus it held. HTML is silent when the
  element is removed, and fires the element's `blur` (and a `change` for
  an edit) when it is hidden or disabled. hotty has no element blur: its
  `blur` says the terminal has the keyboard, which it does not, and a
  `focus` on another element would move the user where neither they nor
  the program went. So the host sends neither, and commits an edit as
  HTML does, so that no media query loses what the user typed.
  - **No event for layout alone.** A program that removed or disabled the
    element knows it did. One that hides its focused element with a media
    query is not told, and its last `focus` is stale. That is rare, and
    such a program can avoid it, so it costs no event.
  - **No blur of its own.** With fixup, a program that wants nothing
    focused disables or hides the element, as a page does, so hotty needs
    no counterpart of a page's `activeElement.blur()`. `a=blur` still
    gives the keyboard to the terminal.
  - **Before the next key,** because a program's delta and the user's
    next key race, and a key that reached the element the program had
    just disabled would be lost. What CSS hides is known only after
    layout, so the host lays out before it offers a key.
  - **Tab from nothing focused** goes to the first of the elements that take
    focus (§10.1), as `a=focus` without `t` does, and Shift+Tab to the last.
    A browser goes on from where the element was (its focus navigation
    starting point), but HTML says nothing of a starting point that was
    removed, and browsers differ there; the first and the last are one rule
    for every host.
- **Why scrolling keys.** Pagers and viewers in the terminal (less, vim,
  Bubble Tea's viewport, glow) share `j` and `k`, Space and `b`, `g` and
  `G`. A program that scrolls its cells with them should scroll its
  surfaces with the same keys, but only the host scrolls a surface
  (§5.3), and it cannot know which keys the program scrolls with, so the
  program says, as it does for a field's keys.
  - **The element's own keys come first,** so bindings on an element that
    scrolls take neither Space from the buttons in it nor a letter from
    its selects.
  - **A field leaves them out,** or `j` could not be typed in a field
    inside an element that scrolls with it.
  - **Never the terminal:** a key that reached an end and went on to
    scroll the screen would move what the program drew around the
    surface.
- **Why `reveal` and `view`.** Scrolling is local (§5.3), so a program
  could neither follow the reader nor take them somewhere: a table of
  contents beside a document marks the section in view and jumps to one
  on a click, and a long list fetches what comes into view.
  - **Elements opt in,** as they do for clicks: most documents scroll
    with nothing to tell, and a report on every scroll would fill the
    program's input as unasked replies would (§3.5). So the host also
    waits for a scroll to rest.
  - **Every element in view, with its whole area,** so the program keeps
    no state of its own to follow changes, and places what it draws by an
    element as it does by a clicked one (`area`).
  - **`reveal` moves no focus.** Focus already scrolls (§10.1), and taking
    it would move the keyboard from where the user is. Its payload names
    the alignments a reader needs, those of `scrollIntoView`; across,
    where nothing is read in order, as little as it can.
- **Why a `scroll` op.** Scrolling keys (§10.2) serve a program that can
  hand its keys to the host as data. One that keeps the keyboard in the
  terminal, with a keymap of its own, its modes, counts and the user's
  configuration, cannot, and some of its keys scroll only on a condition
  of its own: `j` in a reader scrolls through a block taller than the
  window, and moves to the next block once the block's end shows. Prose
  has no element per line for `reveal` to bring into view.
  - **The host's steps, not an amount.** The host wraps the prose, so
    rows of the terminal do not map onto its lines, and pixels are not
    the program's unit. The steps are those the user's own keys take,
    so the program's keys and the surface's agree.
  - **From a target, as a key from focus,** so one rule says what
    scrolls: a code block that scrolls across takes `h` and `l`, and the
    document around it `j` and `k`.
  - **Still local.** Gestures stay the host's, the program hears where a
    scroll came to rest only from `view`, and an op that can move
    nothing does nothing, as a key does.
- **Why scroll snapping.** A document laid out in rows of cells, a list
  or a file's lines, scrolls by the host's steps, which are not rows:
  after a page a box shows part of a row at its top, and an arrow stops
  between rows where a row does not divide its step. CSS Scroll
  Snap is how a page asks a browser for whole rows, so a document a
  browser draws scrolls the same on a host, and nothing new is named.
  - **Not steps of a row.** Stepping by a cell's row by default would
    change every document, prose included, and a browser does not step
    so.

- **Why features.** Each addition within 0.2 got a flag of its own
  (`passthrough`, `scroll`, `steps`, `drop`, `count`, `menu`), beside
  lists of ops and events whose absence meant opposite things: no `ops`
  was every op, no `events` was no drag, hover or view. 0.3 makes what
  both hosts do the baseline, and one list names what a host may lack.
- **Why errors only, unless asked.** A program that sends deltas every
  frame and forgets `q` filled its input with replies. Errors still come,
  since a refused document leaves a hole in the screen; a numbered command
  asks for its reply by its number. Continuation chunks carried `q` until
  0.3, which did nothing: replies are per message.
- **Why `mods`.** Drags spelt their modifiers as names, `"ctrl"` and
  `"shift"`, and clicks and presses carried none, so Shift with a click
  could not extend a selection. One number, with §10.4's bits, is both
  shorter and the same everywhere.
- **Why a submit's fields are pairs.** A form may give two controls one
  name, as two checkboxes for one setting do, and a map holds a name once.
  Pairs in tree order are what a browser's `FormData` holds.
- **Why Enter commits.** A browser fires `change` on Enter in a text
  `input` whose value changed, in a form or not. Until 0.6, §9 named only
  focus leaving the field, and hosts read Enter in a field outside a form
  both ways, so a program tested on one heard other events on another. In
  a form, Enter commits and then submits, so the field's `change` comes
  before the form's `submit`.
- **Why `a=field`.** Until 0.5 a program could set a control only with a
  morph, which leaves a focused control alone, and the caret where it was.
  A field that completes what the user types had to replace itself with a
  new element to put its text in, and lost the caret, the history and the
  user's selection on the way.
  - **A revision, not a lock.** The host and the program are a round trip
    apart, and the user types in between. A counter of the user's changes
    makes the program's change conditional, as an HTTP `If-Match` does:
    the host refuses one made against what is no longer there, and the
    program, which hears every change, decides again. A lock would need
    the program to ask, and the user to wait.
  - **Only the user's changes count,** so a program that heard `rev` 3
    and changes the field twice still sends 3, and the user's next key
    makes it stale whatever the program did meanwhile.
  - **One command for every control:** the race is the same for a
    checkbox as for a field, and a radio group counts together because a
    check of one changes the others.
  - **Bytes of UTF-8** because the program reads the value as UTF-8 from
    msgpack, and a Go, Rust or Lua program slices it by bytes. A host
    whose platform counts UTF-16 converts, which it can do exactly.
  - **The morph stays as it was,** since a program that redraws its tree
    every frame (§6.2) must not wipe what the user is typing.
- **Why a backdrop.** A program that shows several terminals at once, as a
  multiplexer shows its panes, could separate them only with cells:
  box-drawing lines a cell wide, or a blank gutter. What makes a native
  window read as one is under the text: each pane a rounded card in its
  own background, on a darker canvas, a few pixels apart, and a ring round
  the focused one. A surface above the cells cannot draw that without
  hiding the text, and a terminal's text cannot move into a surface.
  - **Not an image.** The kitty graphics protocol already draws an image
    placed below the cells' backgrounds, under them. But the program
    rasterises it, so it must know the cell's size in device pixels and
    draw it again on a zoom, another display or a new font; it sends every
    frame whole; and it needs a host and a multiplexer that speak kitty
    graphics. A surface is laid out by the host at the cells' size, in the
    theme's colours (§8), drawn again without the program (§5.3), and
    changed with deltas (§6).
  - **The placement's, like `z`,** because where a surface is drawn is
    where it is placed: placed again without `b`, it is above the cells
    again, and hidden, it is no backdrop until a placement makes it one.
  - **No input,** because what lies under the text is not what the user
    points at: a press there is the cells', and the keyboard stays with the
    terminal the backdrop frames.
  - **A feature,** because a 0.5 host ignores `b`, as it does any key it
    does not know (§15), and would draw the surface over the text. A
    program has to know before it places one.
  - **On to the window's edges, from cells.** A backdrop the size of the
    screen would otherwise leave strips of the terminal's background in
    the padding and in what is left of the window. Placing it in the
    window's pixels instead would make the program learn the padding and
    the window's size, which hotty keeps from it: placements are in cells
    (§5.2).

## Appendix C. Prior art

hotty takes from:

- **the kitty graphics protocol**: the shape of the envelope (key=value
  controls, chunks, `q`, `C=1`), placements anchored to cells, and images
  drawn under the cells, which backdrops follow;
- **Hotwire and Turbo**: HTML over the wire, which the name follows, and
  appending by id;
- **Datastar and idiomorph**: morphing, and matching top-level elements by id;
- **RFC 2392**: the `cid:` scheme.

DomTerm, which renders HTML fragments in a terminal's output, is the closest
related work.
