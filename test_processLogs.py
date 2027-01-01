import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


class SelectTest(unittest.TestCase):
    def test_select_text_or_caption(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / 'logs.xml'
            output = Path(directory) / 'selected.xml'
            source.write_text(
                '<title>Logs</title>\n<date>2025/02/01</date>\n'
                '<post>Sunset | geocache/GC1 |Found [Cache] | live/log/GL1</post>\n'
                '<text><p><a href="sunset">Morning</a></p></text>\n'
                '<date>2025/02/02</date>\n'
                '<post>View | geocache/GC2 |Found [Cache] | live/log/GL2</post>\n'
                '<text><p>At <b>Sun</b>set</p></text>\n'
                '<post>Lake | geocache/GC3 |Found [Cache] | live/log/GL3</post>\n'
                '<text><p></p></text>\n'
                '<image>lake.jpg<height>480</height><width>640</width>'
                '<comment>SUNS&#69;T by the lake</comment></image>\n'
                '<date>End</date>\n', encoding='utf-8')
            script = Path(__file__).resolve().with_name('processLogs.py')
            result = subprocess.run(
                [sys.executable, script, '--select', 'sunset', source, output],
                cwd=directory, env=dict(os.environ, HOME=directory, USERPROFILE=directory),
                check=True, capture_output=True, text=True)
            xml = output.read_text(encoding='utf-8')
            self.assertNotIn('GL1', xml)
            self.assertIn('GL2', xml)
            self.assertIn('GL3', xml)
            self.assertIn('lake.jpg', xml)
            self.assertEqual(xml.count('<date>'), 3)  # One day and two credits.
            self.assertIn('Logs: 2 / 3 Days: 1 / 2', ' '.join(result.stdout.split()))

    def test_select_after_loading_cached_log(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / 'logs.xml'
            source.write_text(
                '<title>Logs</title>\n<date>2025/02/01</date>\n'
                '<post>View | geocache/GC1 |Found [Cache] | live/log/GL1</post>\n'
                '<date>End</date>\n', encoding='utf-8')
            cached = root / 'Logs' / '_1_' / 'GL1'
            cached.parent.mkdir(parents=True)
            cached.write_text(
                '{"props":{"pageProps":{"logText":"Bright sky","images":[]}}}',
                encoding='utf-8')
            script = Path(__file__).resolve().with_name('processLogs.py')
            for keyword, count in [('sky', 1), ('sunset', 0)]:
                output = root / (keyword + '.xml')
                subprocess.run(
                    [sys.executable, script, '--select', keyword, source, output],
                    cwd=directory, env=dict(os.environ, HOME=directory, USERPROFILE=directory),
                    check=True, capture_output=True)
                xml = output.read_text(encoding='utf-8')
                self.assertEqual(xml.count('GL1'), count)
                self.assertEqual(xml.count('<date>'), count + 2)
