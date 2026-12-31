from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


SCRIPT = Path(__file__).resolve().with_name('xml2print.py')
LOGBOOK = """<title>Trip</title>
<description>Weekend</description>
<date>Saturday</date>
<post>First | https://www.geocaching.com/geocache/GC1 | Found [Traditional Cache] | https://www.geocaching.com/live/log/GL123</post>
<text><p>Climbed a hill.</p></text>
<image>public.jpg<height>480</height><width>640</width><comment>View</comment></image>
<post>Second | https://www.geocaching.com/geocache/GC2 | Found [Traditional Cache] | https://www.geocaching.com/live/log/GL456</post>
<text><p>Next stop.</p></text>
<date>Sunday</date>
<post>Last | https://www.geocaching.com/geocache/GC3 | Found [Traditional Cache] | https://www.geocaching.com/seek/log.aspx?LUID=abc-123</post>
<text><p>Going home.</p></text>
"""


class PrivateImagesTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        (self.root / 'book.xml').write_text(LOGBOOK, encoding='utf-8')
        (self.root / 'out').mkdir()
        for name in ('GL123/box #1.JPG', 'GL123/a & b.png', 'GL123/notes.txt', 'GL456/camp.webp',
                     'GL999/other.jpg', 'abc-123/last.jpeg'):
            image = self.root / 'photos' / name
            image.parent.mkdir(parents=True, exist_ok=True)
            image.touch()

    def render(self, *args):
        subprocess.check_call([sys.executable, str(SCRIPT), *args, 'book.xml', 'out/book.html'],
                              cwd=self.root, stdout=subprocess.DEVNULL)
        return (self.root / 'out/book.html').read_text(encoding='utf-8')

    def test_private_photos_stay_with_their_log(self):
        page = self.render('--private-images', 'photos', '-m', 'mosaic.html')
        first, rest = page.split('>Second</a>', 1)
        self.assertIn('src="public.jpg"', first)
        self.assertIn('src="../photos/GL123/box%20%231.JPG"', first)
        self.assertIn('a &amp; b', first)
        self.assertNotIn('GL123/', rest)
        self.assertIn('src="../photos/GL456/camp.webp"', rest.split('Sunday')[0])
        self.assertEqual(page.count('src="../photos/GL456/camp.webp"'), 1)
        self.assertIn('src="../photos/abc-123/last.jpeg"', rest.split('>Last</a>')[1])
        self.assertNotIn('notes.txt', page)
        self.assertNotIn('other.jpg', page)
        mosaic = (self.root / 'mosaic.html').read_text(encoding='utf-8')
        self.assertIn('public.jpg', mosaic)
        self.assertNotIn('photos/', mosaic)
        self.assertEqual((self.root / 'book.xml').read_text(encoding='utf-8'), LOGBOOK)

    def test_private_photos_are_opt_in(self):
        page = self.render()
        self.assertIn('src="public.jpg"', page)
        self.assertNotIn('photos/', page)

    def test_unknown_log_has_no_private_gallery(self):
        (self.root / 'book.xml').write_text(LOGBOOK.replace('GL123', 'GL111'), encoding='utf-8')
        page = self.render('--private-images', 'photos')
        self.assertNotIn('box%20%231.JPG', page)
        self.assertIn('src="public.jpg"', page)
