"""HimiReZ Video Vault auto-updater.

Runs on GitHub Actions every few hours. Reads the channel's public YouTube feed
(latest ~15 uploads), sorts any new video into a section, refreshes view counts,
and writes latest.json. The site reads latest.json on every visit.
"""
import json, re, sys, urllib.request, xml.etree.ElementTree as ET
from pathlib import Path

CHANNEL_ID = "UCwvyGajAXkqIOfiWX5CAGrg"  # HimiReZ
FEED = f"https://www.youtube.com/feeds/videos.xml?channel_id={CHANNEL_ID}"
HERE = Path(__file__).parent
NS = {"a": "http://www.w3.org/2005/Atom", "yt": "http://www.youtube.com/xml/schemas/2015", "m": "http://search.yahoo.com/mrss/"}

OTHER = r'fortnite|honkai|star ?rail|\bhsr\b|wuwa|wuthering|valorant|zenless|\bzzz\b|neverness|minecraft|bgmi|\bpubg\b|snipe|shotgun|headshot|kamehameha|boogie|spray|apex|roblox|marvel rivals|arknights|endfield'
RULES = [
    ('endgame', r'abyss|theat(re|er)|stygian|floor 1[12]|dire mode|fearless|36 stars|9 star|lunar mode|lunar arcana|imaginarium'),
    ('news', r'everything you should know|summary|livestream|live stream|special program|free pulls|primogem(s)? count|freemogems|overview|\d+\+? free pulls|all the new changes|miliastra|is coming|new genshin .* update|what.s new'),
    ('advice', r'should you|you should pull|pull or skip|who should|which (new |limited )?(5 star )?character|must pull|worth|which free|before you pull|watch this before|who to pull|banner is (good|bad|fine|crazy|decent|okay|mid|amazing|not)|this banner|play genshin impact in'),
    ('events', r'\bevent\b|lantern rite|how to get|how to complete|surveying|sanctifying|how to earn|weapon skin|bomb-?nanza|achievement|parametric|xp books|how to play!?$|- how to play'),
    ('guides', r'guide|build|\bkit\b|how to (use|play|build)|rotation|explain|best (weapon|artifact|team)|c6 your|needs to be c6|comparison|team comp|weapon for|damage|properly|in 1 min|in 2 min'),
    ('showcase', r'broken|is op\b|\bop!|showcase|review|c\d ?r\d|damage|cracked|one ?shot|destroy|gameplay|combo|insane skills|best .* ever|strongest|too good'),
    ('pulls', r'pull|wish|summon|50-?50|\blucky\b|\bluck\b|unlucky|pity|doubles|gacha|\bc6\b|\bc2\b|got (early|double)|constellation|\br5\b|rolls?\b|re-?roll|i got|unlocked|got .* early|streamer luck'),
    ('reacts', r'react|trailer|teaser|lore|animation|bts|first look|cutscene|story|archon quest'),
]


def category(title):
    tl = title.lower()
    if re.search(OTHER, tl) and not re.search(r'genshin', re.sub(r'#\S+', '', tl)):
        return 'other'
    for key, rx in RULES:
        if re.search(rx, tl):
            if key == 'showcase' and re.search(r'pull|wish|summon', tl):
                return 'pulls'
            return key
    return 'fun'


def clean(t):
    t = re.sub(r'\s*#\S+', '', t)
    t = re.sub(r'\s*[-|]\s*Genshi?m? Impact Shorts?\s*', '', t, flags=re.I)
    t = re.sub(r'^\[\s*hindi\s*\]\s*', '', t, flags=re.I)
    return t.strip(' |-–')


def short_views(n):
    n = int(n)
    for div, suf in ((1_000_000, 'M'), (1_000, 'K')):
        if n >= div:
            x = n / div
            return (f'{x:.1f}'.rstrip('0').rstrip('.') if x < 10 else f'{int(x)}') + suf
    return str(n)


def read_feed(path=None):
    if path:
        return Path(path).read_text(encoding='utf-8')
    req = urllib.request.Request(FEED, headers={'User-Agent': 'Mozilla/5.0 (vault-updater)'})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read().decode('utf-8')


def main():
    xml = read_feed(sys.argv[1] if len(sys.argv) > 1 else None)
    root = ET.fromstring(xml)
    page = (HERE / 'index.html').read_text(encoding='utf-8')
    base_ids = set(re.findall(r'\["([\w-]{11})",', page))
    out_path = HERE / 'latest.json'
    data = json.loads(out_path.read_text(encoding='utf-8')) if out_path.exists() else {'new': [], 'views': {}}
    new = {v['id']: v for v in data.get('new', [])}
    views = dict(data.get('views', {}))

    for e in root.findall('a:entry', NS):
        vid = e.findtext('yt:videoId', namespaces=NS)
        raw_title = e.findtext('a:title', namespaces=NS) or ''
        link = (e.find('a:link', NS).get('href') if e.find('a:link', NS) is not None else '')
        stat = e.find('m:group/m:community/m:statistics', NS)
        v = short_views(stat.get('views')) if stat is not None and stat.get('views') else ''
        if not vid:
            continue
        if vid in base_ids:
            if v:
                views[vid] = v
            continue
        new[vid] = {
            'id': vid,
            't': clean(raw_title),
            'k': 'S' if '/shorts/' in link else 'L',
            'v': v,
            'p': e.findtext('a:published', namespaces=NS),
            'c': new.get(vid, {}).get('c') or category(raw_title),
        }

    result = {'new': sorted(new.values(), key=lambda x: x['p'] or '', reverse=True), 'views': views}
    text = json.dumps(result, ensure_ascii=False, indent=1) + '\n'
    if not out_path.exists() or out_path.read_text(encoding='utf-8') != text:
        out_path.write_text(text, encoding='utf-8')
        print(f"latest.json updated: {len(result['new'])} new videos, {len(views)} view counts")
    else:
        print('No changes')


if __name__ == '__main__':
    main()
