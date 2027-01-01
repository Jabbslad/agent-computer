# agent-computer

A command-line desktop for coding agents on Hyprland. The first GUI command starts a nested Hyprland instance on the `special:agent` workspace. It has a separate Wayland socket, pointer, keyboard focus, clipboard and D-Bus session. Show it to help, then hide it without closing its applications. No agent-specific extension or always-running automation daemon is required.

**This is input separation, not a security sandbox.** Programs run as your user, can access your files and hardware, and may connect to existing app instances. Use a fresh browser profile and never send credentials via arguments. The host rule matches Aquamarine's default class and title, so another nested Hyprland with the same identity can also land on the agent workspace.

## Requirements

- Linux with systemd user services, a running Hyprland 0.57+ Lua session, and GPU support for nested Wayland rendering. The user manager must have `WAYLAND_DISPLAY` in its environment. No fallback to the user's display on startup failure.
- Hyprland and `hyprctl`, D-Bus (`dbus-run-session`, `dbus-update-activation-environment`), `grim`, `wtype`, `wlrctl`, `notify-send`, GLib and AT-SPI 2 including `at-spi2-registryd`. The Nix package supplies these tools, but does not install a host compositor session.
- Native x86-64 and ARM64 Linux flake outputs. Use a native builder for each architecture.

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

## Other Linux distributions

Install the runtime requirements above and the development libraries for AT-SPI 2 and GLib. Build with GNU Make, [Blood 0.0.30](https://github.com/anomalyco/blood/releases/tag/v0.0.30), Clang and LLD. Blood is only needed at build time.

```sh
make
make install PREFIX="$HOME/.local"
systemctl --user daemon-reload
```

Put `~/.local/bin` on your PATH. Load `~/.local/share/agent-computer/host.lua` in the host Hyprland config and add the keybinding above. For example, `dofile(os.getenv("HOME") .. "/.local/share/agent-computer/host.lua")`. Install the skill in your agent's discovery directory if desired. Set `Environment=AGENT_KEYBOARD=gb` under `[Service]` in a user unit override to change the default US layout. No `systemctl enable` is needed. For distro packaging use `make install PREFIX=/usr DESTDIR=...`.

## Try it

```sh
agent-computer doctor                 # checks prerequisites without starting a desktop
agent-computer monitors               # starts the service and returns JSON
agent-computer launch ghostty --gtk-single-instance=false
agent-computer windows
agent-computer show
agent-computer hide
agent-computer screenshot             # prints the path to a private PNG
agent-computer controls               # accessible role/name pairs
agent-computer --help
```

`controls`, `read` and `press LABEL` use the nested accessibility bus. Some apps do not expose a tree; use screenshots and `click X Y` instead. Window screenshots crop visible pixels and can include overlapping content. `--foreground` permits only `windows`, `monitors`, `layers` and `screenshot` on the live session. Ask before inspecting it. Remove screenshots after review.

The desktop survives the agent exiting. `agent-computer stop` closes it and its managed apps; save work first. For startup failures see `journalctl --user -u agent-computer.service -b`. `doctor` doesn't test GPU buffer sharing, verify a keybinding, or guarantee that a particular app supports accessibility.

## License

[MIT](LICENSE). See [third-party notices](THIRD-PARTY-NOTICES) for additional copyright and license terms.
