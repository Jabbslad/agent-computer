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
    with desktop(options.binary) as cmd:
        call(*cmd, 'launch', 'zenity', '--entry', '--title=Benchmark', '--text=Field', '--timeout=180')
        call(*cmd, 'wait', 'window', 'zenity', '--timeout', '10s')
        call(*cmd, 'focus', 'zenity')
        call(*cmd, 'wait', 'control', 'Field', '--window', 'zenity')
        screen = json.loads(call(*cmd, 'monitors'))[0]
        print(json.dumps(dict(version=call(options.binary, '--version'), architecture=platform.machine(),
                              resolution=[screen['width'], screen['height']], scale=screen['scale'],
                              samples=options.samples, service=json.loads(call(*cmd, 'status', '--json')))))
        engines = [('candidate', cmd, os.environ, [])]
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
        operations = [(['windows'], lambda data: b'zenity' in data),
                      (['controls', '--window', 'zenity'], lambda data: b'Field' in data),
                      (['screenshot', '--region', '0,0,320,240', '--out', str(image)],
                       lambda _: image.read_bytes()[:8] == b'\x89PNG\r\n\x1a\n'),
                      (['key', 'End'], lambda _: True)]
        for args, check in operations:
            for name, prefix, env, flags in engines:
                runs = []
                for _ in range(options.samples + 1):
                    image.unlink(missing_ok=True)
                    runs.append(sample(prefix + args + flags, env, check))
                times, cpu, sizes = zip(*runs[1:])
                # Direct wait4 includes Python's pre-exec high-water mark. Measure
                # process RSS separately with the smaller GNU time driver.
                image.unlink(missing_ok=True)
                rss = directory / 'rss'
                sample(['time', '-o', str(rss), '-f', '%M', *prefix, *args, *flags], env, check)
                print(json.dumps(dict(engine=name, operation=args[0], median_ms=round(statistics.median(times), 2),
                                      p95_ms=round(sorted(times)[(len(times) * 95 - 1) // 100], 2),
                                      median_cpu_ms=round(statistics.median(cpu), 2), rss_kib=int(rss.read_text()),
                                      median_stdout_bytes=statistics.median(sizes))))
        call(*cmd, 'expect', 'focused', 'zenity')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('binary')
    parser.add_argument('--reference', help='Optional trusted reference CLI with computer VERB --foreground --json syntax')
    parser.add_argument('--samples', type=int, default=20)
    options = parser.parse_args()
    if not 1 <= options.samples <= 100 or not shutil.which('zenity'):
        parser.error('requires 1–100 samples and zenity on PATH')
    with tempfile.TemporaryDirectory() as tmp:
        benchmark(options, Path(tmp))
