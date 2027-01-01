"""python scripts/test_collect.py"""
import json, sys, tempfile, unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest import mock
import collect as c

NOW = datetime(2027, 1, 1, 12, tzinfo=timezone.utc)
SRC = {s['id']: s for s in c.SOURCES}


def item(source, title, url='https://a.test/1', rich='', **row):
    found = c.normalize(SRC[source], {'url': url, 'title': title, 'rich': rich, 'published': '2027-01-01T00:00:00Z', 'image': None, 'categories': ['邦楽'], 'links': [], **row}, NOW)
    return found


def rss(*rows):
    return ('<rss><channel>' + ''.join(f'<item><title>{t}</title><link>{u}</link><pubDate>Fri, 01 Jan 2027 00:00:00 +0000</pubDate></item>' for t, u in rows) + '</channel></rss>').encode()


class Collect(unittest.TestCase):
    def test_source_failure_keeps_last_good(self):
        a, b = SRC['ieee'], SRC['robotreport']
        good = c.collect({}, NOW, lambda u: rss((u, u)), [a, b])
        self.assertEqual(len(good['items']), 2)
        def half(u):
            if u == a['url']: raise TimeoutError
            return rss(('New', 'https://b.test/new'))
        mixed = c.collect(good, NOW, half, [a, b])
        self.assertEqual({i['title'] for i in mixed['items']}, {a['url'], 'New'})
        self.assertEqual([s['ok'] for s in mixed['sources']], [False, True])
        for broken in (b'<html>blocked', rss(), b''):
            self.assertIsNone(c.collect(good, NOW, lambda u: broken, [a, b]))

    def test_total_failure_keeps_file(self):
        with tempfile.TemporaryDirectory() as d:
            out = Path(d, 'feed.json'); out.write_text('{"items": []}', 'utf-8')
            with mock.patch.object(c, 'OUT', out), mock.patch.object(c, 'collect', lambda *a: None), self.assertRaises(SystemExit):
                c.main()
            self.assertEqual(json.loads(out.read_text('utf-8')), {'items': []})

    def test_same_paper_is_one_card(self):
        paper = item('arxiv', 'Paper', 'http://arxiv.org/abs/2612.00001v2')
        hf = item('hf', 'Paper robot', 'https://arxiv.org/abs/2612.00001', links=['https://github.com/x/y', 'https://x.github.io'])
        video = item('pi', 'Demo', 'https://www.youtube.com/watch?v=abcdefghijk', rich='Paper: https://arxiv.org/abs/2612.00001')
        other = item('arxiv', 'Paper', 'http://arxiv.org/abs/2612.00002v1')
        merged = {i['id']: i for i in c.merge([video, paper, hf, other])}
        self.assertEqual(set(merged), {'arxiv:2612.00001', 'arxiv:2612.00002'})
        self.assertEqual({x['label'] for x in merged['arxiv:2612.00001']['relatedLinks']}, {'코드', '프로젝트', '영상'})
        self.assertTrue(merged['arxiv:2612.00001']['videoUrl'])

    def test_similar_titles_stay_apart_and_tracking_is_ignored(self):
        rows = [item('barks', '東京公演', 'https://a.test/1?utm_source=x'), item('barks', '東京公演', 'https://a.test/1'), item('barks', '東京公演', 'https://a.test/2')]
        self.assertEqual(len(c.merge(rows)), 2)

    def test_korea_shows(self):
        tags = lambda title, rich='': item('spincoaster', title, rich=rich)['tags']
        self.assertIn('내한', tags('バンドXの韓国公演が決定'))
        self.assertIn('내한', tags('来韓公演の詳細を発表'))
        for title, rich in [('日本武道館で公演を開催', ''), ('台湾バンド、東名阪ツアー開催', '日本、韓国、香港などを回る全33公演のツアーを行った。'),
                            ('HYUKOH、豊洲PITでの追加公演が決定', '韓国のバンド。ツアーは1月のソウルを皮切りに'), ('ライブアルバム『ソウル、2026年12月』リリース', '韓国・ソウルでのワンマンライブを行った')]:
            self.assertNotIn('내한', tags(title, rich), title)

    def test_artists_need_the_title(self):
        self.assertNotIn('back number', item('barks', 'ACIDMAN主催フェス', rich='過去にback numberが出演')['tags'])
        self.assertIn('ASIAN KUNG-FU GENERATION', item('barks', 'アジカン、新曲を配信開始')['tags'])

    def test_filters(self):
        self.assertIsNone(item('backnumber', 'x', 'https://www.youtube.com/shorts/abcdefghijk'))
        self.assertIsNone(item('provideo', 'Best Black Friday Deals'))
        self.assertIsNone(item('barks', '洋楽', categories=['洋楽']))
        self.assertIsNone(item('hf', 'Web agents'))
        for url in ('javascript:alert(1)', 'data:text/html,x', '', 'http://[bad'):
            self.assertIsNone(item('ieee', 'x', url))
        self.assertIsNone(item('robotreport', 'Old', published='2026-01-01T00:00:00Z'))

    def test_picture_choice(self):
        self.assertIsNone(c.body_picture('<img src="https://a.test/popup.gif"><img src="https://a.test/p.png" width="1" height="1">'))
        self.assertEqual(c.body_picture('<img src="https://a.test/a.gif"><img src="https://a.test/b-300x169.jpg" srcset="https://a.test/b-300x169.jpg 300w, https://a.test/b-768x432.jpg 768w, https://a.test/b.jpg 1920w">'),
                         {'url': 'https://a.test/b-768x432.jpg', 'width': 768, 'height': 432})
        self.assertEqual(c.picture('https://a.test/media-library/x.png?id=1&amp;width=2000&amp;height=1500')['url'], 'https://a.test/media-library/x.png?id=1&width=800&height=600')

    def test_video_frame(self):
        def get(url, sizes={'1': 9_000, '2': 50_000}):
            return b'x' * sizes[url[-5]]
        self.assertTrue(c.frame('abcdefghijk', get)['url'].endswith('/abcdefghijk/maxres2.jpg'))
        self.assertTrue(c.frame('abcdefghijk', lambda url: 1 / 0)['url'].endswith('/mqdefault.jpg'))
        item = {'id': 'yt:a', 'title': 't', 'source': 's', 'medium': 'video', 'image': None, 'videoUrl': 'https://www.youtube.com/watch?v=abcdefghijk'}
        c.fill_pictures([item], [], get)
        again = {**item, 'image': None}
        c.fill_pictures([again], [item], lambda url: 1 / 0)  # 한 번 고른 장면은 다시 받지 않는다
        self.assertEqual(again['image'], item['image'])

    def test_page_picture(self):
        page = b'<meta property="og:image" content="https://a.test/og.jpg"/><meta property="og:image:width" content="1200" /><meta property="og:image:height" content="630" />'
        get = lambda u: page if u == 'https://b.test/new' else rss(('New', 'https://b.test/new'))
        feed = c.collect({}, NOW, get, [SRC['robotreport']])
        self.assertEqual((feed['items'][0]['image']['url'], feed['items'][0]['image']['width']), ('https://a.test/og.jpg', 1200))
        for bad in (b'', b'<meta property="og:image" content="javascript:alert(1)">'):
            self.assertIsNone(c.page_picture('x', lambda u: bad))

    def test_names_to_keep(self):
        keep = lambda title, body='', **more: c.names(title, body, 'en', **more)
        self.assertEqual(keep('DreamOne: Self-Improving World-Action Models'), ['World-Action Models', 'DreamOne'])
        self.assertEqual(set(keep('How Robert Eggers Transformed Aaron Taylor-Johnson Into the ‘Werwulf’', 'Robert Eggers | Aaron Taylor-Johnson')), {'Robert Eggers', 'Aaron Taylor-Johnson', 'Werwulf'})
        self.assertEqual(keep('How to Light a Scene with Nothing but Christmas Lights', 'We light a scene with Christmas lights.'), [])
        self.assertEqual(c.names('Mrs. GREEN APPLE、映像公開', '', 'ja'), ['Mrs. GREEN APPLE'])
        self.assertEqual(c.names('back number – 『back number 武道館』ティザー', '', 'ja', song=True), ['back number 武道館', 'back number'])
        self.assertIn('しわあわせ', c.names('Vaundy - しわあわせ / THE FIRST TAKE', '', 'ja', song=True))
        self.assertIn('Official髭男dism', c.names('Official髭男dism - スターダスト [Official Live Video]', '', 'ja', song=True))

    def test_bad_values_become_null(self):
        for published in ('not a date', '', None, '2030-01-01T00:00:00Z'):
            self.assertIsNone(item('ieee', 'x', published=published)['publishedAt'])
        self.assertIsNone(item('ieee', 'x', image={'url': 'javascript:1', 'width': 1, 'height': 1})['image'])
        clean = item('ieee', 'A &amp;amp; B <b>x</b>', rich='<script>alert(1)</script><p>&lt;img src=x onerror=1&gt;hello</p>')
        self.assertEqual((clean['title'], clean['summary']), ('A & B x', 'hello'))


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    unittest.main()
