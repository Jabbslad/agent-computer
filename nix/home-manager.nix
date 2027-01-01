{
  config,
  lib,
  pkgs,
  ...
}:
let
  cfg = config.programs.agent-computer;
  inherit (lib)
    mkEnableOption
    mkIf
    mkOption
    types
    ;
in
{
  options.programs.agent-computer = {
    enable = mkEnableOption "the private Hyprland agent desktop";
    package = mkOption {
      type = types.package;
      default = pkgs.callPackage ./package.nix { };
      defaultText = lib.literalExpression "pkgs.callPackage ./package.nix { }";
      description = "The agent-computer package to use.";
    };
    keyboard = mkOption {
      type = types.strMatching "[a-zA-Z0-9_,+-]+";
      default = "us";
      description = "XKB keyboard layout for the nested compositor.";
    };
  };

  config = mkIf cfg.enable {
    home.packages = [ cfg.package ];
    home.file.".agents/skills/agent-computer/SKILL.md".source =
      "${cfg.package}/share/agent-computer/SKILL.md";
    xdg.configFile."systemd/user/agent-computer.service".source =
      "${cfg.package}/share/systemd/user/agent-computer.service";
    xdg.configFile."systemd/user/agent-computer.service.d/keyboard.conf".text = ''
      [Service]
      Environment=AGENT_KEYBOARD=${cfg.keyboard}
    '';
    wayland.windowManager.hyprland.extraConfig = mkIf config.wayland.windowManager.hyprland.enable (
      lib.mkAfter (builtins.readFile ../config/host.lua)
    );
  };
}
