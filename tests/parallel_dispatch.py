"""Native smoke tests for the standalone numerical dispatch benchmark."""
from pathlib import Path
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'bench'))
from measure_parallel import TRIALS, checksum, parse_output


def main(binary):
    for n in (1, 37, 257):
        for workers in (1, 2, 4):
            result = subprocess.run([binary, str(n), str(workers), str(TRIALS)],
                                    check=True, text=True, capture_output=True, timeout=30)
            assert not result.stderr, result.stderr
            values = parse_output(result.stdout)
            assert values['checksum'] == checksum(n)
            # Resource failures before dispatch may legitimately choose serial.
            assert values['actual_workers'] in (1, workers)
            assert len(values['steady_ns']) == TRIALS
            assert min(values['steady_ns']) >= 0
    for args in ([], ['0', '1', '1'], ['1', '0', '1'],
                 ['1', '33', '1'], ['1', '1', '0'], ['1x', '1', '1'],
                 ['10000001','1','1'], ['1','1','1001']):
        result = subprocess.run([binary,*args], capture_output=True, timeout=30)
        assert result.returncode == 2 and not result.stdout and not result.stderr, args
    print('PASS nine full-output dispatch cases and eight rejected argument cases')


if __name__ == '__main__':
    main(sys.argv[1])
