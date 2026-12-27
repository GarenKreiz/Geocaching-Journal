"""Offline command-line tests for selecting entries from a logbook."""

import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


SCRIPT = Path(__file__).resolve().with_name('processLogs.py')
LOGBOOK = """<title>Trip</title>
<date>2025/05/01</date>
<post>Hill | https://www.geocaching.com/geocache/GCA |Found it [Traditional] | https://www.geocaching.com/live/log/GLA</post>
<text><p>A lovely SunSet!</p></text>
<post>Lake | https://www.geocaching.com/geocache/GCB |Write note [Traditional] | https://www.geocaching.com/live/log/GLB</post>
<text><p>Photos from the lake</p></text>
<image>lake.jpg<height>480</height><width>640</width><comment>Lake</comment></image>
<pano>sky.jpg<height>480</height><width>640</width><comment>Sunset panorama</comment></pano>
<date>2025/05/02</date>
<post>Sunset | https://www.geocaching.com/geocache/GCC |Found it [Traditional] | https://www.geocaching.com/live/log/GLC</post>
<text><p><a href="sunset.html">Morning walk in the sun</a></p><p>Set off early.</p></text>
<image>sunset.jpg<height>480</height><width>640</width><comment>Caf&eacute; at dawn</comment></image>
<date>Source</date>
"""


class SelectLogsTest(unittest.TestCase):
    def process(self, *options):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / 'input.xml'
            output = Path(tmp) / 'output.xml'
            source.write_text(LOGBOOK, encoding='utf-8')
            result = subprocess.run(
                [sys.executable, str(SCRIPT), *options, str(source), str(output)],
                cwd=tmp, env=dict(os.environ, HOME=tmp, USERPROFILE=tmp, PYTHONIOENCODING='utf-8'),
                capture_output=True, encoding='utf-8')
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertTrue(output.exists(), result.stdout)
            return output.read_text(encoding='utf-8'), result.stdout

    def test_select_matches_text_or_any_caption_and_keeps_the_whole_log(self):
        xml, summary = self.process('--select', 'sunset')
        self.assertIn('/GLA</post>', xml)
        self.assertIn('/GLB</post>', xml)
        self.assertIn('lake.jpg', xml)
        self.assertNotIn('/GLC</post>', xml)
        self.assertEqual(xml.count('2025</date>'), 1)
        self.assertRegex(summary, r'Logs:\s+2 / 3 Days: 1 / 2')

    def test_select_matches_decoded_picture_caption(self):
        xml, _ = self.process('--select', 'CAFÉ')
        self.assertIn('/GLC</post>', xml)
        self.assertEqual(xml.count('<post>'), 1)

    def test_select_respects_type_filter(self):
        xml, _ = self.process('-i', 'Found', '--select', 'sunset')
        self.assertIn('/GLA</post>', xml)
        self.assertEqual(xml.count('<post>'), 1)

    def test_no_match_leaves_no_empty_days(self):
        xml, summary = self.process('--select', 'sun.et')
        self.assertNotIn('<post>', xml)
        self.assertNotIn('2025</date>', xml)
        self.assertRegex(summary, r'Logs:\s+0 / 3 Days: 0 / 2')

    def test_without_select_keeps_all_logs(self):
        xml, _ = self.process()
        self.assertEqual(xml.count('<post>'), 3)
