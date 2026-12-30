"""Run the documented session-log naming in parallel worktrees, then merge them."""
import datetime
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
TODAY = datetime.date.today().isoformat()


def log_name(skill):
    """Name a new log the way the skill says to."""
    text = (ROOT / 'skills' / skill / 'SKILL.md').read_text(encoding='utf-8')
    commands = [b for b in re.findall(r'```bash\n(.*?)```', text, re.S) if '.md"' in b]
    if not commands:  # the old layout: a fixed name per day
        return re.search(r'`<sessions_dir>/(\{TODAY\}\.md)`', text)[1].format(TODAY=TODAY)
    command, = commands
    return subprocess.run(['bash', '-c', command], check=True, capture_output=True,
                          text=True).stdout.strip()


class SessionLogTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.repo = self.root / 'repo'
        self.env = dict(os.environ, GIT_CONFIG_NOSYSTEM='1', GIT_CONFIG_GLOBAL=os.devnull)
        subprocess.run(['git', 'init', '-qb', 'main', self.repo], check=True, env=self.env)
        (self.repo / 'sessions').mkdir()
        self.daily = self.repo / 'sessions' / f'{TODAY}.md'
        self.daily.write_bytes(b'## Session: 08:00\n- from the old layout\n')
        self.commit(self.repo)

    def git(self, cwd, *args):
        return subprocess.run(['git', '-c', 'user.name=t', '-c', 'user.email=t@example.com', *args],
                              cwd=cwd, env=self.env, capture_output=True, text=True)

    def commit(self, cwd):
        self.git(cwd, 'add', '-A')
        self.assertEqual(self.git(cwd, 'commit', '-qm', 'log').returncode, 0)

    def test_two_sessions_on_one_day_merge(self):
        for name, skill in (('a', 'end'), ('b', 'update')):
            tree = self.root / name
            self.git(self.repo, 'worktree', 'add', '-qb', name, str(tree))
            with (tree / 'sessions' / log_name(skill)).open('a') as log:
                log.write(f'## Session: 09:00\n\n### Topics\n- work from {name}\n')
            self.commit(tree)
        for name in 'ab':
            merge = self.git(self.repo, 'merge', '--no-edit', name)
            self.assertEqual(merge.returncode, 0, merge.stdout)
        self.assertEqual(self.daily.read_bytes(), b'## Session: 08:00\n- from the old layout\n')
        logs = [p.read_text() for p in (self.repo / 'sessions').iterdir()]
        self.assertEqual(len(logs), 3)
        for name in 'ab':
            self.assertEqual(sum(f'work from {name}\n' in text for text in logs), 1)

    def test_names_are_unique_and_sort_by_date(self):
        names = [log_name(skill) for skill in ('end', 'update') for _ in range(20)]
        self.assertEqual(len(set(names)), len(names))
        for name in names:
            self.assertRegex(name, r'^\d{4}-\d\d-\d\d-\d{6}-[0-9a-f]{6}\.md$')

    def test_install_leaves_logs_alone(self):
        before = self.daily.read_bytes()
        subprocess.run([sys.executable, ROOT / 'install.py', '--dest', self.repo / '.claude/skills',
                        '--state-dir', self.repo / 'state'], check=True, capture_output=True)
        self.assertEqual([p.name for p in (self.repo / 'sessions').iterdir()], [self.daily.name])
        self.assertEqual(self.daily.read_bytes(), before)


if __name__ == '__main__':
    unittest.main()
