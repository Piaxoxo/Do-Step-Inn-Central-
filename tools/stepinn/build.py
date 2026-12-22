#!/usr/bin/env python3
"""Build the Do Step Inn umbrella site (stepinn/*.html) from the page bodies in pages/.

Run from the repository root:  python3 tools/stepinn/build.py

Each page body is wrapped in the shared header and footer. Every element that
carries a data-t="key" attribute is translatable: its German content is
collected into stepinn/i18n/de.json, which is the source for the other
language files (stepinn/i18n/<lang>.json, same keys).
"""
import json, os, re, sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SRC = os.path.join(ROOT, 'tools', 'stepinn', 'pages')
OUT = os.path.join(ROOT, 'stepinn')
V = '10'  # cache-busting version for css/js/i18n

LANGS = [('de', 'Deutsch'), ('en', 'English'), ('es', 'Español'), ('fr', 'Français'), ('it', 'Italiano'),
         ('pt', 'Português'), ('nl', 'Nederlands'), ('pl', 'Polski'), ('cs', 'Čeština'), ('sk', 'Slovenčina'),
         ('hu', 'Magyar'), ('ro', 'Română'), ('hr', 'Hrvatski'), ('ru', 'Русский'), ('uk', 'Українська'),
         ('tr', 'Türkçe'), ('zh', '中文'), ('ja', '日本語'), ('ko', '한국어'), ('ar', 'العربية')]

PAGES = {
    'index': dict(nav='start', hero=True, map=True, book=True,
                  title='Do Step Inn — 4 Häuser in Wien',
                  desc='Do Step Inn — ein familiengeführter Wiener Betrieb mit vier Häusern: Home, Central, Living und Be Free. Überblick, interaktive Karte mit Routen und einfache Buchung.'),
    'haeuser': dict(nav='houses', hero=True, map=True, book=True,
                    title='Unsere Häuser — Do Step Inn',
                    desc='Die vier Häuser des Do Step Inn in Wien: Home, Central, Living und Be Free Hostel — mit Fotos, Lage, Route und direkter Buchung.'),
    'historie': dict(nav='story', hero=True,
                     title='Historie — Do Step Inn',
                     desc='Die Geschichte des Do Step Inn — ein klassischer Wiener Familienbetrieb über drei Generationen. Und unser Verständnis von sozialer und ökologischer Verantwortung.'),
    'impressum': dict(title='Impressum — Do Step Inn',
                      desc='Impressum und Offenlegung der Kern Beherbergungsbetriebs GmbH — Marke Do Step Inn, Wien.'),
    'datenschutz': dict(title='Datenschutz — Do Step Inn',
                        desc='Datenschutzerklärung der Kern Beherbergungsbetriebs GmbH (Do Step Inn).'),
    'agb': dict(title='AGB — Do Step Inn',
                desc='Allgemeine Geschäftsbedingungen der Kern Beherbergungsbetriebs GmbH (Do Step Inn).'),
}

# German strings that only exist in JavaScript (route cards, map popups).
EXTRA = {
    'x.home.sub': 'gegenüber Westbahnhof',
    'x.central.sub': 'am Hauptbahnhof',
    'x.living.sub': 'Meidling',
    'x.befree.sub': 'nahe Westbahnhof',
    'c.web': 'Website ↗',
}

MARQUEE = ('<span>Home</span><i>✺</i><span>Central</span><i>✺</i><span>Living</span><i>✺</i><span>Be Free</span><i>✺</i>'
           '<span data-t="i.mq1">4 Häuser</span><i>✺</i><span data-t="i.mq2">1 Familie</span><i>✺</i>'
           '<span data-t="i.mq3">Mitten in Wien</span><i>✺</i>')

GLOBE = ('<svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true">'
         '<circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3c2.8 3 2.8 15 0 18M12 3c-2.8 3-2.8 15 0 18"/></svg>')

# Decides the language before first paint, so returning visitors do not see German flash by.
HEAD_JS = ("(function(){var L=%s,l='de';try{var q=new URLSearchParams(location.search).get('lang'),"
           "s=localStorage.getItem('dsi-lang');if(q&&L.indexOf(q)>-1){l=q;localStorage.setItem('dsi-lang',q)}"
           "else if(s&&L.indexOf(s)>-1){l=s}else{var n=navigator.languages||[navigator.language||'de'];"
           "for(var i=0;i<n.length;i++){var c=String(n[i]).slice(0,2).toLowerCase();if(L.indexOf(c)>-1){l=c;break}}}}"
           "catch(e){}window.__dsiLang=l;if(l!=='de')document.documentElement.classList.add('i18n-wait')})();"
           % json.dumps([c for c, _ in LANGS]))


def head(name, p):
    leaflet = '\n<link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.9.4/leaflet.min.css" />' if p.get('map') else ''
    return f'''<!DOCTYPE html>
<html lang="de">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover" />
<title>{p['title']}</title>
<meta name="description" content="{p['desc']}" />
<meta name="robots" content="noindex" />
<meta name="theme-color" content="#17110A" />
<script>{HEAD_JS}</script>
<link rel="preload" href="/assets/fonts/stepinn/unbounded-latin-wght-normal.woff2" as="font" type="font/woff2" crossorigin />
<link rel="stylesheet" href="/stepinn/style.css?v={V}" />{leaflet}
</head>
<body data-page="{name}" class="{'has-hero' if p.get('hero') else 'plain'}">
'''


def header(p):
    cur = p.get('nav')
    def a(key, href, tkey, label):
        c = ' aria-current="page"' if cur == key else ''
        return f'<a href="{href}" data-t="{tkey}"{c}>{label}</a>'
    langs = ''.join(f'<button type="button" role="menuitem" data-lang="{c}" lang="{c}">{n}</button>' for c, n in LANGS)
    return f'''<header class="top" id="top">
  <a class="brand" href="/stepinn/" aria-label="Do Step Inn — Start">Do Step <b>Inn</b></a>
  <nav class="nav" id="nav" aria-label="Hauptnavigation">
    {a('start', '/stepinn/', 'c.n.start', 'Start')}
    {a('houses', '/stepinn/haeuser', 'c.n.houses', 'Unsere Häuser')}
    {a('story', '/stepinn/historie', 'c.n.story', 'Historie')}
    {a('map', '/stepinn/#karte', 'c.n.map', 'Karte')}
  </nav>
  <div class="top__r">
    <div class="lang">
      <button class="lang__btn" type="button" aria-haspopup="true" aria-expanded="false" aria-label="Sprache wählen · Choose language">{GLOBE}<span class="lang__cur">DE</span></button>
      <div class="lang__menu" role="menu" hidden>{langs}</div>
    </div>
    <a class="btn btn--p top__book" href="/stepinn/#buchen" data-t="c.book">Jetzt buchen</a>
    <button class="burger" type="button" aria-label="Menü" aria-expanded="false" aria-controls="nav"><span></span><span></span></button>
  </div>
</header>

<main>
'''


def footer(p):
    scripts = [f'<script src="/stepinn/site.js?v={V}"></script>']
    if p.get('map'):
        scripts.append('<script src="https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.9.4/leaflet.min.js" onload="initMap()" defer></script>')
    if p.get('book'):
        scripts.append('<link href="https://ibe.uphotel.agency/ibe.min.css" rel="stylesheet" />')
        scripts.append('<script type="text/javascript" src="https://ibe.uphotel.agency/ibe.min.js"></script>')
    return '''</main>

<footer class="footer">
  <div class="footer__word" aria-hidden="true"><span data-speed-x="-0.12">Do Step Inn</span></div>
  <div class="wrap">
    <div class="footer__grid">
      <div>
        <a class="brand" href="/stepinn/">Do Step <b>Inn</b></a>
        <p class="footer__tag" data-t="c.f.tag">Ein eigentümergeführter Wiener Familienbetrieb — 3 Generationen, 4 Häuser, echte Wiener Gastlichkeit.</p>
      </div>
      <div>
        <h4 data-t="c.n.houses">Unsere Häuser</h4>
        <ul>
          <li><a href="https://dostepinnhome.com" target="_blank" rel="noopener">Do Step Inn — Home ↗</a></li>
          <li><a href="https://dostepinncentral.at" target="_blank" rel="noopener">Do Step Inn — Central ↗</a></li>
          <li><a href="https://dostepinn-living.at" target="_blank" rel="noopener">Do Step Inn — Living ↗</a></li>
          <li><a href="https://befree-hostel.com" target="_blank" rel="noopener">Be Free Hostel ↗</a></li>
        </ul>
      </div>
      <div>
        <h4 data-t="c.f.pages">Seiten</h4>
        <ul>
          <li><a href="/stepinn/" data-t="c.n.start">Start</a></li>
          <li><a href="/stepinn/haeuser" data-t="c.n.houses">Unsere Häuser</a></li>
          <li><a href="/stepinn/historie" data-t="c.n.story">Historie</a></li>
          <li><a href="/stepinn/#karte" data-t="c.n.map">Karte</a></li>
          <li><a href="/stepinn/#buchen" data-t="c.book">Jetzt buchen</a></li>
          <li><a href="/stepinn/#kontakt" data-t="c.f.contact">Kontakt</a></li>
        </ul>
      </div>
      <div>
        <h4 data-t="c.f.legal">Rechtliches</h4>
        <ul>
          <li><a href="/stepinn/impressum" data-t="c.l.imp">Impressum</a></li>
          <li><a href="/stepinn/datenschutz" data-t="c.l.priv">Datenschutz</a></li>
          <li><a href="/stepinn/agb" data-t="c.l.agb">AGB</a></li>
        </ul>
      </div>
      <div>
        <h4 data-t="c.f.contact">Kontakt</h4>
        <ul class="footer__ct">
          <li><small data-t="c.ct.solo.h">Einzelgäste</small><a href="tel:+4369919232769">+43 699 192 32 769</a><a href="mailto:office@dostepinn.at">office@dostepinn.at</a></li>
          <li><small data-t="c.ct.grp.h">Gruppen &amp; Firmen</small><a href="tel:+436763682844">+43 676 368 28 44</a><a href="mailto:reservierung@dostepinn.at">reservierung@dostepinn.at</a></li>
        </ul>
      </div>
    </div>
    <div class="footer__legal">
      <span>© <span id="yr">2026</span> Do Step Inn · Wien</span>
      <span>Kern Beherbergungsbetriebs GmbH</span>
    </div>
  </div>
</footer>

''' + '\n'.join(scripts) + '\n</body>\n</html>\n'


T_RE = re.compile(r'<(\w+)\b([^>]*?)\sdata-t="([^"]+)"([^>]*)>(.*?)</\1>', re.S)


def collect(html, strings, where):
    for tag, _, key, _, inner in T_RE.findall(html):
        inner = inner.strip()
        if re.search(r'<%s\b' % tag, inner):
            sys.exit(f'{where}: <{tag} data-t="{key}"> contains a nested <{tag}> — not supported')
        if key in strings and strings[key] != inner:
            sys.exit(f'{where}: key "{key}" is used with two different German texts:\n  {strings[key]}\n  {inner}')
        strings[key] = inner
    if html.count('data-t="') != len(T_RE.findall(html)):
        sys.exit(f'{where}: a data-t element could not be parsed')


def main():
    strings = {}
    for name, p in PAGES.items():
        body = open(os.path.join(SRC, name + '.html'), encoding='utf-8').read().replace('@@MARQUEE@@', MARQUEE)
        html = head(name, p) + header(p) + body + footer(p)
        collect(html, strings, name)
        strings['title.' + name] = p['title']
        strings['desc.' + name] = p['desc']
        open(os.path.join(OUT, name + '.html'), 'w', encoding='utf-8').write(html)
    strings.update(EXTRA)
    os.makedirs(os.path.join(OUT, 'i18n'), exist_ok=True)
    with open(os.path.join(OUT, 'i18n', 'de.json'), 'w', encoding='utf-8') as f:
        json.dump(dict(sorted(strings.items())), f, ensure_ascii=False, indent=1)
        f.write('\n')
    print(f'built {len(PAGES)} pages, {len(strings)} strings')
    # report translation coverage
    for code, _ in LANGS[1:]:
        path = os.path.join(OUT, 'i18n', code + '.json')
        if not os.path.exists(path):
            print(f'  {code}: MISSING'); continue
        d = json.load(open(path, encoding='utf-8'))
        miss = [k for k in strings if k not in d]
        extra = [k for k in d if k not in strings]
        if miss or extra:
            print(f'  {code}: {len(miss)} missing, {len(extra)} stale', miss[:5])


if __name__ == '__main__':
    main()
