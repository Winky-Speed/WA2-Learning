"""Keep human-facing navigation usable without fetching external sites."""
import posixpath
import re
import unittest
from urllib.parse import unquote, urlsplit

import progress as ci


class DocumentationTests(unittest.TestCase):
    def test_repository_links(self):
        # Git's spelling catches case-only mistakes on Windows too.
        files = set(ci.git('ls-files', '-z').strip('\0').split('\0'))
        root = ci.ROOT.parent
        for name in sorted(files):
            if not name.endswith('.md'):
                continue
            text = (root / name).read_text('utf8')
            for link in re.findall(r'\]\(([^()\n]+)\)', text):
                url = urlsplit(link)
                if url.scheme or url.netloc:
                    continue
                target = posixpath.normpath(posixpath.join(posixpath.dirname(name), unquote(url.path))) if url.path else name
                with self.subTest(document=name, link=link):
                    self.assertTrue(target in files or any(f.startswith(target + '/') for f in files))
                    if url.fragment and target.endswith('.md'):
                        headings = re.findall(r'^#+\s+(.+)$', (root / target).read_text('utf8'), re.M)
                        anchors = [re.sub(r'[^\w -]', '', h.lower()).replace(' ', '-') for h in headings]
                        self.assertIn(unquote(url.fragment), anchors)

    def test_shared_pilot_instructions(self):
        guide = (ci.ROOT / 'README.md').read_text('utf8')
        start, end = '<!-- pilot:start -->', '<!-- pilot:end -->'
        self.assertEqual((guide.count(start), guide.count(end)), (1, 1))
        rules = guide.partition(start)[2].partition(end)[0]
        for field in ('id', 'old', 'decision', 'new', 'reason'):
            self.assertIn('`' + field + '`', rules)
