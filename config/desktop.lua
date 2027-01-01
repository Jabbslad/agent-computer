-- Minimal nested session: no host autostart, clipboard manager or XWayland.
hl.config({
  animations = { enabled = false },
  input = { kb_layout = os.getenv("AGENT_KEYBOARD") or "us", accel_profile = "flat" },
  xwayland = { enabled = false },
  misc = { disable_hyprland_logo = true, disable_splash_rendering = true },
})
hl.monitor({ output = "", mode = "preferred", position = "auto", scale = 1, bitdepth = 8 })

hl.on("hyprland.start", function()
  local path = os.getenv("XDG_RUNTIME_DIR") .. "/session"
  local f = assert(io.open(path .. ".tmp", "w"))
  for _, key in ipairs({ "WAYLAND_DISPLAY", "HYPRLAND_INSTANCE_SIGNATURE", "DBUS_SESSION_BUS_ADDRESS" }) do
    f:write(assert(os.getenv(key)), "\n")
  end
  if os.getenv("AGENT_NAMED_DESKTOP") == "1" then
    local stat = assert(io.open("/proc/self/stat"))
    f:write(assert(stat:read("*n")), "\n")
    stat:close()
  end
  f:close()
  assert(os.rename(path .. ".tmp", path))
end)

hl.on("monitor.removed", function(m)
  if m and m.name ~= "FALLBACK" then
    hl.timer(function() hl.dispatch(hl.dsp.exit()) end, { type = "oneshot", timeout = 1 })
  end
end)
