"""Warm CLI benchmarks against one disposable nested display. Linux, Python 3."""
import argparse
import json
import os
from pathlib import Path
import platform
import resource
import shutil
import statistics
import subprocess
import tempfile
import time

from live import call, desktop


def sample(command, env, check):
    before = resource.getrusage(resource.RUSAGE_CHILDREN)
    start = time.perf_counter_ns()
    proc = subprocess.run(command, stdout=subprocess.PIPE, env=env, timeout=15, check=True)
    elapsed = (time.perf_counter_ns() - start) / 1e6
    after = resource.getrusage(resource.RUSAGE_CHILDREN)
    cpu_ms = (after.ru_utime + after.ru_stime - before.ru_utime - before.ru_stime) * 1000
    if not check(proc.stdout):
        raise RuntimeError(f'{command[0]}: benchmark operation failed')
    return elapsed, cpu_ms, len(proc.stdout)


def benchmark(options, directory):
    if options.starts:
        builds = {'candidate': options.binary}
        if options.baseline:
            builds['baseline'] = options.baseline
        starts = {key: [] for key in builds}
        for i in range(options.starts):
            for key in (list(builds) if i % 2 else reversed(builds)):
                start = time.perf_counter_ns()
                with desktop(builds[key]):
                    starts[key].append((time.perf_counter_ns() - start) / 1e6)
        for key, times in starts.items():
            print(json.dumps(dict(engine=key, operation='start + status', samples=len(times),
                                  median_ms=round(statistics.median(times), 2),
                                  p95_ms=round(sorted(times)[(len(times) * 95 - 1) // 100], 2))))
    start = time.perf_counter_ns()
    with desktop(options.binary) as cmd:
        startup = (time.perf_counter_ns() - start) / 1e6
        idle = json.loads(call(*cmd, 'status', '--json'))
        time.sleep(1)  # fixed CPU measurement interval, not UI synchronisation
        idle_cpu = json.loads(call(*cmd, 'status', '--json'))['cpu_ns'] - idle['cpu_ns']
        launch = time.perf_counter_ns()
        call(*cmd, 'launch', 'zenity', '--entry', '--title=Benchmark', '--text=Field', '--timeout=300')
        call(*cmd, 'wait', 'window', 'zenity', '--timeout', '10s')
        call(*cmd, 'focus', 'zenity')
        call(*cmd, 'wait', 'control', 'Field', '--window', 'zenity')
        launch_ms = (time.perf_counter_ns() - launch) / 1e6
        screen = json.loads(call(*cmd, 'monitors'))[0]
        print(json.dumps(dict(version=call(options.binary, '--version'), architecture=platform.machine(),
                              desktop_start_ms=round(startup, 2), app_ready_ms=round(launch_ms, 2),
                              idle_service_cpu_ms_per_second=round(idle_cpu / 1e6, 2),
                              resolution=[screen['width'], screen['height']], scale=screen['scale'],
                              samples=options.samples, service=json.loads(call(*cmd, 'status', '--json')))))
        engines = [('candidate', cmd, os.environ, [])]
        if options.baseline:
            engines.append(('baseline', [options.baseline, *cmd[1:]], os.environ, []))
        if options.reference:
            # The optional reference CLI's foreground is this test desktop, never
            # the physical session. Do not inherit display or credential variables.
            runtime = Path(os.environ['XDG_RUNTIME_DIR']) / ('a-' + cmd[-1])
            display, instance, bus, _ = (runtime / 'session').read_text().splitlines()
            if not display.startswith('wayland-') or '/' in display or not (runtime / display).is_socket():
                raise RuntimeError('Invalid private display')
            if instance == os.getenv('HYPRLAND_INSTANCE_SIGNATURE') or bus == os.getenv('DBUS_SESSION_BUS_ADDRESS'):
                raise RuntimeError('Refusing host display or bus')
            env = dict(HOME=str(directory), PATH=os.environ['PATH'], LANG='C.UTF-8', XDG_RUNTIME_DIR=str(runtime),
                       WAYLAND_DISPLAY=display, HYPRLAND_INSTANCE_SIGNATURE=instance, DBUS_SESSION_BUS_ADDRESS=bus)
            engines.append(('reference', [options.reference, 'computer'], env, ['--foreground', '--json']))
        image = directory / 'sample.png'
        window, = json.loads(call(*cmd, 'windows'))
        x, y = window['at']
        field_y = str(y + 130)

        def png(width, height):
            def check(_):
                with image.open('rb') as stream:
                    header = stream.read(24)
                return (header.startswith(b'\x89PNG\r\n\x1a\n') and
                        int.from_bytes(header[16:20], 'big') == width and
                        int.from_bytes(header[20:24], 'big') == height)
            return check

        operations = [(['--version'], lambda data: data.startswith(b'agent-computer ')),
                      (['windows'], lambda data: b'zenity' in data),
                      (['windows', '--compact'], lambda data: json.loads(data)[0]['class'] == 'zenity'),
                      (['snapshot', '--window', 'zenity'], lambda data: b'Field' in data),
                      (['controls', '--window', 'zenity'], lambda data: b'Field' in data),
                      (['screenshot', '--region', '0,0,320,240', '--out', str(image)], png(320, 240)),
                      (['screenshot', '--window', 'zenity', '--out', str(image)], png(*window['size'])),
                      (['screenshot', '--out', str(image)], png(screen['width'], screen['height'])),
                      (['key', 'BackSpace'], lambda _: True),
                      (['type', 'The quick brown fox jumps over the lazy dog.'], lambda _: True),
                      (['move', str(x + 60), field_y], lambda _: True),
                      (['drag', str(x + 180), field_y, str(x + 42), field_y], lambda _: True)]
        for args, check in operations:
            for name, prefix, env, flags in engines:
                if '--compact' in args and name != 'candidate':
                    continue
                if name == 'reference' and args[0] in ('--version', 'snapshot'):
                    continue
                if name == 'reference' and args[0] == 'drag':
                    flags = [*flags, '--steps', '16']
                if args[0] == '--version':
                    prefix = prefix[:1]
                runs = []
                for _ in range(options.samples + 1):
                    image.unlink(missing_ok=True)
                    if args[0] in ('type', 'key', 'move', 'drag'):
                        call(*cmd, 'expect', 'focused', 'zenity')
                    if args[0] == 'type':
                        call(*cmd, 'clear', 'Field', '--window', 'zenity')
                    if args[0] in ('key', 'drag'):
                        call(*cmd, 'fill', 'Field', 'fixture', '--window', 'zenity')
                        call(*cmd, 'key', 'End')
                    if args[0] == 'move':
                        call(*cmd, 'move', str(x + 180), field_y)
                    runs.append(sample(prefix + args + flags, env, check))
                    # Validate the actual effects outside the timed interval.
                    if args[0] == 'move':
                        pos = json.loads(call(*cmd, 'run', 'hyprctl', '-j', 'cursorpos'))
                        if (pos['x'], pos['y']) != (int(args[1]), int(args[2])):
                            raise RuntimeError(f'{name}: pointer missed target')
                    if args[0] in ('type', 'key', 'drag'):
                        if args[0] == 'drag':
                            call(*cmd, 'type', 'replaced')
                        expected = {'type': args[1], 'key': 'fixtur', 'drag': 'replaced'}[args[0]]
                        call(*cmd, 'wait', 'text', expected, '--window', 'zenity')
                        values = [json.loads(line) for line in call(*cmd, 'read', '--window', 'zenity').splitlines()]
                        if ['text', 'Field', expected] not in values:
                            raise RuntimeError(f'{name}: {args[0]} did not produce the expected text')
                times, cpu, sizes = zip(*runs[1:])
                # Direct wait4 includes Python's pre-exec high-water mark. Measure
                # process RSS separately with the smaller GNU time driver.
                image.unlink(missing_ok=True)
                rss = directory / 'rss'
                sample(['time', '-o', str(rss), '-f', '%M', *prefix, *args, *flags], env, check)
                operation = 'windows --compact' if '--compact' in args else args[0]
                if args[0] == 'screenshot':
                    operation += ' ' + {'--region': 'region', '--window': 'window', '--out': 'display'}[args[1]]
                print(json.dumps(dict(engine=name, operation=operation, median_ms=round(statistics.median(times), 2),
                                      binary_bytes=Path(shutil.which(prefix[0])).stat().st_size,
                                      png_bytes=image.stat().st_size if args[0] == 'screenshot' else None,
                                      p95_ms=round(sorted(times)[(len(times) * 95 - 1) // 100], 2),
                                      median_cpu_ms=round(statistics.median(cpu), 2), rss_kib=int(rss.read_text()),
                                      median_stdout_bytes=statistics.median(sizes))))
        # Alternate order and input values so a stale field cannot pass the wait.
        timings = {'separate': [], 'sequence': []}
        for i in range(options.samples + 1):
            for mode in (list(timings) if i % 2 else reversed(timings)):
                text = f'{mode}-{i}-verified'
                steps = [['fill', 'Field', 'sample', '--window', 'zenity'],
                         ['key', 'ctrl+a', '--window', 'zenity'],
                         ['type', text, '--window', 'zenity'],
                         ['wait', 'text', text, '--window', 'zenity'],
                         ['expect', 'focused', 'zenity']]
                start = time.perf_counter_ns()
                if mode == 'sequence':
                    call(*cmd, 'sequence', json.dumps(steps))
                else:
                    for step in steps:
                        call(*cmd, *step)
                timings[mode].append((time.perf_counter_ns() - start) / 1e6)
                if ['text', 'Field', text] not in [json.loads(line) for line in call(*cmd, 'read', '--window', 'zenity').splitlines()]:
                    raise RuntimeError(f'{mode}: unexpected field contents')
        for mode, times in timings.items():
            print(json.dumps(dict(engine='candidate', operation=mode, steps=5,
                                  median_ms=round(statistics.median(times[1:]), 2),
                                  p95_ms=round(sorted(times[1:])[(options.samples * 95 - 1) // 100], 2))))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('binary')
    parser.add_argument('--baseline', help='Previous agent-computer binary with named session support')
    parser.add_argument('--reference', help='Optional trusted reference CLI with computer VERB --foreground --json syntax')
    parser.add_argument('--samples', type=int, default=20)
    parser.add_argument('--starts', type=int, default=0, choices=range(21), metavar='0..20',
                        help='Also time fresh session startup and readiness verification per build')
    options = parser.parse_args()
    if not 1 <= options.samples <= 100 or not shutil.which('zenity'):
        parser.error('requires 1–100 samples and zenity on PATH')
    with tempfile.TemporaryDirectory() as tmp:
        benchmark(options, Path(tmp))
