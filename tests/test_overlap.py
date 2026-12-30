"""Run the same command a skill user runs in a disposable repository."""
import json
import os
from pathlib import Path
import random
import subprocess
import sys
import tempfile
import unittest


SCRIPT = Path(__file__).resolve().parents[1] / 'skills/reconcile/scripts/overlap.py'


class PairTest(unittest.TestCase):
    def git(self, *args):
        return subprocess.check_output(['git', *args], cwd=self.root).strip().decode()

    def commit(self):
        self.git('add', '-A')
        self.git('commit', '-qm', self.git('branch', '--show-current'))
        return self.git('rev-parse', 'HEAD')

    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix='overlap test ')
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.git('init', '-q', '-b', 'trunk')
        self.git('config', 'user.email', 'test@example.org')
        self.git('config', 'user.name', 'Example')
        self.git('config', 'commit.gpgsign', 'false')
        # Windows forbids control characters in file names; keep the unusual
        # name wherever the platform allows it (CI runs on Linux).
        name = 'a file with spaces' if os.name == 'nt' else 'a\nfile with\ttabs'
        self.file = self.root / name
        self.file.write_text('one\ntwo\nthree\n')
        self.base = self.commit()

    def compare(self, left, right, status=0):
        result = subprocess.run([sys.executable, SCRIPT, left, right], cwd=self.root,
                                text=True, capture_output=True)
        self.assertEqual(result.returncode, status, result.stderr)
        return json.loads(result.stdout)

    def check_pair(self, left, right, expected):
        self.file.write_bytes(left)
        a = self.commit()
        self.git('switch', '-qc', 'other', self.base)
        self.file.write_bytes(right)
        b = self.commit()
        self.file.write_text('uncommitted text')
        before = (self.root / '.git/index').read_bytes()
        report = self.compare('trunk', 'other')
        self.assertEqual((self.root / '.git/index').read_bytes(), before)
        self.assertEqual(self.file.read_text(), 'uncommitted text')
        self.assertEqual((report['base'], report['left'], report['right']), (self.base, a, b))
        self.assertEqual(len(report['shared']), 1)
        item = report['shared'][0]
        self.assertEqual(item['path'], self.file.name)
        self.assertEqual(item['classification'], expected)
        if expected in ('disjoint', 'overlapping'):
            self.assertEqual(self.merges(a, b), expected == 'disjoint')

    def merges(self, left, right):
        """Ask Git itself, without touching refs or files."""
        result = subprocess.run(['git', 'merge-tree', '--write-tree', left, right],
                                cwd=self.root, capture_output=True)
        self.assertIn(result.returncode, (0, 1), result.stderr)
        return result.returncode == 0

    def test_identical(self):
        self.check_pair(b'same\n', b'same\n', 'identical')

    def test_disjoint(self):
        self.check_pair(b'1\ntwo\nthree\n', b'one\ntwo\n3\n', 'disjoint')

    def test_overlap(self):
        self.check_pair(b'one\nchanged\nthree\n', b'one\nthree\n', 'overlapping')

    def test_adjacent_edits(self):
        self.check_pair(b'1\ntwo\nthree\n', b'one\n2\nthree\n', 'overlapping')

    def test_insert_beside_edit(self):
        self.check_pair(b'one\nnew\ntwo\nthree\n', b'one\n2\nthree\n', 'overlapping')

    def test_disjoint_always_merges(self):
        rng = random.Random(61)
        lines = ['a\n', 'b\n', '\n', 'c\n', 'd\n', 'e\n']

        def edited(text):
            text = list(text)
            at = rng.randrange(len(text))
            text[at:at + rng.randrange(2)] = rng.choice([[], ['new\n'], ['a\n'], ['\n']])
            return text

        seen = 0
        for _ in range(60):
            text = [rng.choice(lines) for _ in range(6)]
            tips = [edited(text), edited(text)]
            if text in tips or tips[0] == tips[1]:
                continue
            base, left, right = (self.snapshot(t) for t in (text, *tips))
            base = self.git('commit-tree', base, '-m', 'base')
            left, right = (self.git('commit-tree', tree, '-p', base, '-m', 'tip')
                           for tree in (left, right))
            item = self.compare(left, right)['shared'][0]
            if item['classification'] == 'disjoint':
                seen += 1
                self.assertTrue(self.merges(left, right), (text, tips))
        self.assertGreater(seen, 5)

    def snapshot(self, text):
        self.file.write_bytes(''.join(text).encode())
        self.git('add', '-A')
        return self.git('write-tree')

    def test_insert_at_same_gap(self):
        self.check_pair(b'A\none\ntwo\nthree\n', b'B\none\ntwo\nthree\n', 'overlapping')

    def test_insert_in_deleted_interval(self):
        self.check_pair(b'one\n', b'one\ntwo\ninsert\nthree\n', 'overlapping')

    def test_binary(self):
        self.check_pair(b'a\0b', b'c\0d', 'unresolved')

    def test_rename_delete(self):
        self.file.rename(self.root / 'destination')
        a = self.commit()
        self.git('switch', '-qc', 'other', self.base)
        self.file.unlink()
        report = self.compare(a, self.commit())
        self.assertEqual(report['shared'][0]['classification'], 'structural')
        self.assertEqual(report['shared'][0]['left'][0]['dest'], 'destination')

    def test_independent_paths(self):
        (self.root / 'other').touch()
        a = self.commit()
        self.git('switch', '-qc', 'other', self.base)
        self.file.unlink()
        report = self.compare(a, self.commit())
        self.assertEqual(report['shared'], [])
        self.assertEqual(report['left_paths'], 1)
        self.assertEqual(report['right_paths'], 1)

    def test_missing_tip(self):
        self.assertEqual(self.compare('trunk', 'missing', 2)['status'], 'unresolved')

    def test_no_base(self):
        self.git('switch', '--orphan', 'independent', '-q')
        self.file.touch()
        self.assertEqual(self.compare('trunk', self.commit(), 2)['status'], 'unresolved')
