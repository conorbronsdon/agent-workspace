import shutil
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

    def invoke(self, *options, status=0, checkout=ROOT):
        result = subprocess.run([sys.executable, checkout / 'install.py', '--dest', self.dest,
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

    def checkout(self, *versions):
        """A copy of this repo whose start skill was committed once per version."""
        repo = self.project / 'checkout'
        for part in ('skills', 'docs', 'templates'):
            shutil.copytree(ROOT / part, repo / part)
        shutil.copy(ROOT / 'install.py', repo)
        self.git(repo, 'init', '-q')
        for version in versions:
            (repo / 'skills/start/SKILL.md').write_bytes(version)
            self.git(repo, 'add', '-A')
            self.git(repo, 'commit', '-qm', 'version')
        return repo

    def git(self, repo, *command):
        subprocess.run(['git', '-c', 'user.name=t', '-c', 'user.email=t@example.com',
                        '-c', 'core.autocrlf=false', '-c', 'commit.gpgsign=false', *command],
                       cwd=repo, check=True, capture_output=True)

    def installed(self, data):
        skill = self.dest / 'start/SKILL.md'
        skill.parent.mkdir(parents=True)
        skill.write_bytes(data)
        return skill

    def test_upgrade_replaces_unedited_older_version(self):
        repo = self.checkout(b'one\n', b'two\n', b'three\n')
        for old in (b'one\n', b'two\r\n'):
            with self.subTest(old=old):
                skill = self.installed(old)
                result = self.invoke('start', '--dry-run', checkout=repo)
                self.assertIn(f'would update  {skill}', result.stdout)
                self.assertEqual(skill.read_bytes(), old)
                self.invoke('start', checkout=repo)
                self.assertEqual(skill.read_bytes(), b'three\n')
                shutil.rmtree(self.dest)

    def test_upgrade_keeps_edited_older_version(self):
        repo = self.checkout(b'one\n', b'two\n')
        skill = self.installed(b'one\nmy rule\n')
        self.invoke('start', 'end', checkout=repo, status=1)
        self.assertEqual(skill.read_bytes(), b'one\nmy rule\n')
        self.assertFalse((self.dest / 'end').exists())

    def test_upgrade_without_own_history_keeps_older_version(self):
        repo = self.checkout(b'one\n', b'two\n')
        shutil.rmtree(repo / '.git')
        # An unrelated repository around the unpacked copy must not count as its history.
        self.git(self.project, 'init', '-q')
        (repo / 'skills/start/SKILL.md').write_bytes(b'one\n')
        self.git(self.project, 'add', '-A')
        self.git(self.project, 'commit', '-qm', 'outer')
        (repo / 'skills/start/SKILL.md').write_bytes(b'two\n')
        skill = self.installed(b'one\n')
        self.invoke('start', checkout=repo, status=1)
        self.assertEqual(skill.read_bytes(), b'one\n')
