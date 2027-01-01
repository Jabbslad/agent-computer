"""Opt-in live checks. Creates and stops only fresh, disposable named desktops."""
import argparse
import json
import os
from pathlib import Path
import secrets
import shutil
import socket
import subprocess
import sys
import tempfile
from contextlib import contextmanager


def call(*args, code=0):
    result = subprocess.run(args, text=True, capture_output=True, timeout=35)
    if result.returncode != code:
        raise RuntimeError(f'{args[0]}: expected {code}, got {result.returncode}: {result.stderr[-1000:]}')
    return result.stdout.strip()


@contextmanager
def desktop(binary, *options):
    name = 'q' + secrets.token_hex(3)
    root = Path(os.environ['XDG_RUNTIME_DIR']) / ('a-' + name)
    if root.exists() or root.with_suffix('.policy').exists():
        raise RuntimeError('Disposable name already in use')
    cmd = [binary, '--session', name]
    call(*cmd, 'start', *options)
    try:
        status = json.loads(call(*cmd, 'status', '--json'))
        assert status['state'] == 'active' and status['workspace'] == 'agent-' + name
        yield cmd
    finally:
        call(*cmd, 'stop')
        assert not root.exists(), 'session not cleaned up'


# No real credentials, personal files or external servers are used in the probe.
PROBE = '''
import os, socket, sys
from pathlib import Path
assert os.environ['HOME'] == '/home/agent'
assert not {'EXA_API_KEY','SSH_AUTH_SOCK','DBUS_SESSION_BUS_ADDRESS','HYPRLAND_INSTANCE_SIGNATURE'} & os.environ.keys()
assert Path('/run/agent/wayland-0').is_socket()
assert not Path('/dev/dri').exists()
for path in sys.argv[1:]:
    assert not Path(path).exists(), path
assert Path('/projects/0/in').read_text() == 'fixture'
assert not Path('/projects/0/link').exists()
try:
    Path('/projects/0/in').write_text('bad')
except OSError:
    pass
else:
    raise AssertionError('read-only mount is writable')
Path('/projects/1/out').write_text('ok')
assert os.listdir('/home/agent') == []
Path('/home/agent/transient').touch()
assert len(socket.if_nameindex()) == 1
print('restricted')
'''


def security(binary, tmp):
    call(binary, 'doctor', '--security')
    ro, rw = tmp / 'ro', tmp / 'rw'
    ro.mkdir()
    rw.mkdir()
    (ro / 'in').write_text('fixture')
    private = [tmp / name for name in ['.ssh/id_test', 'browser/Cookies', 'credential']]
    for file in private:
        file.parent.mkdir(exist_ok=True)
        file.write_text('synthetic only')
    (ro / 'link').symlink_to(private[0])
    runtime = Path(os.environ['XDG_RUNTIME_DIR'])
    hidden = [*private, runtime / 'bus', runtime / os.environ['WAYLAND_DISPLAY'], Path('/proc') / str(os.getpid())]
    os.environ['EXA_API_KEY'] = 'synthetic-only'
    with socket.socket() as listener:
        listener.bind(('127.0.0.1', 0))
        listener.listen()
        port = str(listener.getsockname()[1])
        connect = 'import socket,sys; s=socket.socket(); s.settimeout(1); print(s.connect_ex(("127.0.0.1",int(sys.argv[1]))) == 0)'
        with desktop(binary, '--sandbox', '--read-only', ro, '--read-write', rw) as cmd:
            policy = json.loads(call(*cmd, 'permissions', '--json'))
            assert policy['mode'] == 'sandbox' and not policy['network']
            run = [*cmd, 'run', '--require-sandbox', sys.executable, '-I', '-c']
            for _ in range(2):
                assert call(*run, PROBE, *hidden) == 'restricted'
            assert call(*run, connect, port) == 'False'
            assert (rw / 'out').read_text() == 'ok' and (ro / 'in').read_text() == 'fixture'
            call(*cmd, 'browser', '--temporary', code=7)
            call(*cmd, 'launch', '--require-sandbox', 'zenity', '--info', '--text=Sandbox', '--timeout=10')
            call(*cmd, 'wait', 'window', 'zenity')
            call(*cmd, 'key', 'Escape', '--window', 'zenity')
            call(*cmd, 'wait', 'gone', 'zenity')
            call(*cmd, 'start', '--sandbox', '--network', code=1)
            # Replacing a grant after setup must not widen it.
            ro.rename(tmp / 'moved')
            ro.symlink_to(tmp)
            call(*run, 'print("unexpected")', code=7)
        with desktop(binary, '--sandbox', '--network') as cmd:
            assert call(*cmd, 'run', '--require-sandbox', sys.executable, '-I', '-c', connect, port) == 'True'
    print('Sandbox checks passed')


def gui(binary, tmp, repeat):
    zenity = shutil.which('zenity')
    if not zenity:
        raise RuntimeError('zenity is required for live checks')
    with desktop(binary) as one, desktop(binary) as two:
        call(*one, 'run', '--require-sandbox', 'true', code=6)
        for cmd in [one, two]:
            call(*cmd, 'launch', 'wl-copy', '--foreground', cmd[-1])
        for cmd in [one, two]:
            assert call(*cmd, 'run', 'wl-paste', '-n') == cmd[-1]
        call(*one, 'launch', zenity, '--entry', '--title=Live check', '--text=Field', '--ok-label=Finish', '--timeout=60')
        call(*one, 'wait', 'window', 'zenity', '--timeout', '10s')
        call(*one, 'focus', 'zenity')
        call(*one, 'expect', 'focused', 'zenity')
        call(*one, 'wait', 'focused', 'zenity', '--timeout', '1s')
        call(*two, 'expect', 'window', 'zenity', '--not')
        call(*one, 'wait', 'control', 'Finish', '--window', 'zenity')
        rows = call(*one, 'snapshot', '--interactive', '--json', '--window', 'zenity').splitlines()
        field, = [r for r in (json.loads(line)['control'] for line in rows) if 'editable' in r['states']]
        for index in range(repeat):
            text = f'check-{index}-done'
            call(*one, 'fill', str(field['id']), 'sample')
            call(*one, 'key', 'ctrl+a', '--window', 'zenity')
            call(*one, 'type', text, '--window', 'zenity')
            call(*one, 'wait', 'text', text, '--window', 'zenity')
            values = [json.loads(line) for line in call(*one, 'read', '--window', 'zenity').splitlines()]
            assert ['text', 'Field', text] in values, 'Unexpected field contents'
            call(*two, 'expect', 'text', text, '--not')
        print(f'{repeat} verified fill/select/type cycles passed')
        image = tmp / 'test.png'
        call(*one, 'screenshot', '--window', 'zenity', '--out', image)
        assert image.stat().st_mode & 0o777 == 0o600
        assert json.loads(call(binary, 'compare', image, image))['changed'] == 0
        call(*one, 'screenshot', '--out', image, code=1)
        call(*two, 'resize', '1280', '720', '--scale', '1.25')
        screen, = json.loads(call(*two, 'monitors'))
        assert (screen['width'], screen['height'], screen['scale']) == (1280, 720, 1.25)
        call(*two, 'resize', 'reset')
        call(*one, 'press', 'Finish', '--window', 'zenity')
        call(*one, 'wait', 'gone', 'zenity')
        call(*one, 'fill', str(field['id']), 'expired', code=3)
        assert json.loads(call(*two, 'wait', 'window', 'zenity', '--timeout', '100ms', '--json', code=5))['status'] == 'timeout'
        call(*two, '--foreground', 'click', '1', '2', code=2)
    print('Desktop, clipboard and GUI checks passed')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('binary')
    parser.add_argument('--repeat', type=int, choices=range(1, 101), metavar='1..100', default=1)
    opts = parser.parse_args()
    if not __debug__:
        raise RuntimeError('Assertions must be enabled')
    with tempfile.TemporaryDirectory(dir='/tmp') as directory:
        security(opts.binary, Path(directory))
        gui(opts.binary, Path(directory), opts.repeat)
