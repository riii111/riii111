import unittest
from unittest.mock import patch
from xml.etree import ElementTree
import activity


class ActivityTest(unittest.TestCase):
    def test_full_window(self):
        def pages(path, **params):
            if path.startswith('users/'):
                for name, private in [('sabiql', False), ('secret', True)]:
                    yield dict(name=name, private=private, fork=False, size=1,
                               pushed_at=None, default_branch='main')
                return
            self.assertEqual(path, 'repos/riii111/sabiql/commits')
            for i in range(280):
                yield dict(sha=str(i), parents=[1, 2] if i == 279 else [1],
                           commit={'committer': {'date': '2026-12-01T00:00:00Z'}})

        def paths(name, shas):
            for _ in shas:
                yield ['a.rs', 'b.rs', 'app.tsx', 'vendor/test.py', 'README.md']

        with patch.object(activity, 'pages', pages), patch.object(activity, 'changed_files', paths):
            areas, langs = activity.collect('2026-11-19', '2026-12-19')
        self.assertEqual(areas, {'Database tooling': 279})
        self.assertEqual(langs, {'Rust': 279, 'TypeScript': 279})

    def test_render(self):
        for mobile in [False, True]:
            for dark in [False, True]:
                for counts in [{}, {'Shell': 42}]:
                    ElementTree.fromstring(activity.render(counts, counts, '30 days', mobile, dark))
