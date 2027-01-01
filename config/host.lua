-- Keep the nested Aquamarine output rendering on the hidden workspace.
hl.window_rule({
  name = "agent-desktop",
  match = { class = "^aquamarine$", title = "^aquamarine - WAYLAND-1$" },
  workspace = "special:agent silent",
  no_initial_focus = true,
  focus_on_activate = false,
  render_unfocused = true,
})
