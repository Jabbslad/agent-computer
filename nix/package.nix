{
  lib,
  stdenv,
  fetchurl,
  clang,
  lld,
  patchelf,
  at-spi2-core,
  glib,
  dbus,
  bubblewrap,
  grim,
  ffmpeg-headless,
  wf-recorder,
  hyprland,
  libnotify,
  systemd,
  libxkbcommon,
  libpng,
}:
let
  version = "0.0.30";
  arm = stdenv.hostPlatform.isAarch64;
  arch = if arm then "arm64" else "x86_64";
  blood = fetchurl {
    url = "https://github.com/anomalyco/blood/releases/download/v${version}/blood-${version}-linux-${arch}.tar.gz";
    hash =
      if arm then
        "sha256-23VckSod5UFSuhy3vrzAz3JmNWQW308p5lDfO66Wo4c="
      else
        "sha256-Y0cJpd89zqC2kirW1IxCbP6SmH8UV8ShPmeKtJFc8as=";
  };
  tools = lib.makeBinPath [
    dbus
    bubblewrap
    grim
    ffmpeg-headless
    wf-recorder
    hyprland
    libnotify
    systemd
  ];
  libraries = [
    at-spi2-core
    glib
    libxkbcommon
    libpng
  ];
in
stdenv.mkDerivation {
  pname = "agent-computer";
  version = "1.2.0";
  passthru.bloodArchive = blood;
  outputs = [
    "out"
    "testRunner"
  ];
  src = ../.;
  buildInputs = libraries;
  nativeBuildInputs = [
    clang
    lld
    patchelf
  ];
  buildPhase = ''
    export HOME=$TMPDIR BLOOD_CPU=generic BLOOD_JOBS=$NIX_BUILD_CORES
    mkdir ../compiler
    tar -xzf ${blood} -C ../compiler
    patchelf --set-interpreter ${stdenv.cc.bintools.dynamicLinker} ../compiler/blood
    substituteInPlace src/spi.blood --replace-fail 'c"libatspi.so.0"' 'c"${at-spi2-core}/lib/libatspi.so.0"'
    substituteInPlace src/doctor.blood \
      --replace-fail 'TOOL_PATH: str = ""' 'TOOL_PATH: str = "${tools}:${at-spi2-core}/libexec"'
    export NIX_LDFLAGS="$NIX_LDFLAGS -rpath ${lib.makeLibraryPath libraries}"
    ../compiler/blood lint
    (cd tests && ../../compiler/blood lint)
    make BLOOD="$TMPDIR/compiler/blood" agent-computer agent-computer-tests
  '';
  doCheck = true;
  checkPhase = ''
    (cd tests && ../../compiler/blood test --offline --engine native)
    export XDG_RUNTIME_DIR=$(mktemp -d) XDG_DATA_DIRS=${at-spi2-core}/share
    ${dbus}/bin/dbus-run-session --config-file=${dbus}/share/dbus-1/session.conf -- bash -ec '
      ${at-spi2-core}/libexec/at-spi2-registryd &
      trap "kill $!" EXIT
      ../compiler/blood test --offline --engine native
    '
  '';
  installPhase = ''
    install -Dm755 agent-computer-tests "$testRunner/bin/agent-computer-tests"
    make install BLOOD=../compiler/blood PREFIX="$out" SPI_DATA=${at-spi2-core}/share
  '';
  doInstallCheck = true;
  installCheckPhase = ''
    # Pure compositor commands must not eagerly load the accessibility stack.
    if patchelf --print-needed $out/bin/agent-computer | grep -q '^libatspi'; then exit 1; fi
    grep -F "version: \"$version\"" package.blood tests/package.blood
    "$testRunner/bin/agent-computer-tests" smoke "$out/bin/agent-computer" "$version"
  '';
  meta = {
    mainProgram = "agent-computer";
    description = "On-demand nested Hyprland desktop for coding agents";
    license = lib.licenses.mit;
    platforms = [
      "x86_64-linux"
      "aarch64-linux"
    ];
  };
}
