<div align="center">

# agent-computer

**Give your coding agent a desktop. Keep your mouse.**

[Get started](#get-started) · [Guide](GUIDE.md) · [Agent skill](skills/agent-computer/SKILL.md) · [Blood](https://blood-lang.org)

</div>

## Why I built it

“Make my battery panel smaller” sounds like an easy job for a coding agent. It can edit the code and tell me the build passed. But does **100%** still fit?

I wanted the agent to check for itself. Preferably while I was still typing.

`agent-computer` gives it a second [Hyprland](https://hypr.land/) desktop with its own windows, pointer, keyboard focus and clipboard. It can run the real app, click around, take screenshots and check its work. You can pop in to help, then hide the whole thing and get back to yours.

## Get started

You’ll need Linux, Hyprland 0.57+ and systemd. [Install with Home Manager](GUIDE.md#nix-and-home-manager) or [build from source](GUIDE.md#build-from-source).

Any agent that can run terminal commands and view images can use it. Give yours [the skill](skills/agent-computer/SKILL.md) and a task:

```text
Run the app on your own desktop. Make the settings panel more compact.
Check that all the labels still fit and show me before and after screenshots.
```

## The forbidden button

Try it yourself with [Zenity](https://gitlab.gnome.org/GNOME/zenity) in a fresh session called `demo`:

```sh
agent-computer --session demo launch zenity --info \
  --text='Do not press this button.' --ok-label='Press me'
agent-computer --session demo wait control 'Press me'
agent-computer --session demo snapshot --interactive
```

<p align="center">
  <img src="docs/forbidden-button.png" width="300" alt="A dialog says Do not press this button. Its only button says Press me.">
</p>

The dialog opens on the agent’s desktop. The snapshot lists the button by name. You know what to do.

```sh
agent-computer --session demo press 'Press me' --expect-gone zenity
```

That last command fails if the dialog stays open. No guessed coordinates. No `sleep 3`.

Clean up with `agent-computer stop --session demo`.

> [!NOTE]
> Separate desktops still share your Linux account. Apps can access your files by default. See [restricted launches](GUIDE.md#restricted-launches) before running untrusted code.

Written in [Blood](https://github.com/anomalyco/blood), right down to the [tests and benchmarks](https://github.com/Jabbslad/agent-computer/tree/main/tests). [MIT licensed](LICENSE) · [Third-party notices](THIRD-PARTY-NOTICES)
