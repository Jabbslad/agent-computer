<div align="center">

<img src="docs/agent-computer.svg" width="760" alt="Agent Computer — a little computer presses the big red button marked DO NOT PRESS. Test passed.">

**Your agent gets a whole desktop. You get your mouse back.**

[Get started](#get-started) · [Push the button](#push-the-button) · [Guide](GUIDE.md) · [Agent skill](skills/agent-computer/SKILL.md)

</div>

> **Me:** Make the battery panel smaller.<br>
> **Agent:** Done. The build passes.<br>
> **Me:** Great. Does **100%** still fit?

That’s why I built `agent-computer`. It gives your agent a second [Hyprland](https://hypr.land/) desktop inside yours, with its own pointer, keyboard focus and clipboard. It can launch the real app, poke at the UI and bring back screenshots while you carry on typing.

Want to see what it’s up to? `agent-computer show`. Back to work? `agent-computer hide`.

## Get started

On Linux with Hyprland 0.57+ and systemd, [install with Home Manager](GUIDE.md#nix-and-home-manager) or [build from source](GUIDE.md#build-from-source). Then hand your coding agent [the skill](skills/agent-computer/SKILL.md) and try this:

```text
Run the app on your desktop at 1280×720. Find the first label that
gets cut off. Fix it and show me the before and after screenshots.
```

## Push the button

You’ll need [Zenity](https://gitlab.gnome.org/GNOME/zenity). On NixOS, run `nix shell nixpkgs#zenity` first. Then launch the dialog in a fresh session called `demo`:

```sh
agent-computer --session demo launch zenity --info \
  --text='Do not press this button.' --ok-label='Press me' &&
agent-computer --session demo wait control 'Press me' --window zenity --timeout 10s
```

<p align="center">
  <img src="docs/forbidden-button.png" width="300" alt="The actual Zenity dialog on the agent desktop. Its only button says Press me.">
</p>

Once the wait succeeds, press it. The dialog closes, so rerun the launch step before each attempt.

```sh
agent-computer --session demo press 'Press me' --window zenity --expect-gone zenity
```

If the dialog stays open, the command fails. If it disappears, congratulations. You’ve written a GUI test and disobeyed a computer.

Clean up with `agent-computer stop --session demo`.

> [!NOTE]
> Separate desktops, same Linux account. Apps can access your files by default. Read about [restricted launches](GUIDE.md#restricted-launches) before running untrusted code.

Written in [Blood](https://github.com/anomalyco/blood), right down to the [benchmarks](https://github.com/Jabbslad/agent-computer/blob/main/tests/benchmark.blood). [MIT](LICENSE) · [Third-party notices](THIRD-PARTY-NOTICES)
