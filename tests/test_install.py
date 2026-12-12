import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


class InstallTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix='workspace project ')
        self.addCleanup(tmp.cleanup)
        self.project = Path(tmp.name)
        self.dest = self.project / '.claude/skills'

    def invoke(self, *options, status=0):
        result = subprocess.run([sys.executable, ROOT / 'install.py', '--dest', self.dest,
                                 *options], cwd=self.project, capture_output=True, text=True)
        self.assertEqual(result.returncode, status, result.stderr)
        return result

    def test_standalone(self):
        for path in (ROOT / 'skills').glob('*/SKILL.md'):
            self.invoke(path.parent.name)
            installed = self.dest / path.parent.name
            self.assertEqual(path.read_bytes(), (installed / 'SKILL.md').read_bytes())
            self.assertEqual((installed / 'docs/state-model.md').read_bytes(),
                             (ROOT / 'docs/state-model.md').read_bytes())
        self.assertEqual((self.dest / 'reconcile/scripts/overlap.py').read_bytes(),
                         (ROOT / 'skills/reconcile/scripts/overlap.py').read_bytes())
        self.assertFalse((self.project / 'state').exists())

    def test_selective_dry_run(self):
        result = self.invoke('start', '--state-dir', 'custom state', '--dry-run')
        self.assertIn('state-model.md', result.stdout)
        self.assertIn('current.md', result.stdout)
        self.assertNotIn('recover', result.stdout)
        self.assertEqual(list(self.project.iterdir()), [])
        self.invoke('start', 'start')
        self.assertEqual(list(self.dest.iterdir()), [self.dest / 'start'])

    def test_repeated_bootstrap(self):
        self.invoke('--state-dir', 'my state')
        state = self.project / 'my state'
        current = state / 'current.md'
        current.write_text('decisions and open work')
        (state / 'blockers.md').unlink()
        self.invoke('--state-dir', 'my state')
        self.assertEqual(current.read_text(), 'decisions and open work')
        self.assertEqual((state / 'blockers.md').read_bytes(),
                         (ROOT / 'templates/blockers.md').read_bytes())
        self.assertEqual(len(list(self.dest.glob('*/SKILL.md'))), 6)

    def test_conflict_before_any_writes(self):
        self.invoke('update')
        file = self.dest / 'update/docs/state-model.md'
        file.write_text('local guide')
        result = self.invoke('--state-dir', 'state', status=1)
        self.assertIn(str(file), result.stderr)
        self.assertEqual(file.read_text(), 'local guide')
        self.assertEqual(list(self.dest.iterdir()), [self.dest / 'update'])
        self.assertFalse((self.project / 'state').exists())

    def test_unknown_skill(self):
        self.invoke('end', '../today', status=2)
        self.assertFalse(self.dest.exists())

    def test_obstruction(self):
        self.dest.mkdir(parents=True)
        (self.dest / 'update').touch()
        self.invoke(status=1)
        self.assertFalse((self.dest / 'start').exists())
