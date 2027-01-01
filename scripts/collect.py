"""공개 출처를 모아 feed.json을 만든다. 실행: python scripts/collect.py"""
import concurrent.futures, html, json, os, re, sys, time, urllib.error, urllib.parse, urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / 'feed.json'
MAX_AGE = {'news': 21, 'magazine': 365, 'inspiration': 180}  # 일
PER_SOURCE = 25

ARXIV = 'https://export.arxiv.org/api/query?' + urllib.parse.urlencode({
    'search_query': 'cat:cs.RO AND (abs:"vision-language-action" OR abs:"world model" OR abs:humanoid OR abs:manipulation OR abs:tactile OR abs:"sim-to-real")',
    'sortBy': 'submittedDate', 'sortOrder': 'descending', 'max_results': 60})
yt = 'https://www.youtube.com/feeds/videos.xml?channel_id='

# id, 이름, 주소, 주제, 편집 목적, 매체, 언어, 출처 신뢰도(0~100)
SOURCES = [dict(zip(('id', 'name', 'url', 'topic', 'intent', 'medium', 'language', 'trust'), row)) for row in [
    ('arxiv', 'arXiv', ARXIV, 'physical-ai', 'news', 'text', 'en', 65),
    ('hf', 'Hugging Face Papers', 'https://huggingface.co/api/daily_papers?limit=100', 'physical-ai', 'news', 'text', 'en', 75),
    ('ieee', 'IEEE Spectrum', 'https://spectrum.ieee.org/feeds/topic/robotics.rss', 'physical-ai', 'magazine', 'text', 'en', 85),
    ('robotreport', 'The Robot Report', 'https://www.therobotreport.com/feed/', 'physical-ai', 'news', 'text', 'en', 65),
    ('pi', 'Physical Intelligence', yt + 'UCCVlN4Yra0QOz71FeVHbXhA', 'physical-ai', 'inspiration', 'video', 'en', 85),
    ('figure', 'Figure', yt + 'UCYlq-KmwPjc1DtsGmthFqSQ', 'physical-ai', 'inspiration', 'video', 'en', 75),
    ('bostondynamics', 'Boston Dynamics', yt + 'UC7vVhkEfw4nOGp8TyDk7RcQ', 'physical-ai', 'inspiration', 'video', 'en', 80),
    ('unitree', 'Unitree Robotics', yt + 'UCsMbp4V8oxzHCMdOUP-3oWw', 'physical-ai', 'inspiration', 'video', 'en', 70),
    ('1x', '1X', yt + 'UCoHslVexR2q57wUoCRfdUsg', 'physical-ai', 'inspiration', 'video', 'en', 70),
    ('backnumber', 'back number', yt + 'UCgipy6-EqjT-1BCDndXX1PA', 'jpop', 'inspiration', 'video', 'ja', 85),
    ('akfg', 'ASIAN KUNG-FU GENERATION', yt + 'UC3J-txytRWiRtNXrLS95eEw', 'jpop', 'inspiration', 'video', 'ja', 85),
    ('higedan', 'OFFICIAL HIGE DANDISM', yt + 'UC3vg17IZ1IV73xx069jG44w', 'jpop', 'inspiration', 'video', 'ja', 85),
    ('firsttake', 'THE FIRST TAKE', yt + 'UC9zY_E8mcAo_Oq772LEZq8Q', 'jpop', 'inspiration', 'video', 'ja', 80),
    ('barks', 'BARKS', 'https://barks.jp/feed/', 'jpop', 'news', 'text', 'ja', 65),
    ('spincoaster', 'Spincoaster', 'https://spincoaster.com/feed', 'jpop', 'news', 'text', 'ja', 70),
    ('nofilmschool', 'No Film School', 'https://nofilmschool.com/feeds/feed.rss', 'film', 'magazine', 'text', 'en', 65),
    ('cined', 'CineD', 'https://www.cined.com/feed/', 'editing', 'magazine', 'text', 'en', 65),
    ('frameio', 'Frame.io Insider', 'https://blog.frame.io/feed/', 'editing', 'magazine', 'text', 'en', 75),
    ('provideo', 'ProVideo Coalition', 'https://www.provideocoalition.com/feed/', 'editing', 'magazine', 'text', 'en', 70),
    ('jonnyelwyn', 'Jonny Elwyn', 'https://jonnyelwyn.co.uk/feed/', 'editing', 'magazine', 'text', 'en', 80),
    ('studiobinder', 'StudioBinder', yt + 'UCUFoQUaVRt3MVFxqwPUMLCQ', 'editing', 'magazine', 'video', 'en', 70),
    ('indepthcine', 'In Depth Cine', yt + 'UCUodELQsFwF8dq0X-bK9FQQ', 'editing', 'magazine', 'video', 'en', 80),
    ('thisguyedits', 'This Guy Edits', yt + 'UCcPuBEAwuF6XWXkcXJXJwsg', 'editing', 'magazine', 'video', 'en', 80),
    ('blackmagic', 'Blackmagic Design', yt + 'UCufB8sMVyP9JEScMjLz74YA', 'editing', 'magazine', 'video', 'en', 75),
    ('indiewire', 'IndieWire Craft', 'https://www.indiewire.com/c/craft/feed/', 'film', 'magazine', 'text', 'en', 75),
    ('filmmaker', 'Filmmaker Magazine', 'https://filmmakermagazine.com/feed/', 'film', 'magazine', 'text', 'en', 75),
    ('thomasflight', 'Thomas Flight', yt + 'UCUyvQV2JsICeLZP4c_h40kA', 'film', 'magazine', 'video', 'en', 80),
    ('vimeo', 'Vimeo Staff Picks', 'https://vimeo.com/channels/staffpicks/videos/rss', 'film', 'inspiration', 'video', 'en', 80),
    ('colossal', 'Colossal', 'https://www.thisiscolossal.com/category/photography/feed/', 'discovery', 'inspiration', 'image', 'en', 80),
    ('booooooom', 'Booooooom', 'https://www.booooooom.com/feed/', 'discovery', 'inspiration', 'image', 'en', 75),
    ('spoontamago', 'Spoon & Tamago', 'https://spoon-tamago.com/feed/', 'discovery', 'inspiration', 'image', 'en', 75),
]]

R = lambda p: re.compile(p, re.I)
ROBOT = R(r'robot|embodied|humanoid|manipulat|vision-language-action|\bVLAs?\b|world.action')
KOREA = R(r'来韓(公演|ライブ|決定)|(韓国|ソウル|釜山)(単独)?(公演|ライブ|ツアー)[^。]{0,15}(決定|開催|発表)|내한 ?(공연|확정)')
ARTISTS = {'back number': R(r'\bback ?number\b|バックナンバー'),
           'ASIAN KUNG-FU GENERATION': R(r'asian kung-?fu generation|アジカン|アジアン・?カンフー'),
           'Official髭男dism': R(r'official ?(髭男dism|hige ?dandism)|ヒゲダン|髭男')}
TAGS = {
    'physical-ai': {'VLA': R(r'vision-language-action|\bVLAs?\b|π₀|π₁|world.action model'), 'manipulation': R(r'manipulat|grasp|dexter'), 'humanoid': R(r'humanoid|\bAtlas\b|\bNEO\b'),
                    'world-model': R(r'world.(action )?model'), 'tactile': R(r'tactile|force-sensi'), 'sim-to-real': R(r'sim-?(to|2)-?real|simulat'), 'funding': R(r'funding|raises|acqui|\$\d+ ?[MB]\b|layoff|appoints')},
    'jpop': {**ARTISTS, '내한': KOREA, '신곡': R(r'新曲|配信開始|リリース|発売|アルバム|シングル|\bEP\b'), 'MV': R(r'music video|ミュージックビデオ|\bMV\b'), '공연': R(r'ツアー|ワンマン|公演|ライブ|フェス'),
             '라이브 영상': R(r'THE FIRST TAKE|live (at|from|ver)|ライブ映像'), '밴드': R(r'バンド|\bband\b'), '인터뷰': R(r'インタビュー|interview')},
    'editing': {'편집': R(r'\bedit(s|ed|or|ors|ing)?\b|\bcut(s|ting)?\b|montage'), '색보정': R(r'colou?r (grad|correct|scien)|\bLUTs?\b|colorist'), '촬영': R(r'cinematograph|lighting|framing|camera move|\bshots?\b|\bDP\b|blocking'),
                '사운드': R(r'sound (design|mix)|foley|\bscore\b'), 'DaVinci Resolve': R(r'davinci|resolve \d'), 'Premiere Pro': R(r'premiere pro|after effects'), '제작 과정': R(r'behind the scenes|how (we|they|he|she|to)\b|breakdown|workflow|making of'),
                '장비': R(r'\b(lens|lenses|gimbal|mount|tripod|monitor|sensor|mirrorless|firmware|battery|SSD|case|drone|microphone|mic|camera (lab|launch|announced)|insta360|sony a|canon|nikon|fujifilm|compatibility|iphone|speakers|extension)\b')},
}
TAGS['film'] = {**TAGS['editing'], '인터뷰': R(r'interview|director .{0,30}(on|talks)')}
CRAFT = {'편집', '색보정', '사운드', 'DaVinci Resolve', 'Premiere Pro', '제작 과정', '촬영'}
PROMO = R(r'\b(deals?|discount|coupon|giveaway|sponsored|black friday|win big|call for speakers|gift guide|gifts for|subscription plan|sweepstakes|open calls?)\b')
FEATURE = R(r'インタビュー|レポート|コラム|特集|interview|explained|inside ')
JPOP_NEWS = R(r'tour 20\d\d|blu-ray|pop-up|発売|開催|決定|teaser|ティザー')
RELEASE = R(r'^(new in|introducing|announc)|announce[sd]|launch(es|ed)?\b|released?\b|now available|update')


def text(value):
    value = html.unescape(re.sub(r'<(script|style).*?</\1>|<[^>]+>', ' ', html.unescape(value or ''), flags=re.S | re.I))
    return re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', ' ', value)).strip()


def clip(value, n=280):
    value = re.sub(r'\s*The post .{0,300}appeared (first )?on .*$', '', value)
    return value if len(value) <= n else value[:n].rsplit(' ', 1)[0].rstrip(' ,.;:') + '…'


WORD = r"[A-Z0-9][\w’'.&-]*"
TERMS = R(r'DaVinci Resolve|Premiere Pro|After Effects|Final Cut Pro|Creative Cloud|Vision-Language-Action|World[- ]Action Models?|(Physical|Embodied) AI|Music Video|THE FIRST TAKE|Video Friday')

PLAIN = R(r"^(an?|your|his|her|its|this|how|why|new|seen)\b|\bthrough$|’s ")


def names(title, body, language, song=False):
    """제목을 번역할 때 원문 그대로 둘 이름: 사람, 작품, 모델, 도구, 가수."""
    if language == 'ja':
        found = re.findall(r"Official髭男dism|(?<![A-Za-z0-9])[A-Za-z][\w &.,'’!?:+-]*[A-Za-z0-9!?.]", title, re.A)
        found = [f for f in found if len(f) > 2]
        if song:  # 노래 제목은 기계 번역하면 엉뚱한 말이 된다
            found += re.findall(r'『(.+?)』', title) + re.findall(r'^.+? - (.+?)(?= / | \[|$)', title)
    else:
        found = [m[0] for m in TERMS.finditer(title)] + re.findall(r'[“"]([^”"]{2,60})[”"]', title) + re.findall(r"(?<!\w)‘([^’]{2,60})’", title)
        found += [w for w in re.findall(r"[^\s,:;()“”‘’\"]+", title) if w[0].isalpha() and len(re.findall(r'[A-Z]', w)) > 1 and not re.fullmatch(r'([A-Z][a-z]+-?)+', w) or re.fullmatch(r'[A-Z][a-z]+[A-Z][A-Za-z]*', w)]
        head = re.match(r'([^:]{2,30}): ', title)
        if head and len(head[1].split()) == 1:
            found.append(head[1])
        # 제목은 낱말마다 대문자라 구분이 안 되므로, 본문에서도 대문자로 이어 쓴 말만 이름으로 본다
        body, words = body.replace(title, ' '), title.split()
        for n in (5, 4, 3, 2):
            for i in range(len(words) - n + 1):
                run = ' '.join(words[i:i + n]).strip(',.:;!?()‘’“”').removesuffix('’s')
                if re.fullmatch(rf'{WORD}( {WORD})+', run) and run in body and not PLAIN.search(run):
                    found.append(run)
    found = sorted(dict.fromkeys(f.strip() for f in found if len(f.strip()) > 1), key=len, reverse=True)
    kept = []
    for f in found:  # 긴 이름부터 지워 가며, 따로 또 나오는 이름만 남긴다
        if f in title:
            kept.append(f)
            title = title.replace(f, '\0')
    return kept


def web_url(value):
    """http(s) 주소만 통과시키고 추적 파라미터를 뗀다."""
    try:
        u = urllib.parse.urlsplit(html.unescape((value or '').strip()))
        if u.scheme not in ('http', 'https') or not u.hostname:
            return None
    except ValueError:
        return None
    query = [(k, v) for k, v in urllib.parse.parse_qsl(u.query) if not re.match(r'utm_|fbclid|gclid|ref$|mc_', k)]
    return urllib.parse.urlunsplit((u.scheme, u.netloc.lower(), u.path, urllib.parse.urlencode(query), ''))


def date(value):
    for parse in (lambda v: datetime.fromisoformat(v.replace('Z', '+00:00')), parsedate_to_datetime):
        try:
            d = parse(value.strip())
            return (d if d.tzinfo else d.replace(tzinfo=timezone.utc)).astimezone(timezone.utc)
        except (ValueError, TypeError, AttributeError, IndexError):
            pass


def name(node):
    return node.tag.rsplit('}', 1)[-1] if isinstance(node.tag, str) else ''


def picture(src, width=None, height=None):
    """카드에 쓸 만한 이미지만 고른다. 움직이는 GIF는 수 MB라서 뺀다."""
    src = html.unescape(src or '')
    if not src or src.startswith('data:') or '.gif' in src.lower():
        return None
    src = re.sub(r'(cined\.com/.+)-300x169(\.\w+)$', r'\1-768x432\2', src)  # 목록에는 가장 작은 사진만 싣는다
    size = [int(n) if str(n or '').isdigit() else 0 for n in (width, height)]
    if not all(size):
        found = re.search(r'-(\d{2,4})x(\d{2,4})\.\w+$', src) or re.search(r'width=(\d+)&height=(\d+)', src)
        size = [int(n) for n in found.groups()] if found else [0, 0]
    if size[0] and size[0] < 100:
        return None
    if '/media-library/' in src and size[0] > 800:  # 주소의 숫자로 크기를 정하는 사이트
        small = [800, round(size[1] * 800 / size[0])]
        src, size = re.sub(r'width=\d+&height=\d+', 'width={}&height={}'.format(*small), src), small
    return {'url': src, 'width': size[0] or None, 'height': size[1] or None}


def body_picture(rich):
    for tag in re.findall(r'<img[^>]+>', rich):
        a = dict(re.findall(r'([\w-]+)=["\']([^"\']*)', tag))
        sizes = sorted((int(w), u) for u, w in re.findall(r'(\S+)\s+(\d+)w', a.get('srcset', '')))
        best = next((x for x in sizes if x[0] >= 600), sizes[-1] if sizes else None)
        found = picture(best[1] if best else a.get('src'), a.get('width'), a.get('height'))
        if found:
            return found


def parse_xml(raw):
    """RSS와 Atom을 같은 모양으로 읽는다."""
    for node in ET.fromstring(raw).iter():
        if name(node) not in ('item', 'entry'):
            continue
        kids = {}
        for child in node:
            kids.setdefault(name(child), child)
        get = lambda *keys: next((kids[k].text for k in keys if k in kids and kids[k].text), '')
        link = get('link') or next((c.get('href') for c in node if name(c) == 'link' and c.get('rel', 'alternate') == 'alternate'), '')
        rich = get('description') + get('encoded') + get('summary', 'content') + ''.join(c.text or '' for c in node.iter() if name(c) == 'description' and c is not kids.get('description'))
        thumb = next((c for c in node.iter() if name(c) == 'thumbnail' and c.get('url')), None)
        src = next((c.get('url') for c in node.iter() if name(c) in ('content', 'enclosure') and re.search(r'image|\.(jpe?g|png|webp)', (c.get('medium') or '') + (c.get('type') or '') + (c.get('url') or ''))), None)
        image = (picture(thumb.get('url'), thumb.get('width'), thumb.get('height')) if thumb is not None else None) or picture(src) or body_picture(rich)
        yield {'url': link, 'title': get('title'), 'rich': rich, 'published': get('pubDate', 'published', 'date', 'updated'), 'image': image,
               'categories': [c.text or c.get('term') or '' for c in node if name(c) == 'category'], 'links': re.findall(r'https?://[^\s<>"\')]+', get('comment')) if 'arxiv.org' in link else []}


def parse_hf(raw):
    for row in json.loads(raw):
        p = row['paper']
        yield {'url': 'https://arxiv.org/abs/' + p['id'], 'title': p['title'], 'rich': p.get('summary'), 'published': p.get('publishedAt'), 'image': None, 'categories': [],
               'links': [x for x in (p.get('githubRepo'), p.get('projectPage')) if x] + ['https://huggingface.co/papers/' + p['id']]}


def related(urls):
    out = {}
    for url in filter(None, map(web_url, urls)):
        host = urllib.parse.urlsplit(url).hostname
        out.setdefault(url.rstrip('/.,'), '코드' if host == 'github.com' else 'Hugging Face' if host == 'huggingface.co' else '프로젝트')
    return [{'label': label, 'url': url} for url, label in out.items()]


def normalize(source, row, now):
    """원본 한 건을 피드 항목으로 바꾼다. 쓸 수 없으면 None."""
    url, title, body = web_url(row['url']), re.sub(r'\$([^$]{1,30})\$', lambda m: re.sub(r'[\^{}\\]', '', m[1]), text(row['title'])), text(row['rich'])
    if not url or not title or '/shorts/' in url:
        return None
    label = f"{title} {' '.join(row['categories'])}"
    everything = f'{label} {body[:1500]}'
    if PROMO.search(title) or source['id'] == 'hf' and not ROBOT.search(everything) or source['id'] == 'barks' and '邦楽' not in row['categories']:
        return None
    published = date(row['published'])
    if published and published > now + timedelta(days=1):
        published = None

    topic, intent = source['topic'], source['intent']
    tags = [t for t, rule in TAGS.get(topic, {}).items() if rule.search(label if t in ARTISTS or t in ('장비', '편집', '촬영', '제작 과정', '밴드', '인터뷰', 'funding') else everything)]
    if source['id'] == 'vimeo':
        tags = []  # 단편 제목의 낱말은 제작 기법을 뜻하지 않는다
    if topic == 'film' and CRAFT & set(tags) and source['medium'] != 'video':
        topic = 'editing'
    if topic == 'jpop' and source['medium'] == 'video':
        tags += [a for a in ARTISTS if a not in tags and source['name'].lower().replace('official hige dandism', 'official髭男dism') == a.lower()]
    if intent == 'news' and FEATURE.search(title):
        intent = 'magazine'
    elif topic == 'jpop' and source['medium'] == 'video' and JPOP_NEWS.search(title) and '라이브 영상' not in tags:
        intent = 'news'
    elif intent == 'magazine' and ('장비' in tags or RELEASE.search(title)):
        intent = 'news'

    arxiv = re.search(r'arxiv\.org/abs/(\d{4}\.\d{4,5})', url)
    video = re.search(r'youtube\.com/watch\?v=([\w-]{11})', url)
    if arxiv:
        url = 'https://arxiv.org/abs/' + arxiv[1]
    links = related(row['links'])
    image = row['image']
    image = image and web_url(image['url']) and {**image, 'url': web_url(image['url']), 'alt': title, 'credit': source['name']}
    quality = source['trust'] + 5 * (len(body) >= 120) + 10 * any(x['label'] == '코드' for x in links) + 5 * any(x['label'] == '프로젝트' for x in links) - 20 * ('장비' in tags) - 25 * ('funding' in tags)
    if published and (now - published).days > MAX_AGE[intent]:
        return None
    return {'id': 'arxiv:' + arxiv[1] if arxiv else 'yt:' + video[1] if video else re.sub(r'^https?://(www\.)?', '', url).rstrip('/'),
            'canonicalUrl': url, 'sourceId': source['id'], 'source': source['name'], 'title': title, 'names': names(title, '' if arxiv else ' | '.join(row['categories']) + ' | ' + body, source['language'], topic == 'jpop' and source['medium'] == 'video'), 'originalTitle': None, 'summary': clip(body) or None, 'language': source['language'],
            'publishedAt': published and published.strftime('%Y-%m-%dT%H:%M:%SZ'), 'topic': topic, 'intent': intent, 'medium': source['medium'], 'tags': tags, 'quality': max(0, min(100, quality)),
            'image': image or None, 'videoUrl': url if source['medium'] == 'video' else None, 'relatedLinks': links, 'event': None,
            '_papers': sorted(set(re.findall(r'arxiv\.org/(?:abs|pdf)/(\d{4}\.\d{4,5})', row['rich'] or '')))}


def merge(items):
    """같은 글·영상·논문을 대표 카드 하나로 묶는다. 제목만 비슷한 것은 묶지 않는다."""
    ids = {i['id'] for i in items}
    groups = {}
    for i in items:
        papers = i.pop('_papers', [])
        paper = 'arxiv:' + papers[0] if len(papers) == 1 else None
        groups.setdefault(paper if paper in ids else i['id'], []).append(i)
    out = []
    for key, group in groups.items():
        group.sort(key=lambda i: (i['id'] != key, -i['quality'], i['sourceId']))
        top, rest = group[0], group[1:]
        links = {x['url']: x for i in group for x in i['relatedLinks']}
        for i in rest:
            if i['canonicalUrl'] != top['canonicalUrl']:
                links.setdefault(i['canonicalUrl'], {'label': '영상' if i['medium'] == 'video' else i['source'], 'url': i['canonicalUrl']})
            top['image'] = top['image'] or i['image']
            top['videoUrl'] = top['videoUrl'] or i['videoUrl']
            top['tags'] = list(dict.fromkeys(top['tags'] + i['tags']))
        top['relatedLinks'] = list(links.values())
        out.append(top)
    return sorted(out, key=lambda i: (i['publishedAt'] or '', i['id']), reverse=True)


def page_picture(url, get):
    """피드에 사진이 없는 기사는 페이지가 공유용으로 내놓은 대표 이미지를 쓴다."""
    try:
        page = get(url).decode('utf-8', 'replace')
    except Exception:  # 사진이 없어도 글은 보여줄 수 있다
        return None
    meta = {m[1]: m[2] for tag in re.findall(r'<meta[^>]+>', page) if (m := re.search(r'property=["\'](og:image(?::width|:height)?)["\'].*?content=["\']([^"\']+)', tag, re.S))}
    found = picture(meta.get('og:image'), meta.get('og:image:width'), meta.get('og:image:height'))
    return found if found and web_url(found['url']) else None


def frame(video, get):
    """썸네일에는 큰 글자가 많아 영상 속 장면을 쓴다. 까만 장면은 파일이 아주 작다."""
    for n in (1, 2, 3):
        url = f'https://i.ytimg.com/vi/{video}/maxres{n}.jpg'
        try:
            if len(get(url)) > 20_000:
                return {'url': url, 'width': 1280, 'height': 720}
        except Exception:  # 하나가 없으면 나머지도 없다
            break
    return {'url': f'https://i.ytimg.com/vi/{video}/mqdefault.jpg', 'width': 320, 'height': 180}


def fill_pictures(items, old, get):
    known = {i['id']: i['image'] for i in old if i['image']}
    todo, videos = [], []
    for i in items:
        if i['videoUrl'] and 'youtube.com/watch?v=' in i['videoUrl']:
            if '/maxres' in (known.get(i['id']) or {}).get('url', ''):
                i['image'] = known[i['id']]
            else:
                videos.append(i)
        elif not i['image'] and i['medium'] != 'video' and not i['id'].startswith('arxiv:'):
            i['image'] = known.get(i['id'])
            if not i['image']:
                todo.append(i)
    with concurrent.futures.ThreadPoolExecutor(6) as pool:
        for i, found in zip(videos, pool.map(lambda i: frame(i['videoUrl'][-11:], get), videos)):
            i['image'] = {**found, 'alt': i['title'], 'credit': i['source']}
        for i, found in zip(todo, pool.map(lambda i: page_picture(i['canonicalUrl'], get), todo)):
            i['image'] = found and {**found, 'url': web_url(found['url']), 'alt': i['title'], 'credit': i['source']}


def fetch(url):
    request = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0 (compatible; my-desk-feed)'})
    for wait in (4, None):
        try:
            with urllib.request.urlopen(request, timeout=20) as r:
                return r.read(8_000_000)
        except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
            if wait is None or getattr(e, 'code', 500) in (400, 401, 403, 404, 410):
                raise
            time.sleep(wait)


def load_source(source, now, get):
    raw = get(source['url'])
    rows = list(parse_hf(raw) if source['id'] == 'hf' else parse_xml(raw))
    if not rows:
        raise ValueError('빈 결과')
    items = [i for i in (normalize(source, r, now) for r in rows) if i]
    return sorted(items, key=lambda i: i['publishedAt'] or '', reverse=True)[:60 if source['id'] == 'arxiv' else PER_SOURCE]


def collect(previous, now, get=fetch, sources=SOURCES):
    """실패한 출처는 이전 결과를 쓴다. 전부 실패하면 None."""
    old, items, status = previous.get('items', []), [], []
    with concurrent.futures.ThreadPoolExecutor(8) as pool:
        jobs = [(s, pool.submit(load_source, s, now, get)) for s in sources]
    for s, job in jobs:
        try:
            found, error = job.result(), None
        except Exception as e:  # 한 출처의 어떤 오류도 나머지 수집을 막지 않는다
            limit = lambda i: not i['publishedAt'] or (now - date(i['publishedAt'])).days <= MAX_AGE[i['intent']]
            found, error = [dict(i) for i in old if i['sourceId'] == s['id'] and limit(i)], f'{type(e).__name__} {getattr(e, "code", "")}'.strip()
        items += found
        status.append({'id': s['id'], 'name': s['name'], 'ok': not error, 'count': len(found), 'error': error})
    if not any(s['ok'] for s in status) or not items:
        return None
    merged = merge(items)
    fill_pictures(merged, old, get)
    return {'schemaVersion': 1, 'generatedAt': now.strftime('%Y-%m-%dT%H:%M:%SZ'), 'collected': len(items), 'sources': status, 'items': merged}


def main():
    try:
        previous = json.loads(OUT.read_text('utf-8'))
    except (OSError, ValueError):
        previous = {}
    feed = collect(previous, datetime.now(timezone.utc))
    if not feed:
        sys.exit('모든 출처가 실패해 기존 feed.json을 그대로 둡니다.')
    for s in feed['sources']:
        print(f"{'ok  ' if s['ok'] else 'FAIL'} {s['count']:3} {s['name']} {s['error'] or ''}")
    print(f"수집 {feed['collected']}건 → 중복 제거 후 {len(feed['items'])}건")
    temp = OUT.with_suffix('.tmp')
    temp.write_text(json.dumps(feed, ensure_ascii=False, indent=1), 'utf-8')
    os.replace(temp, OUT)


if __name__ == '__main__':
    main()
