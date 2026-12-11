#!/usr/bin/env python3
"""Check translation files against stepinn/i18n/de.json.

Usage (from the repository root):  python3 tools/stepinn/check_i18n.py [lang ...]
Without arguments every <lang>.json in stepinn/i18n/ is checked.
Exit code 0 means every checked file has exactly the German keys, no empty
values, and the same HTML tags as the German text.
"""
import collections, glob, json, os, re, sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DIR = os.path.join(ROOT, 'stepinn', 'i18n')
TAG = re.compile(r'<[^>]+>')
ENT = re.compile(r'&(?!(?:amp|shy|nbsp|lt|gt|quot);)')


def check(code, de):
    path = os.path.join(DIR, code + '.json')
    if not os.path.exists(path):
        return [f'{code}: file missing']
    try:
        d = json.load(open(path, encoding='utf-8'))
    except Exception as e:
        return [f'{code}: invalid JSON ({e})']
    errs = []
    for k in de:
        if k not in d:
            errs.append(f'{code}: missing key {k}')
            continue
        v = d[k]
        if not isinstance(v, str) or not v.strip():
            errs.append(f'{code}: empty value for {k}')
            continue
        if collections.Counter(TAG.findall(de[k])) != collections.Counter(TAG.findall(v)):
            errs.append(f'{code}: HTML tags differ in {k}\n     de: {TAG.findall(de[k])}\n     {code}: {TAG.findall(v)}')
        if ENT.search(v):
            errs.append(f'{code}: bare "&" in {k} — write &amp;')
        if k.startswith(('title.', 'desc.')) and ('<' in v or '&' in v.replace('&amp;', '')):
            errs.append(f'{code}: {k} must be plain text')
    for k in d:
        if k not in de:
            errs.append(f'{code}: unknown key {k}')
    return errs


def main():
    de = json.load(open(os.path.join(DIR, 'de.json'), encoding='utf-8'))
    codes = sys.argv[1:] or sorted(os.path.basename(p)[:-5] for p in glob.glob(os.path.join(DIR, '*.json')) if not p.endswith('de.json'))
    bad = 0
    for c in codes:
        errs = check(c, de)
        if errs:
            bad += 1
            print('\n'.join(errs))
        else:
            print(f'{c}: OK ({len(de)} keys)')
    sys.exit(1 if bad else 0)


if __name__ == '__main__':
    main()
