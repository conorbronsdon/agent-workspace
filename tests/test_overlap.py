"""Run the same command a skill user runs in a disposable repository."""
import json
import os
from pathlib import Path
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

    def test_identical(self):
        self.check_pair(b'same\n', b'same\n', 'identical')

    def test_disjoint(self):
        self.check_pair(b'1\ntwo\nthree\n', b'one\ntwo\n3\n', 'disjoint')

    def test_overlap(self):
        self.check_pair(b'one\nchanged\nthree\n', b'one\nthree\n', 'overlapping')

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
