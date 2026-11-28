import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from m3u_local_playlist_audit import audit_text, audit_file

ROOT = Path(__file__).resolve().parents[1]

class M3uAuditTests(unittest.TestCase):
    def put(self, root, name, contents=b'media'):
        p = Path(root) / name; p.parent.mkdir(parents=True, exist_ok=True); p.write_bytes(contents); return p

    def test_valid_local_playlist_and_extinf(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td); self.put(root, 'music/one.mp3'); self.put(root, 'music/two.mp3')
            text = '#EXTM3U\n#EXTINF:12.5,Track one\none.mp3\n#EXTINF:-1,Live\ntwo.mp3\n'
            r = audit_text(text, root / 'music')
            self.assertEqual((r.entries, r.external_entries, r.issues), (2, 0, []))

    def test_missing_header_and_entry(self):
        r = audit_text('#EXTINF:3,Missing URI\n', Path('.'))
        self.assertEqual({i.code for i in r.issues}, {'missing_header', 'missing_entry'})

    def test_extinf_requires_following_entry(self):
        r = audit_text('#EXTM3U\n#EXTINF:5,Title\n# comment\n', Path('.'))
        self.assertEqual(r.issues[0].code, 'missing_entry')

    def test_bad_extinf_duration(self):
        r = audit_text('#EXTM3U\n#EXTINF:-2,Title\nmissing.mp3\n', Path('.'))
        self.assertEqual(r.issues[0].code, 'invalid_duration')

    def test_missing_local_file(self):
        r = audit_text('#EXTM3U\nmissing.mp3\n', Path('.'))
        self.assertEqual(r.issues[0].code, 'missing_target')

    def test_parent_escape_and_absolute_path(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td) / 'playlist'; root.mkdir()
            r = audit_text('#EXTM3U\n../outside.mp3\nC:\\media\\song.mp3\n', root, root)
            self.assertEqual([i.code for i in r.issues], ['outside_root', 'absolute_path'])

    def test_external_urls_not_fetched(self):
        r = audit_text('#EXTM3U\nhttps://media.example/stream.mp3\n', Path('.'))
        self.assertEqual((r.external_entries, r.issues), (1, []))

    def test_report_does_not_disclose_entries(self):
        r = audit_text('#EXTM3U\nPRIVATE-TRACK-NAME.mp3\n', Path('.'))
        self.assertNotIn('PRIVATE-TRACK-NAME', json.dumps(r.__dict__, default=lambda x: x.__dict__))

    def test_playlist_read_only_and_bom(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td); media = self.put(root, 'track.mp3')
            p = root / 'list.m3u'; raw = b'\xef\xbb\xbf#EXTM3U\ntrack.mp3\n'; p.write_bytes(raw)
            self.assertEqual(audit_file(p).issues, [])
            self.assertEqual(p.read_bytes(), raw)
            self.assertEqual(media.read_bytes(), b'media')

    def test_cli_exit_codes(self):
        with tempfile.TemporaryDirectory() as td:
            good = Path(td) / 'good.m3u'; bad = Path(td) / 'bad.m3u'
            self.put(td, 'track.mp3')
            good.write_text('#EXTM3U\ntrack.mp3\n', encoding='utf-8')
            bad.write_text('#EXTM3U\nmissing.mp3\n', encoding='utf-8')
            g = subprocess.run([sys.executable, str(ROOT / 'm3u_local_playlist_audit.py'), str(good)], capture_output=True, text=True, errors='replace')
            b = subprocess.run([sys.executable, str(ROOT / 'm3u_local_playlist_audit.py'), str(bad)], capture_output=True, text=True, errors='replace')
            self.assertEqual((g.returncode, b.returncode), (0, 1))
            self.assertNotIn('missing.mp3', b.stdout)

if __name__ == '__main__':
    unittest.main()
