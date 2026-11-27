import argparse
import csv
import hashlib
import io
import json
import os
from pathlib import Path
import random
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import zipfile

BANDS = [('tiny', '100..999', 2), ('small', '1000..4999', 3), ('medium', '5000..24999', 3), ('large', '25000..100000', 2)]
TOKENS = re.compile(r'//[^\n]*|/\*[\s\S]*?\*/|"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\'|`(?:\\.|[^`\\])*`|(?P<call>(?<![\w$.])fetch\s*\()', re.MULTILINE)
EXTENSIONS = {'.js', '.jsx', '.mjs', '.cjs', '.ts', '.tsx', '.vue', '.svelte'}
EXCLUDE = {'node_modules', 'test', 'tests', '__tests__', 'e2e', 'scripts', 'dist', 'build', 'vendor', '.git', 'fixtures', 'perf', 'bench', 'benchmarks'}

def find_fetch(z):
    hits = []
    for entry in z.infolist():
        parts = entry.filename.split('/')[1:]
        if entry.is_dir() or not parts or Path(parts[-1]).suffix not in EXTENSIONS:
            continue
        if any(p in EXCLUDE for p in parts) or re.search(r'\.(test|spec)\.', parts[-1]):
            continue
        source = z.read(entry).decode('utf-8', errors='replace')
        for match in TOKENS.finditer(source):
            if match.group('call'):
                prefix = source[max(0, match.start()-30):match.start()]
                if re.search(r'function\s*$', prefix):
                    continue
                line = source.count('\n', 0, match.start()) + 1
                hits.append({'file': '/'.join(parts), 'line': line,
                             'code': source.splitlines()[line-1].strip()})
    return hits

def get(url, api=False):
    headers = {'User-Agent': 'js-ts-application-test-sampler', 'Accept': 'application/vnd.github+json' if api else '*/*'}
    if api and os.environ.get('GITHUB_TOKEN'):
        headers['Authorization'] = 'Bearer ' + os.environ['GITHUB_TOKEN']
    for attempt in range(5):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=90) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code not in (403, 429, 500, 502, 503, 504) or attempt == 4:
                raise
            delay = max(2 ** attempt, int(e.headers.get('Retry-After', '0')))
            if e.headers.get('X-RateLimit-Remaining') == '0':
                delay = max(delay, int(e.headers.get('X-RateLimit-Reset', '0')) - int(time.time()) + 2)
            if delay > 120:
                raise RuntimeError('GitHub rate limit maxed out; try again later or set GITHUB_TOKEN') from e
            time.sleep(delay)
    raise RuntimeError(url)

def api(path):
    return json.loads(get('https://api.github.com/' + path, api=True))

def save(path, obj):
    path.write_text(json.dumps(obj, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')

def search(out):
    pools = {}
    for band, size, count in BANDS:
        found = {}
        queries = []
        for lang in ('JavaScript', 'TypeScript'):
            q = f'app in:name,description language:{lang} size:{size} stars:>=20 archived:false fork:false is:public'
            queries.append(q)
            data = api('search/repositories?' + urllib.parse.urlencode(
                {'q': q, 'sort': 'stars', 'order': 'desc', 'per_page': 100, 'page': 1}))
            if data.get('incomplete_results'):
                raise RuntimeError('Incomplete GitHub search results; try again')
            for repo in data['items']:
                if repo.get('license') and repo['license'].get('spdx_id') not in (None, 'NOASSERTION'):
                    found[repo['full_name']] = repo
            time.sleep(7)
        pools[band] = {'queries': queries, 'items': list(found.values())}
        print(f'{band}: {len(found)} licensed candidates', flush=True)
    save(out / 'search-pools.json', pools)
    return pools

def candidates(out, pools, seed):
    rng = random.Random(seed)
    ordered = {}
    for band, size, count in BANDS:
        items = sorted(pools[band]['items'], key=lambda r: r['full_name'])
        rng.shuffle(items)
        ordered[band] = items
    save(out / 'candidate-order.json', {b: [r['full_name'] for r in rs] for b, rs in ordered.items()})
    return ordered

def main():
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--out', type=Path, default=Path('app-sample'))
    p.add_argument('--seed', type=int, default=20261122)
    p.add_argument('--search-only', action='store_true')
    p.add_argument('--approved', type=Path, help='Optional reviewed {band: [owner/repo]} JSON')
    p.add_argument('--pool', type=Path, help='Use a saved search-pools.json instead of a fresh search')
    p.add_argument('--pins', type=Path, help='Use commits from a previous manifest.json')
    args = p.parse_args()
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    poolfile = out / 'search-pools.json'
    if args.pool:
        pools = json.loads(args.pool.read_text(encoding='utf-8'))
        save(poolfile, pools)
    else:
        pools = json.loads(poolfile.read_text(encoding='utf-8')) if poolfile.exists() else search(out)
    ordered = candidates(out, pools, args.seed)
    if args.search_only:
        for band, repos in ordered.items():
            for r in repos[:15]:
                print(band, r['full_name'], r['size'], r['language'], r.get('description'))
        return
    approved = json.loads(args.approved.read_text(encoding='utf-8')) if args.approved else None
    pins = {r['repository']: r['commit'] for r in json.loads(args.pins.read_text(encoding='utf-8'))['repositories']} if args.pins else {}
    existing_records = {}
    if (out / 'manifest.json').exists():
        existing_records = {r['repository']: r for r in json.loads((out / 'manifest.json').read_text(encoding='utf-8'))['repositories']}
    records = []
    rejections = []
    for band, size, count in BANDS:
        selected = 0
        for repo in ordered[band]:
            name = repo['full_name']
            if approved and name not in approved.get(band, []):
                continue
            branch = urllib.parse.quote(repo['default_branch'], safe='')
            try:
                if args.pins and name not in pins:
                    raise RuntimeError(f'Missing commit pin for {name}; supply --approved as well')
                commit = pins.get(name) or api(f'repos/{name}/commits/{branch}')['sha']
                raw = f'https://raw.githubusercontent.com/{name}/{commit}/package.json'
                package = json.loads(get(raw))
            except urllib.error.HTTPError as e:
                if e.code != 404:
                    raise
                rejections.append({'repository': name, 'reason': 'No root package.json'})
                continue
            scripts = package.get('scripts', {})
            run_scripts = {k: v for k, v in scripts.items() if k in ('start', 'dev', 'serve', 'develop')}
            if not run_scripts:
                rejections.append({'repository': name, 'reason': 'No root start/dev/serve/develop script'})
                continue
            archive_url = f'https://codeload.github.com/{name}/zip/{commit}'
            print(f'Downloading {band}: {name}@{commit[:12]}', flush=True)
            data = get(archive_url)
            dest = out / 'repositories' / name.replace('/', '__')
            if dest.exists():
                previous = existing_records.get(name, {})
                if previous.get('commit') != commit or previous.get('archive_sha256') != hashlib.sha256(data).hexdigest():
                    raise RuntimeError(f'Refusing to overwrite {dest}: snapshot does not match prior manifest')
            with zipfile.ZipFile(io.BytesIO(data)) as z:
                fetch_hits = find_fetch(z)
                if not fetch_hits:
                    rejections.append({'repository': name, 'reason': 'No direct fetch() call in application source code'})
                    save(out / 'rejections.json', rejections)
                    print(f'Skipping {name}: no application fetch() call', flush=True)
                    continue
                entries = []
                for item in z.infolist():
                    parts = item.filename.split('/')[1:]
                    if not parts or not any(parts):
                        continue
                    target = dest.joinpath(*parts).resolve()
                    if not target.is_relative_to(dest.resolve()) or (item.external_attr >> 16) & 0o170000 == 0o120000:
                        raise RuntimeError(f'Unsafe archive entry: {item.filename}')
                    entries.append((item, target))
                for item, target in entries:
                    if item.is_dir():
                        target.mkdir(parents=True, exist_ok=True)
                    else:
                        target.parent.mkdir(parents=True, exist_ok=True)
                        payload = z.read(item)
                        if target.exists():
                            if target.read_bytes() != payload:
                                raise RuntimeError(f'Refusing to overwrite modified file: {target}')
                        else:
                            target.write_bytes(payload)
                        mode = (item.external_attr >> 16) & 0o777
                        if mode:
                            target.chmod(mode)
            records.append({'repository': name, 'url': repo['html_url'], 'band': band, 'ssh_url': f'git@github.com:{name}.git', 'clone_ssh': f'git clone git@github.com:{name}.git', 'fetch_examples': fetch_hits, 'fetch_example_count': len(fetch_hits), 'fetch_evidence': fetch_hits[0], 'fetch_source_url': f'https://github.com/{name}/blob/{commit}/{urllib.parse.quote(fetch_hits[0]["file"], safe="/")}#L{fetch_hits[0]["line"]}', 'language': repo['language'], 'github_size_kb': repo['size'], 'license': repo['license']['spdx_id'], 'commit': commit, 'source_url': archive_url, 'archive_sha256': hashlib.sha256(data).hexdigest(), 'archive_bytes': len(data), 'source_files': sum(1 for f in dest.rglob('*') if f.is_file()), 'directory': str(dest.relative_to(out)), 'description': repo.get('description'), 'run_scripts': run_scripts, 'engines': package.get('engines'), 'package_manager': package.get('packageManager')})
            save(out / 'manifest.json', {'seed': args.seed, 'repositories': records, 'rejections': rejections})
            selected += 1
            if selected == count:
                break
        if selected != count:
            raise RuntimeError(f'{band}: needed {count}, found {selected}; inspect candidate pool')
    with (out / 'manifest.csv').open('w', newline='', encoding='utf-8') as f:
        fields = ['repository', 'band', 'language', 'github_size_kb', 'ssh_url', 'clone_ssh', 'fetch_example_count', 'fetch_source_url', 'license', 'commit', 'directory']
        writer = csv.DictWriter(f, fields, extrasaction='ignore')
        writer.writeheader()
        writer.writerows(records)
    print(f'Complete: {len(records)} applications in {out}', flush=True)

if __name__ == '__main__':
    main()
