{
  description = "An on-demand Hyprland desktop for coding agents";
  inputs.nixpkgs.url = "github:NixOS/nixpkgs/nixos-unstable";

  outputs =
    { self, nixpkgs }:
    let
      eachSystem = nixpkgs.lib.genAttrs [
        "x86_64-linux"
        "aarch64-linux"
      ];
    in
    {
      packages = eachSystem (system: {
        default = nixpkgs.legacyPackages.${system}.callPackage ./nix/package.nix { };
      });
      checks = eachSystem (system: {
        inherit (self.packages.${system}) default;
      });
      devShells = eachSystem (
        system:
        let
          pkgs = nixpkgs.legacyPackages.${system};
        in
        {
          tests = pkgs.mkShellNoCC {
            packages = with pkgs; [
              self.packages.${system}.default.testRunner
              zenity
              wl-clipboard
              libxkbcommon
            ];
          };
        }
      );
      homeManagerModules.default = import ./nix/home-manager.nix;
    };
}
