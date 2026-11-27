"""Execute the real two-provider EGOR smoke test; no fabricated data."""
import json
import subprocess
import sys


def main():
    cmd = [sys.executable, '-m', 'litsearch', 'search', 'ethylene glycol oxidation',
           'nickel', 'cobalt', '--from-year', '2018', '--refresh',
           '--sources', 'both', '--limit', '30', '--require-all-sources',
           '--out', 'results/egor', '--format', 'all']
    proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
    print(proc.stdout, end='')
    if proc.stderr:
        print(proc.stderr, file=sys.stderr, end='')
    try:
        outcome = json.loads(proc.stdout)
    except json.JSONDecodeError:
        print('FAIL: command did not produce a JSON summary', file=sys.stderr)
        return 1
    contributions = outcome.get('in_result', {})
    ok = (proc.returncode == 0 and
          contributions.get('openalex', 0) > 0 and
          contributions.get('semantic_scholar', 0) > 0)
    print('PASS: both live providers contributed' if ok else
          'FAIL: no confirmed results from both live providers', file=sys.stderr)
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())
