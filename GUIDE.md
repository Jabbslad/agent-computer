# agent-computer guide

[Overview](README.md) · [Installation](#requirements) · [Try it](#try-it) · [Sessions](#concurrent-desktops) · [Sandboxing](#restricted-launches) · [Visual testing](#visual-regression-checks) · [Benchmarks](#cli-contract-and-verification)

A command-line desktop for coding agents on Hyprland. The first GUI command starts a nested Hyprland instance on the `special:agent` workspace. It has a separate Wayland socket, pointer, keyboard focus, clipboard and D-Bus session. Show it to help, then hide it without closing its applications. No agent-specific extension or always-running automation daemon is required.

**Default mode provides input separation, not a security sandbox.** Programs run as your user, can access your files and hardware, and may connect to existing app instances. Use a fresh browser profile and never send credentials via arguments. The host rule matches Aquamarine's default class and title, so another nested Hyprland with the same identity can also land on the agent workspace.

## Requirements

- Linux with systemd user services, a running Hyprland 0.57+ Lua session, and GPU support for nested Wayland rendering. The user manager must have `WAYLAND_DISPLAY` in its environment. No fallback to the user's display on startup failure.
- Hyprland and `hyprctl`, D-Bus (`dbus-run-session`, `dbus-update-activation-environment`), `grim` for capture fallback, `wf-recorder` with libx264 and `ffmpeg` for motion tests, `notify-send`, libpng 1.6, libxkbcommon, GLib and AT-SPI 2 including `at-spi2-registryd`. The Nix package supplies these tools, but does not install a host compositor session.
- Native x86-64 and ARM64 Linux flake outputs. Use a native builder for each architecture. Restricted launches additionally require Bubblewrap with `--disable-userns` support.
- The nested D-Bus session only activates AT-SPI. Host desktop portals and keyring activation are deliberately excluded, so portal-dependent operations may be unavailable.

## Nix and Home Manager

From a checkout, `nix flake check` runs the build and tests. `nix run . -- --help` does not install the user service. To install declaratively, add this flake input:

```nix
inputs.agent-computer = {
  url = "github:Jabbslad/agent-computer";
  inputs.nixpkgs.follows = "nixpkgs";
};
```

In the Home Manager configuration with `inputs` in scope:

```nix
imports = [ inputs.agent-computer.homeManagerModules.default ];
programs.agent-computer = {
  enable = true;
  keyboard = "us"; # optional XKB layout
};
```

This installs the binary, user service, and [skill](skills/agent-computer/SKILL.md) under `~/.agents/skills/agent-computer/`. If Home Manager manages Hyprland, use `configType = "lua"`; the module adds the host window rule. Otherwise include [config/host.lua](config/host.lua) in the host's Lua config yourself. Choose your own binding, e.g.:

```lua
hl.bind("SUPER + U", hl.dsp.exec_cmd("agent-computer toggle"))
```

## Prebuilt Linux archives

For a tagged release, download `agent-computer-linux-$(uname -m).tar.gz` and its `.sha256` from the same trusted release. These native Ubuntu 24.04 builds require compatible system libraries and the runtime tools listed above. They are not static binaries. With GNU Make installed, from the download directory:

```sh
archive=agent-computer-linux-$(uname -m)
sha256sum -c "$archive.tar.gz.sha256" && tar -xzf "$archive.tar.gz"
make -C "$archive" install-prebuilt PREFIX="$HOME/.local"
systemctl --user daemon-reload
```

Follow the host rule and binding instructions below. The archive contains no compiler or test runner.

## Build from source

Install the runtime requirements above and the development libraries for libpng, libxkbcommon, AT-SPI 2 and GLib. Build with GNU Make, [Blood 0.0.30](https://github.com/anomalyco/blood/releases/tag/v0.0.30), Clang and LLD. Blood is only needed at build time.

```sh
make
make install PREFIX="$HOME/.local"
systemctl --user daemon-reload
```

Put `~/.local/bin` on your PATH. Load `~/.local/share/agent-computer/host.lua` in the host Hyprland config and add the keybinding above. For example, `dofile(os.getenv("HOME") .. "/.local/share/agent-computer/host.lua")`. Install the skill in your agent's discovery directory if desired. Set `Environment=AGENT_KEYBOARD=gb` under `[Service]` in a user unit override to change the default US layout. No `systemctl enable` is needed. For distro packaging use `make install PREFIX=/usr DESTDIR=...`. If the accessibility service file is not in `/usr/share/dbus-1/services`, set `SPI_DATA` to the appropriate share directory when installing.

## Try it

```sh
agent-computer doctor                 # checks prerequisites without starting a desktop
agent-computer monitors               # starts the service and returns JSON
agent-computer launch ghostty --gtk-single-instance=false
agent-computer windows --compact      # mapped windows, one compact JSON array
agent-computer show
agent-computer hide
agent-computer screenshot             # prints the path to a private PNG
agent-computer controls               # accessible role/name pairs
agent-computer --help
```

`windows --compact` keeps the address, class, title, workspace name, position (`at`), size, visibility and `focusHistoryID` of each mapped window. Use `expect focused CLASS` to verify focus rather than inferring it from the history. Plain `windows` still returns the full compositor response.

`controls`, `read` and `press LABEL` use the nested accessibility bus. Some apps do not expose a tree; use screenshots and `click X Y` instead. In the private desktop, `screenshot --window CLASS_OR_ADDRESS` exports the selected window surface without focusing it. It excludes covering windows and unrelated layers. The target must be mapped on an active workspace. Ambiguous targets, changed identities and failed exports return an error, not a desktop crop. Use `--region` to test actual stacking, shadows or popups. Foreground window screenshots still crop visible pixels and can include overlapping content. `--foreground` permits only `windows`, `monitors`, `layers` and `screenshot` on the live session. Ask before inspecting it. Remove screenshots after review.

The desktop survives the agent exiting. `agent-computer stop` closes it and its managed apps; save work first. For startup failures see `journalctl --user -u agent-computer.service -b`. `doctor` doesn't test GPU buffer sharing, verify a keybinding, or guarantee that a particular app supports accessibility.

## Interaction reliability

```sh
agent-computer screenshot --window zenity --scale 0.5 --out dialog.png
agent-computer click-at 40 101 --shot dialog.png --expect-gone zenity --timeout 3s --json
agent-computer fill Field Example --window zenity --expect-text Example
agent-computer watch --accessibility
```

Choose actual coordinates from the image. `click-at` uses PNG pixels, not desktop coordinates. It accepts only the latest private window shot in the same session, up to 60 seconds old. The binding is stored in the private runtime directory. Replaced or edited files, changed window identity, geometry, title, workspace, output scale, lost focus, overlapping windows, blocking layers or a changed 17×17 patch around the click cause refusal (exit 3). Recapture and inspect instead of forcing the click. The check is conservative, not atomic. Region, output and foreground shots are not actionable.

Append `--expect-text`, `--expect-control`, `--expect-gone`, `--expect-window`, `--expect-focused` or `--expect-layer` and a value to an input, focus, press, fill or clear command. Optional `--timeout 5s` and `--json` follow the value. The CLI validates and executes a two-step sequence. Text/control checks inherit an explicit window. Timeout does not undo the action. `watch --accessibility` streams JSON lines: first `ready`, then `children`, `name`, `state`, `text`, `value` or `window` in the `event` field. It intentionally omits labels and contents. Stop the watcher when finished.

### Persistent requests

`agent-computer --session NAME serve` accepts one newline-terminated JSON request per line on stdin. Each request is an argv array for a sequence action, assertion, `windows`, `monitors`, `layers`, `screenshot`, `controls`, `read` or `snapshot`, or an array of steps as below. Up to 64 KiB per line. Each response is one JSON line with a `result` sequence report and `output` (the observation's normal stdout as a string). Invalid requests do not terminate the session. There is no shell, listening socket, desktop switching, foreground access, app launching or lifecycle management. Input and accessibility connections are reused until EOF. Closing the pipe ends the server, not the desktop.

```sh
agent-computer serve <<'JSON'
["windows","--compact"]
["expect","window","zenity"]
[["focus","zenity"],["expect","focused","zenity"]]
JSON
```

## Command sequences

`sequence` runs a JSON array of argument arrays in one private session. Pass the JSON directly or use `-` for stdin. Every argument, including a coordinate, is a string.

```sh
agent-computer sequence - --json <<'JSON'
[
  ["wait", "window", "zenity", "--timeout", "5s"],
  ["key", "ctrl+a", "--window", "zenity"],
  ["type", "Example", "--window", "zenity"],
  ["wait", "text", "Example", "--window", "zenity"]
]
JSON
```

Allowed steps: `focus`, `key`, `type`, `move`, `click`, `click-at`, `drag`, `scroll`, `press`, `fill`, `clear`, `wait` and `expect`. No launch, shell, lifecycle, nested sequence or foreground operations. Put `--session NAME` on the outer command and `--window` on **each** targeted step. A previous focus check does not lock focus. Do not pass credentials or run untrusted plans.

The CLI checks syntax for all 1–64 steps (64 KiB total) before acting, then checks windows and controls against the live UI. Keyboard, pointer and accessibility connections are reused within that invocation only. The first failure stops execution without undoing completed steps. Success is silent unless `--json` is requested. The report contains `ok`, `code`, `completed`, `failed_step` (one-based; 0 for success or setup failure) and `elapsed_ms`. A preflight error can identify a later step while `completed` remains zero. Use explicit assertions to verify outcomes.

## CLI contract and verification

`agent-computer --version --json` and `capabilities --json` print version, schema, command names, compositor, foreground-input policy and Bubblewrap discovery without starting a session. Discovery is not proof of isolation: use `doctor --security`. Within schema 1, clients should ignore added fields. `sessions --json` returns an array; `status --json` and `permissions --json` return objects. `snapshot --json` emits one object per line. `windows`, `layers` and `monitors` pass through compositor JSON, whose fields follow Hyprland, not the CLI schema. Image and video commands print paths, not encoded media. Keep stderr separate.

Exit 0 means success. General failures return nonzero. Use the documented `expect`/`wait` result codes for assertions; `compare` exits 3 for a mismatch, `--require-sandbox` refuses private launches with 6, and unsupported features may return 7. `run` can also return the child process's status. `launch` is asynchronous: wait for the expected application state.

From a checkout, run:

```sh
nix flake check
nix build --rebuild --no-link
binary=$(nix build --no-link --print-out-paths .#default^out)/bin/agent-computer
nix develop .#tests -c agent-computer-tests live "$binary" --repeat 100
nix develop .#tests -c agent-computer-tests reliability "$binary"
nix develop .#tests -c agent-computer-tests compat "$binary" gtk4 ghostty fuzzel quickshell
nix develop .#tests -c agent-computer-tests benchmark "$binary" --samples 20
```

All four suites are native Blood in `tests/`. Nix builds the separate `testRunner` output and exposes it only in the test shell. The runner must be accessible inside Bubblewrap for the sandbox probe. The live commands require a compatible running Hyprland session and the host rule. `reliability` tests JSON pipes, redaction and screenshot clicks. `compat` requires the chosen applications on PATH and also accepts `electron`, `chrome` and `firefox`. Browser checks use temporary profiles and `about:blank`. They use random disposable desktops, never the default. The live suite checks synthetic credentials, mount permissions, changed grants, loopback isolation, separate clipboards, GUI interactions and display scaling. It tests specific behaviors, not sandbox completeness. The benchmark measures CLI startup (`--version`), binary size, application readiness, idle service CPU time, window queries, accessibility, typing, pointer movement, dragging and separate region/window/display captures. It reports PNG size, latency, CPU time, per-child peak RSS via Blood's `std.perf.wait4_rusage` and raw output sizes. Add `--starts 8` to alternate fresh desktop launches and readiness checks between builds. Byte counts are not model token counts. Pointer tests use identical desktop coordinates in the disposable window; the reference drag is set to the same 16 steps. The benchmark verifies resulting field text, pointer position, selection replacement and PNG dimensions outside the timed intervals. Pass `--baseline /path/to/older/agent-computer` to compare two builds against the same fixture. Both builds must support named sessions; the compact view is measured for the candidate only. The final two rows compare the same five verified operations through separate invocations and a single sequence on the candidate. `--reference PATH` optionally benchmarks a trusted CLI accepting `computer VERB --foreground --json` against the same disposable display. Results are hardware-specific.

For releases, match the version in `package.blood`, `src/main.blood` and `nix/package.nix` and `tests/package.blood`, check the live suites and push a matching `vX.Y.Z` tag. CI rebuilds on native x86-64 and ARM64 runners, checks the schema, smoke-tests the native archives and publishes them with checksums only after both jobs succeed. Hardware-dependent tests are not run on hosted CI.

## Concurrent desktops

```sh
agent-computer start --session frontend
agent-computer start --session testing --sandbox
agent-computer sessions --json
agent-computer --session frontend launch ghostty --gtk-single-instance=false
agent-computer --session testing permissions --json
agent-computer show --session frontend
agent-computer status --session frontend --json
agent-computer stop --session testing
agent-computer stop --session frontend
```

Put `--session NAME` before or immediately after the command, before any application arguments. Names start with a lowercase letter and contain up to eight lowercase letters, digits or hyphens (Unix socket path limit). `default` uses the original service. Named desktops are transient systemd user units, each with its own runtime directory, display, bus, workspace, policies, snapshot IDs and browser profiles. They use the host keyboard layout. Use `show`, `hide` or `toggle` to access `special:agent-NAME`; the default shortcut still targets `default`. Do not combine named sessions with `--foreground`.

`status --json` and `sessions --json` report compositor service memory, CPU time and tasks, not the separately managed app units. Stop only sessions you own, after saving work. Names isolate desktops, not users. A private app can access other sessions' files. Use an explicit name every time: omitting it selects the default, not the last session.

## Restricted launches

**Experimental.**

Use `agent-computer doctor --security` to probe Bubblewrap and user namespaces. With the desktop stopped:

```sh
agent-computer start --sandbox --read-only "$HOME/dev/reference" --read-write "$HOME/dev/application"
agent-computer permissions --json
agent-computer run --require-sandbox ls /projects/0
agent-computer launch --require-sandbox PROGRAM
agent-computer stop
```

`launch` starts a transient service. `run` waits and returns its output/status. Put `--require-sandbox` before the executable to refuse private mode, including after a session has stopped. The sandbox policy applies to apps started by these commands, **not the agent itself, the trusted compositor, or other programs run by your account**. A failed namespace setup does not retry outside Bubblewrap. Stop before changing modes. `stop` clears the policy; ordinary on-demand startup is private, not sandboxed.

Each restricted launch gets an empty environment rebuilt from an allowlist, a temporary home, private PID, mount, IPC and network namespaces, minimal `/dev`, software rendering and the nested Wayland socket. No host session bus, compositor IPC, GPU, home mount or inherited accessibility bus. AT-SPI and managed browser profiles are unavailable in this mode. System executables and libraries (including the world-readable Nix store) are mounted read-only. Bubblewrap with `--disable-userns` and unprivileged user namespaces are required. Applications needing additional namespaces or hardware can fail.

Network access is off unless `--network` is specified. That shares the host network including loopback and abstract sockets. Project grants are mounted in order at `/projects/0`, `/projects/1`, etc. Only grant trusted, dedicated directories without secrets, special mounts or sockets. Writable projects can change files your host will later execute. Applications share the nested display; do not mix trusted and untrusted work. This is not a VM or an audited hostile-code boundary. Avoid credentials in arguments or logs.

## Visual regression checks

```sh
agent-computer screenshot --out before.png
# Interact with the private desktop, wait for the expected state, then:
agent-computer screenshot --out after.png
agent-computer compare before.png after.png --tolerance 4 --max-percent 0.1 --out diff.png
```

`compare` runs locally without starting a desktop. Supply equal-sized regular PNG files (up to 32 megapixels each). It prints JSON with changed and compared pixel counts, the percentage changed, pixels outside the allowed area, and bounding boxes grouped by adjoining 16-pixel tiles. The optional diff shows changes in magenta. Exit `0` means pass, `3` means a mismatch, `2` means invalid options, and `1` indicates an operational failure.

- `--tolerance N` ignores per-channel RGBA differences up to N (0–255). Default is exact.
- Repeat `--ignore X,Y,W,H` to omit dynamic regions, e.g. the clock. Coordinates are PNG pixels, not desktop coordinates.
- `--within X,Y,W,H` permits changes only in a specific rectangle. `--max-percent N` caps the percentage changed across all non-ignored pixels. Default is 0%, or 100% with `--within`.
- Use new paths: existing images and recordings are not overwritten. A visual match does not prove a control works. Accessibility updates can precede rendering: for animated controls compare consecutive captures of the affected region or check the final recorded frames.

```sh
agent-computer resize 1280 720 --scale 1.25
agent-computer monitors
agent-computer resize reset
agent-computer record --duration 2s --out motion.mkv
agent-computer frames motion.mkv --interval 50ms --out frames
```

Resize changes the single nested `WAYLAND-1` output, not the host. Reset returns to preferred mode at scale 1. Recording captures the **entire nested output**, without audio, for 250 ms–60 s. Start it in parallel with the action under test. Extract up to 600 frames per invocation into a new directory. Defaults are 2 s and 50 ms. Omit `--out` to print a temporary path. Frame extraction can consume substantial disk space; use trusted recordings, keep captures short and remove artifacts after inspection. `--foreground` does not allow resizing or recording.

## Waits and assertions

Use `expect` to check once and `wait` to block until a condition matches. Both operate on the private desktop only. Check the actual outcome after an action, not just whether the input command succeeded.

```sh
agent-computer wait window firefox --timeout 10s
agent-computer expect focused firefox
agent-computer wait control 'Save'
agent-computer wait text 'Saved' --timeout 1500ms --json
agent-computer expect layer quickshell-bar
agent-computer wait layer quickshell-panel --not
agent-computer wait gone firefox
```

- `window` matches any mapped window with the exact class or address, including windows on inactive workspaces. `focused` checks the active window. `gone` is shorthand for `window ... --not`.
- `layer` matches an exact layer-shell namespace on any output. Presence doesn't imply a transition has finished or a frame has rendered.
- `control` matches an exact accessible name. `text` searches accessible names and the first 4,096 characters of accessible text fields by case-sensitive substring, excluding password text roles. These checks span the nested accessibility tree, not just the focused window. They cannot see pixels or content that an app doesn't expose. Don't pass sensitive text as arguments.
- Append `--not` to negate a condition. A failed observation is not proof of absence. `wait` defaults to five seconds after session setup. `--timeout` takes a positive whole number with `ms` or `s` (up to one hour). Desktop startup and an in-flight system call can add time to the elapsed duration.

Hyprland waits subscribe to compositor events before checking state. Accessibility waits use AT-SPI notifications. Both recheck after 500 ms of silence in case state changed without an event. No background watcher stays running.

For these two commands, `--json` prints one result on stdout without repeating the search text. Exit codes: `0` matched, `1` observation failed, `2` invalid arguments, `3` assertion failed, `5` timeout. Without `--json`, success is silent and errors go to stderr.

```json
{"ok":false,"code":5,"status":"timeout","elapsed_ms":1516}
```

## Targeted input

Use the exact `class` or `address` from `agent-computer windows`. If two apps share a class, use the current address; addresses are not stable across launches. `focus` prints the verified address. Targeted commands focus the window themselves.

```sh
agent-computer focus zenity
agent-computer screenshot --window zenity
agent-computer key ctrl+a --window zenity
agent-computer type 'New text' --window zenity
agent-computer move 50 100 --window zenity
agent-computer click 50 100 --window zenity
agent-computer drag 40 120 190 120 --window zenity
```

With `--window`, coordinates are logical pixels from the top left of the window. Without it they are desktop coordinates. Use an unscaled capture and choose coordinates for the actual layout. `scroll Y --window CLASS` requires the pointer to be inside the window; use `move` first. Positive Y scrolls down. Drag holds the left button and requires one scale-1 display at the origin and `zwlr_virtual_pointer_manager_v1`.

`key` accepts XKB key names (`Return`, `Escape`, `Left`, `plus`) and modifiers `ctrl`, `alt`, `shift`, `super` and `altgr`, e.g. `ctrl+shift+t`. `type` enters literal text. Never supply secrets as arguments.

Targeted input rechecks focus, PID and geometry before sending input. It conservatively refuses overlay layers and ambiguous pointer hits, including overlapping windows. This is not atomic: focus can still change during input. Inspect the result before continuing. Foreground input remains disabled.

## Browser profiles

`agent-computer browser [--firefox] [--temporary] [URL]` launches a browser installed on PATH. Defaults to Chromium or Chrome and `about:blank`. Only HTTP(S) URLs and `about:blank` are accepted. Never supply private tokens in the URL. Firefox uses `--no-remote`; Chromium uses a dedicated `--user-data-dir`. Both use separate HOME and XDG directories, the nested display, and a private D-Bus session without keyring activation. This is not a filesystem sandbox. Browser desktop integrations may be unavailable. Don't store real passwords in these profiles.

Each engine has one persistent profile under `$XDG_DATA_HOME/agent-computer` (default `~/.local/share/agent-computer`) and one optional temporary profile owned by a transient systemd unit. Reopening a running profile is refused. `browser --temporary --stop` stops the temporary instance and removes its data; omit `--temporary` for the persistent instance. `browser --reset` moves an inactive persistent profile to a backup and prints its path. Use `--firefox` consistently for Firefox. Check `windows` after launch; success indicates process startup, not page readiness.

## Native desktop I/O

The CLI queries Hyprland over its Unix socket. AT-SPI loads on demand for accessibility commands; `doctor` checks the library without connecting to the accessibility bus. Nix pins the library path; other Linux installations use the system `libatspi.so.0`. Input uses the Wayland virtual keyboard and virtual pointer protocols. Private window capture uses `hyprland_toplevel_export_manager_v1`. Screen and region captures on the default nested display use `zwlr_screencopy_manager_v1`. The native paths share a single registry handshake and use shared memory. Opaque captures discard only the unused alpha byte before lossless RGB encoding. Compared with the earlier fast RGBA encoder, this typically reduces file size but costs more CPU time on large images. Visual diffs still support alpha. Foreground, multiple or scaled output captures and unsupported screen formats use `grim`. Repeated screen captures can be limited by the host's `misc.render_unfocused_fps`; the CLI never raises this global limit. On scaled displays, check the PNG dimensions against logical window geometry before using pixel coordinates as input. The native protocol and ABI code targets little-endian 64-bit Linux. `systemctl` still handles on-demand startup and `notify-send` handles human assistance.

## Semantic snapshots

```sh
agent-computer snapshot --window zenity --interactive
agent-computer fill 8 'Example'   # use the ID returned by your snapshot
agent-computer clear Search --window zenity
agent-computer snapshot --window zenity --diff
agent-computer press Confirm --window zenity
```

`--role`, `--find`, `--interactive` and `--json` (one record per line) filter or format snapshots. IDs refer to the latest snapshot, not tree indices. The private session caches names, roles, states and PID/object paths, not field values. A different scope replaces the baseline. Numeric targets are IDs. Actions re-read the tree and refuse stale, disabled and ambiguous targets. Fill and clear require editable text and verify readback. Arguments are visible to other processes: never pass credentials. `controls`, `read`, `press`, `fill`, `clear`, `snapshot` and `expect`/`wait` for text or controls accept `--window CLASS_OR_ADDRESS`. Scoping requires a unique PID and matching accessible window title; unsupported apps may need screenshots.

## License

[MIT](LICENSE). See [third-party notices](THIRD-PARTY-NOTICES) for additional copyright and license terms.
