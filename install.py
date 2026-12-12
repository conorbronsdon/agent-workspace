#!/usr/bin/env python3
"""Copy selected skills and their state guide. Never replace project files."""
import argparse
from pathlib import Path
import sys


ROOT = Path(__file__).resolve().parent
SKILLS = sorted(p.parent.name for p in (ROOT / 'skills').glob('*/SKILL.md'))


def sources(destination, names, state):
    for name in names:
        skill = ROOT / 'skills' / name
        for src in sorted(skill.rglob('*')):
            if src.is_file() and '__pycache__' not in src.parts and src.suffix != '.pyc':
                yield src, destination / name / src.relative_to(skill), False
        yield ROOT / 'docs/state-model.md', destination / name / 'docs/state-model.md', False
    if state:
        for src in sorted((ROOT / 'templates').glob('*.md')):
            yield src, state / src.name, True


def install(destination, names, state=None, dry_run=False):
    pending = {}
    conflicts = []
    for source, target, template in sources(destination, names, state):
        for parent in target.parents:
            if parent.exists() and not parent.is_dir():
                raise ValueError(f'Expected directory at {parent}')
        data = source.read_bytes()
        if target.is_symlink() or (target.exists() and not target.is_file()):
            conflicts.append(target)
        elif target.exists():
            if template:
                print(f'keep existing state  {target}')
            elif target.read_bytes() == data:
                print(f'unchanged  {target}')
            else:
                conflicts.append(target)
        else:
            pending[target] = data
    if conflicts:
        raise ValueError('Review existing files before installing:\n' +
                         '\n'.join(map(str, conflicts)))
    for target, data in pending.items():
        if dry_run:
            print(f'would create  {target}')
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open('xb') as stream:
            stream.write(data)
        print(f'created  {target}')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--dest', type=Path, required=True, help='skills directory')
    parser.add_argument('--state-dir', type=Path, help='bootstrap missing state templates here')
    parser.add_argument('--dry-run', action='store_true')
    parser.add_argument('skills', nargs='*', help='default all: ' + ', '.join(SKILLS))
    args = parser.parse_args()
    unknown = sorted(set(args.skills) - set(SKILLS))
    if unknown:
        parser.error('unknown skills: ' + ', '.join(unknown))
    try:
        install(args.dest, sorted(set(args.skills)) or SKILLS, args.state_dir, args.dry_run)
    except (ValueError, OSError) as error:
        print(error, file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
