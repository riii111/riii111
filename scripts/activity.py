"""Public, non-fork default branches. Run from repository root with GH_TOKEN."""
import json
import os
import re
import subprocess
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import urlencode
from urllib.request import Request, urlopen

OWNER = 'riii111'
AREAS = {
    'harnexus': 'AI agent tooling', 'harnexus-crew': 'AI agent tooling',
    'harnexus-desk': 'AI agent tooling',
    'dotfiles': 'Dev environment', 'sabiql': 'Database tooling',
    'gh-loupe': 'PR automation', 'pr-wake': 'PR automation',
    'agents-retro': 'PR automation', 'terraleph': 'Infrastructure',
    'homebrew-tap': 'Infrastructure',
}
# 24x24 paths from https://github.com/simple-icons/simple-icons (CC0),
# plus a custom crescent for MoonBit. Keep monograms as a fallback.
ICONS = json.loads(Path(__file__).with_name('icons.json').read_text())
LANGUAGES = {
    'Rust': ('R', 'rs'), 'TypeScript': ('TS', 'ts tsx mts cts'),
    'JavaScript': ('JS', 'js jsx mjs cjs'), 'Python': ('Py', 'py pyi'),
    'MoonBit': ('☾', 'mbt mbti'), 'Go': ('Go', 'go'), 'Zig': ('Z', 'zig'),
    'Shell': ('>_', 'sh zsh bash fish'), 'Kotlin': ('Kt', 'kt kts'),
    'C++': ('C+', 'cpp cxx cc hpp'), 'C': ('C', 'c h'), 'Lua': ('L', 'lua'),
    'Ruby': ('Rb', 'rb'), 'Nix': ('N', 'nix'), 'SQL': ('DB', 'sql'),
    'HCL': ('Tf', 'tf hcl'), 'Java': ('J', 'java'), 'Swift': ('S', 'swift'),
    'CSS': ('#', 'css scss'), 'HTML': ('H', 'html'), 'Dart': ('D', 'dart'),
}
EXT = {ext: lang for lang, (_, exts) in LANGUAGES.items() for ext in exts.split()}
SKIP = re.compile(r'(^|/)(vendor|dist|build|target|node_modules|generated)/|[.](min|generated|gen|pb)[.]')

def languages(paths):
    result = set()
    for path in paths:
        path = path.lower()
        if SKIP.search(path):
            continue
        ext = path.rsplit('.', 1)[-1]
        if ext in EXT:
            result.add(EXT[ext])
    return result

def pages(path, **params):
    page = 1
    while True:
        query = urlencode(dict(params, page=page, per_page=100))
        req = Request('https://api.github.com/' + path + '?' + query,
                      headers={'Authorization': 'Bearer ' + os.environ['GH_TOKEN']})
        with urlopen(req, timeout=45) as response:
            items = json.load(response)
        yield from items
        if len(items) < 100:
            break
        page += 1

def changed_files(name, shas):
    # Fetch trees without file contents. No checkout, rename inference or diff truncation.
    with TemporaryDirectory() as tmp:
        subprocess.run(['git', 'clone', '--quiet', '--bare', '--single-branch',
                        '--no-tags', '--filter=blob:none',
                        f'https://github.com/{OWNER}/{name}.git', tmp], check=True)
        for sha in shas:
            raw = subprocess.check_output(['git', 'diff-tree', '--root', '--no-commit-id',
                                           '--no-renames', '--name-only', '-r', '-z', sha], cwd=tmp)
            yield raw.decode(errors='replace').split(chr(0))

def collect(start, end):
    areas, langs = Counter(), Counter()
    for repo in pages(f'users/{OWNER}/repos', type='owner', sort='full_name'):
        name = repo['name']
        if repo['private'] or repo['fork'] or name == OWNER or not repo['size']:
            continue
        if repo['pushed_at'] and repo['pushed_at'] < start:
            continue
        commits = pages(f'repos/{OWNER}/{name}/commits', author=OWNER,
                        sha=repo['default_branch'], since=start, until=end)
        shas = {c['sha'] for c in commits if len(c['parents']) <= 1
                and start <= c['commit']['committer']['date'] < end}
        if shas:
            areas[AREAS.get(name, 'Other')] += len(shas)
            for paths in changed_files(name, sorted(shas)):
                langs.update(languages(paths))
    return areas, langs

def render(areas, langs, period, mobile, dark, sample=False):
    fg, muted, copper, track = (('#eceae2', '#adb6c0', '#e4ab85', '#29323c') if dark
                                else ('#292d29', '#525c66', '#9f5633', '#e2e6ea'))
    height = 561 if mobile else 228
    svg = [f'<svg xmlns="http://www.w3.org/2000/svg" width="640" height="{height}" viewBox="0 0 640 {height}" font-family="Arial, sans-serif" fill="{fg}">',
           f'<title>Public activity · {period}</title>']

    def label(x, y, text, size, color=fg, anchor='start', weight=400):
        svg.append(f'<text x="{x}" y="{y}" font-size="{size}" fill="{color}" text-anchor="{anchor}" font-weight="{weight}">{text}</text>')

    def rect(x, y, w, h, color):
        svg.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="3" fill="{color}"/>')

    rect(6, 1, 628, 1, track)
    label(6, 39 if mobile else 31, 'Recent activity', 26 if mobile else 22, weight=600)
    label(634, 39 if mobile else 31, period, 20 if mobile else 14, muted, 'end')
    for i, counts in enumerate([areas, langs]):
        x = 6 if mobile or not i else 333
        y = (84 + i * 260) if mobile else 67
        width = 628 if mobile else 301
        label(x, y, ['Project areas', 'Languages touched'][i], 23 if mobile else 16, weight=600)
        if not i or sample:
            note = '30 sampled' if i else f'{sum(areas.values())} commits'
            label(x + width, y, note, 19 if mobile else 13, muted, 'end')
        rows = sorted(counts.items(), key=lambda row: (-row[1], row[0]))[:5]
        if not rows:
            label(x, y + 30, 'No activity', 16, muted)
        for j, (name, count) in enumerate(rows):
            baseline = y + (j + 1) * (38 if mobile else 29)
            left = x + (208 if mobile else 137)
            bar = width - (left - x) - (66 if mobile else 42)
            if i:
                side = 27 if mobile else 18
                center = baseline - (8 if mobile else 6)
                if name in ICONS:
                    transform = f'translate({x} {center - side / 2}) scale({side / 24})'
                    svg.append(f'<path transform="{transform}" fill="{copper}" d="{ICONS[name]}"/>')
                else:
                    label(x + side / 2, baseline, LANGUAGES[name][0],
                          17 if mobile else 12, copper, 'middle', 700)
            label(x + ((41 if mobile else 28) if i else 0), baseline, name, 22 if mobile else 15)
            for length, color in [(bar, track), (round(bar * count / rows[0][1], 2), copper)]:
                rect(left, baseline - (13 if mobile else 9), length, 9 if mobile else 6, color)
            label(x + width, baseline, count, 21 if mobile else 15, fg, 'end')
    return '\n'.join(svg + ['</svg>', ''])

def write(areas, langs, period, sample=False):
    for mobile in (True, False):
        for dark in (True, False):
            suffix = ('mobile-' if mobile else '') + ('dark' if dark else 'light')
            Path(f'assets/activity-{suffix}.svg').write_text(render(areas, langs, period, mobile, dark, sample))

if __name__ == '__main__':
    end = datetime.now(timezone(timedelta(hours=9))).replace(hour=0, minute=0, second=0, microsecond=0)
    start = end - timedelta(days=30)
    def utc(t):
        return t.astimezone(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
    write(*collect(utc(start), utc(end)), f'{start:%b %d} – {end - timedelta(days=1):%b %d} · 30 days')
