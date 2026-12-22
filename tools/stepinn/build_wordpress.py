#!/usr/bin/env python3
"""Turn the built Step Inn pages into copy-paste HTML for WordPress (Elementor "HTML" widget).

Each page becomes one self-contained snippet: markup, CSS, JavaScript, the translations that page
needs, and subsetted fonts as data URIs (the privacy policy says fonts are self-hosted, so nothing is
loaded from a font CDN). Photos and logos load from the published site by default, so nothing has to be
uploaded; with --media /wp-content/uploads/YYYY/MM/ they come from the WordPress media library instead (a
ZIP with the renamed files is written for that).

All CSS selectors are re-rooted under #dsi so the WordPress theme and Elementor's kit styles cannot
override them, and the Elementor wrappers around the widget are stretched to full width.

Also writes alle-seiten-in-einem.html: every page in one snippet, switched by the address (#/haeuser, …).

Usage:  python3 tools/stepinn/build.py && python3 tools/stepinn/build_wordpress.py [--media https://do-step-inn-central.vercel.app | /wp-content/uploads/2026/12/] [--out wordpress]
"""
import argparse, base64, html, io, json, os, re, subprocess, sys, tempfile, zipfile

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
SITE = os.path.join(ROOT, 'stepinn')

PAGES = [  # (built page, output file, WordPress slug, German page name for the header comment)
    ('index', '1-startseite.html', '', 'Startseite'),
    ('haeuser', '2-unsere-haeuser.html', 'haeuser', 'Unsere Häuser'),
    ('historie', '3-historie.html', 'historie', 'Historie'),
    ('impressum', '4-impressum.html', 'impressum', 'Impressum'),
    ('datenschutz', '5-datenschutz.html', 'datenschutz', 'Datenschutz'),
    ('agb', '6-agb.html', 'agb', 'AGB'),
]
SLUG = {p: s for p, _, s, _ in PAGES}
JS_KEYS = ['x.home.sub', 'x.central.sub', 'x.living.sub', 'x.befree.sub', 'c.route', 'c.web']

# Elementor puts the widget inside boxed, padded containers; open them up to the full width
# and drop transforms, which would break the fixed header and the sticky house cards.
ELEMENTOR_FIX = (
    ':is(.e-con,.e-con-inner,.elementor-section,.elementor-container,.elementor-column,.elementor-widget-wrap,'
    '.elementor-widget,.elementor-widget-container):has(#dsi){max-width:none!important;width:100%!important;'
    'padding:0!important;margin:0!important;gap:0!important;overflow:visible!important;transform:none!important;'
    'filter:none!important;animation:none!important;--content-width:100%;--padding-top:0px;--padding-right:0px;'
    '--padding-bottom:0px;--padding-left:0px;--gap:0px;--row-gap:0px;--column-gap:0px}'
)
# Theme defaults (button colours, link colours, heading margins) leak into elements our CSS leaves at
# browser defaults; :where() keeps these resets weaker than every real #dsi rule.
RESET = (
    # values match the browser defaults the original pages were designed against
    '#dsi :where(button){font:inherit;line-height:normal;color:inherit;background:none;border:0;padding:1px 6px;'
    'margin:0;border-radius:0;text-transform:none;letter-spacing:inherit;box-shadow:none;min-height:0}'
    '#dsi :where(a){text-decoration:underline}#dsi :where(a):hover{color:inherit}'
    '#dsi :where(h1,h2,h3,h4){font-family:inherit;color:inherit;margin-top:0;line-height:inherit;font-weight:bold}'
    '#dsi :where(img){height:auto;border-radius:0;box-shadow:none}'
    '#dsi :where(ul,ol){margin-top:0}'
)


# ---------- CSS: re-root every selector under #dsi ----------
def split_top(s, sep=','):
    out, depth, cur = [], 0, ''
    for ch in s:
        if ch in '([': depth += 1
        elif ch in ')]': depth -= 1
        if ch == sep and depth == 0:
            out.append(cur); cur = ''
        else:
            cur += ch
    out.append(cur)
    return out


def first_token(sel):
    """Split off the first compound selector (up to the first top-level space)."""
    depth = 0
    for i, ch in enumerate(sel):
        if ch in '([': depth += 1
        elif ch in ')]': depth -= 1
        elif ch == ' ' and depth == 0:
            return sel[:i], sel[i + 1:].strip()
    return sel, ''


def scope(sel):
    sel = sel.strip()
    if not sel or sel == ':root':
        return sel
    tok, rest = first_token(sel)
    if tok.startswith('html'):                      # html stays outside the snippet
        if not rest:
            return tok
        r_tok, r_rest = first_token(rest)
        if r_tok.startswith('body'):
            return (tok + ' #dsi' + r_tok[4:] + (' ' + r_rest if r_rest else '')).strip()
        return f'{tok} #dsi {rest}'
    if tok.startswith('.nav-open'):                 # site.js toggles this class on <html>
        if rest == 'body':                          # scroll lock while the phone menu is open: whole page
            return sel
        return f'{tok} #dsi {rest}'.strip()
    if tok.startswith(':lang(') or tok.startswith('[dir='):  # language/direction live on <html>
        return f'{tok} #dsi {rest}'.strip()
    if tok.startswith('body'):
        return ('#dsi' + tok[4:] + (' ' + rest if rest else '')).strip()
    return '#dsi ' + sel


def scope_css(css):
    out, i, n = [], 0, len(css)
    while i < n:
        if css.startswith('/*', i):
            j = css.index('*/', i) + 2; i = j; continue
        if css[i].isspace():
            out.append(css[i]); i += 1; continue
        b = css.index('{', i)
        head = css[i:b].strip()
        # find the matching closing brace
        depth, j = 0, b
        while True:
            if css[j] == '{': depth += 1
            elif css[j] == '}':
                depth -= 1
                if depth == 0: break
            j += 1
        body = css[b + 1:j]
        if head.startswith('@media') or head.startswith('@supports'):
            out.append(head + '{' + scope_css(body) + '}')
        elif head.startswith('@'):                  # @font-face, @keyframes: unchanged
            out.append(head + '{' + body + '}')
        else:
            out.append(','.join(scope(s) for s in split_top(head)) + '{' + body + '}')
        i = j + 1
    return ''.join(out)


# ---------- fonts: subset to the characters the site really uses ----------
def used_chars(pages_html, dicts):
    text = ''
    for h in pages_html:
        text += html.unescape(re.sub(r'<[^>]+>', ' ', h))
    for d in dicts.values():
        for v in d.values():
            text += html.unescape(re.sub(r'<[^>]+>', ' ', v))
    text += open(os.path.join(SITE, 'site.js'), encoding='utf-8').read()
    chars = set(text) | set(text.upper()) | set(text.lower())
    chars |= set(chr(c) for c in range(0x20, 0x7f))
    chars |= set('–—„“”‚‘’«»…→↗←↖·©®€✺ ')
    return ''.join(sorted(c for c in chars if c.isprintable() or c == ' '))


def subset_font(path, chars):
    with tempfile.TemporaryDirectory() as td:
        txt = os.path.join(td, 'chars.txt'); out = os.path.join(td, 'out.woff2')
        open(txt, 'w', encoding='utf-8').write(chars)
        subprocess.run([sys.executable, '-m', 'fontTools.subset', path, f'--text-file={txt}', '--flavor=woff2',
                        f'--output-file={out}', '--layout-features=*', '--no-hinting', '--desubroutinize'],
                       check=True, capture_output=True)
        return open(out, 'rb').read()


def inline_fonts(css, chars):
    total = 0
    def rep(m):
        nonlocal total
        data = subset_font(os.path.join(ROOT, m.group(1).lstrip('/')), chars)
        total += len(data)
        return 'url(data:font/woff2;base64,' + base64.b64encode(data).decode() + ')'
    css = re.sub(r'url\((/assets/fonts/[^)]+\.woff2)\)', rep, css)
    return css, total


# ---------- page assembly ----------
def media_name(path):
    if path.startswith('/assets/img/logos/'):
        return 'dsi-logo-' + os.path.basename(path)
    return 'dsi-' + os.path.basename(path)


def img_url(media, path):
    """Photos either from the WordPress media library (renamed dsi-…) or straight from the published site."""
    if media.startswith('http') and not '/wp-content/' in media:
        return media.rstrip('/') + path
    return media + media_name(path)


def page_url(rest):
    name, _, frag = rest.partition('#')
    url = '/' if name in ('', 'index') else '/' + SLUG[name] + '/'
    return url + ('#' + frag if frag else '')


def transform_js(js, media):
    reps = [
        ("var page=doc.body.getAttribute('data-page')||'index';",
         "var page=(doc.getElementById('dsi')||doc.body).getAttribute('data-page')||'index';"),
        ("h.logo='/assets/img/logos/'+h.key+'.png';",
         "h.logo=" + json.dumps(img_url(media, '/assets/img/logos/X.png').replace('X.png', '')) + "+h.key+'.png';"),
        ("fetch('/stepinn/i18n/'+l+'.json?v='+V).then(function(r){if(!r.ok)throw 0;return r.json();})",
         "Promise.resolve((window.DSI_I18N||{})[l]).then(function(d){if(!d)throw 0;return d;})"),
        # Elementor's editor inserts scripts without firing onload, so also start the map once Leaflet is there.
        ("  if(typeof L!=='undefined')window.initMap();\n})();",
         "  if(typeof L!=='undefined')window.initMap();\n"
         "  var mt=setInterval(function(){if(typeof L!=='undefined'){clearInterval(mt);window.initMap();}},300);"
         "setTimeout(function(){clearInterval(mt);},20000);\n})();"),
    ]
    for a, b in reps:
        assert js.count(a) == 1, 'site.js changed, update build_wordpress.py: ' + a[:60]
        js = js.replace(a, b)
    return js.replace('</script', '<\\/script')


def build_page(name, css_scoped, js, dicts, media):
    src = open(os.path.join(SITE, name + '.html'), encoding='utf-8').read()
    head = src[:src.index('<body')]
    m = re.search(r'<body([^>]*)>(.*)</body>', src, re.S)
    attrs, body = m.group(1), m.group(2)
    page = re.search(r'data-page="([^"]+)"', attrs).group(1)
    cls = (re.search(r'class="([^"]*)"', attrs) or [None, ''])[1]
    head_js = re.search(r'<script>(\(function\(\)\{var L=.*?)</script>', head).group(1)
    has_map = 'leaflet.min.css' in head

    site_tag = re.search(r'<script src="/stepinn/site\.js\?v=\d+"></script>', body).group(0)
    body = body.replace(site_tag, '<script>' + js + '</script>')

    def rewrite(mm):
        attr, path = mm.group(1), mm.group(2)
        if path.startswith('/assets/img/'):
            return f'{attr}="{img_url(media, path.split("?")[0])}"'
        if path.startswith('/stepinn/'):
            return f'{attr}="{page_url(path[len("/stepinn/"):])}"'
        if path == '/stepinn':
            return f'{attr}="/"'
        raise SystemExit(f'{name}: unexpected path {path}')
    body = re.sub(r'\b(href|src)="(/[^"]*)"', rewrite, body)
    assert '"/assets/' not in body and '"/stepinn' not in body, name

    keys = set(re.findall(r'data-t="([^"]+)"', body)) | set(JS_KEYS) | {'title.' + page, 'desc.' + page}
    i18n = {l: {k: d[k] for k in sorted(keys) if k in d} for l, d in dicts.items()}
    i18n_js = 'window.DSI_I18N=' + json.dumps(i18n, ensure_ascii=False, separators=(',', ':')).replace('</', '<\\/') + ';'

    parts = [
        f'<!-- Do Step Inn · {dict((p, t) for p, _, _, t in PAGES)[name]} · Elementor: HTML-Widget, Seiten-Layout "Elementor Canvas" -->',
    ]
    if has_map:
        parts.append('<link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.9.4/leaflet.min.css" />')
    parts.append('<style>' + ELEMENTOR_FIX + RESET + css_scoped + '</style>')
    parts.append('<script>' + head_js + i18n_js + '</script>')
    parts.append(f'<div id="dsi" data-page="{page}" class="{cls}">' + body.strip() + '</div>')
    return '\n'.join(parts) + '\n'


# ---------- one snippet for the whole site ----------
# All pages in one HTML widget: each page's <main> sits in a <template>, a small router shows the one the
# address names (#/haeuser, #/historie, … ; #/haeuser/buchen jumps to a section on that page).
ONE_FILE = 'alle-seiten-in-einem.html'

ROUTER_JS = r'''(function(){
var root=document.getElementById('dsi'),view=document.getElementById('dsi-view'),cur=null;
function tpl(p){return root.querySelector('template[data-view="'+p+'"]');}
function show(p){
  var t=tpl(p)||tpl('index');p=t.getAttribute('data-view');
  /* the booking tool starts only once: its one live copy moves between the pages' booking boxes */
  var ibe=document.querySelector('ibe-up'),park=document.getElementById('dsi-ibe-park');
  if(ibe&&park&&view.contains(ibe))park.appendChild(ibe);
  view.innerHTML='';view.appendChild(t.content.cloneNode(true));
  var slot=view.querySelector('.dsi-ibe-slot');if(ibe&&slot)slot.parentNode.replaceChild(ibe,slot);
  root.setAttribute('data-page',p);root.className=t.getAttribute('data-class');
  root.querySelectorAll('.nav a[href^="#/"]').forEach(function(a){
    if(a.getAttribute('href')===(p==='index'?'#/':'#/'+p))a.setAttribute('aria-current','page');else a.removeAttribute('aria-current');
  });
  cur=p;return p;
}
function go(first){
  var h='';try{h=decodeURIComponent(location.hash.slice(1));}catch(e){}
  var p=null,f=h,changed=false;
  if(h.charAt(0)==='/'){
    var a=h.slice(1).split('/');
    if(a[0]&&!tpl(a[0])){            /* an address of the booking tool (#/booking/…): not a page */
      if(!first)return;
      a=['index','buchen'];
    }
    p=a[0]||'index';f=a[1]||'';
  }
  else if(f&&!(cur&&view.querySelector('[id="'+f.replace(/"/g,'')+'"]'))){
    var ts=root.querySelectorAll('template[data-view]');
    for(var i=0;i<ts.length;i++)if(ts[i].content.getElementById(f)){p=ts[i].getAttribute('data-view');break;}
  }
  if(!p)p=cur||'index';
  if(p!==cur){show(p);changed=true;if(!first&&window.dsiView)window.dsiView(cur);}
  var el=f&&document.getElementById(f);
  if(el)jump(el);else if(changed&&!first)window.scrollTo(0,0);
}
/* photos above the section are still loading and push it down: re-aim until they settle or the visitor scrolls */
var aim=0;
function jump(el){
  var id=++aim,n=0;el.scrollIntoView();
  function stop(){aim++;}
  ['wheel','touchstart','keydown'].forEach(function(ev){window.addEventListener(ev,stop,{once:true,passive:true});});
  (function again(){if(id!==aim||++n>12)return;setTimeout(function(){if(id===aim){el.scrollIntoView();again();}},250);})();
}
go(true);
window.addEventListener('hashchange',function(){go(false);});
root.addEventListener('click',function(e){
  /* a link to the page (or section) already showing: no hashchange fires, so scroll here */
  var a=e.target.closest('a[href^="#/"]');if(!a)return;
  var href=a.getAttribute('href');if(href!==(location.hash||'#/'))return;
  e.preventDefault();if(href.split('/')[2])go(false);else window.scrollTo(0,0);
});
})();'''

# Lets site.js redo its per-page work (route cards, translations, reveal, parallax, map) after a page switch.
VIEW_JS = (
    "  window.dsiView=function(p){page=p;renderRoutes();applyLang();"
    "pxEls=[].slice.call(doc.querySelectorAll('[data-speed],[data-speed-x]'));"
    "doc.querySelectorAll('#dsi-view .reveal').forEach(function(el){if(io)io.observe(el);else el.classList.add('in');});"
    "window.initMap();closeNav();requestParallax();};\n"
)


def onepage_js(js):
    a = "  var rl=doc.getElementById('routelist');\n  if(rl){"
    b = "    }).join('');\n  }\n"
    assert js.count(a) == 1 and js.count(b) == 1, 'site.js changed, update build_wordpress.py (routelist)'
    js = js.replace(a, "  function renderRoutes(){\n" + a).replace(b, b + "  }\n  renderRoutes();\n")
    end = js.rindex('})();')
    return js[:end] + VIEW_JS + js[end:]


def onepage_url(rest):
    name, _, frag = rest.partition('#')
    name = name or 'index'
    if name not in SLUG:
        raise SystemExit('unexpected link /stepinn/' + rest)
    url = '#/' if name == 'index' and not frag else '#/' + name
    return url + ('/' + frag if frag else '')


def build_onepage(css_scoped, js, dicts, media):
    def rewrite(mm):
        attr, path = mm.group(1), mm.group(2)
        if path.startswith('/assets/img/'):
            return f'{attr}="{img_url(media, path.split("?")[0])}"'
        if path.startswith('/stepinn/'):
            return f'{attr}="{onepage_url(path[len("/stepinn/"):])}"'
        if path == '/stepinn':
            return f'{attr}="#/"'
        raise SystemExit(f'unexpected path {path}')

    shell = None
    templates, keys = [], set(JS_KEYS)
    for name, *_ in PAGES:
        src = open(os.path.join(SITE, name + '.html'), encoding='utf-8').read()
        m = re.search(r'<body([^>]*)>(.*)</body>', src, re.S)
        body = re.sub(r'<script src="/stepinn/site\.js\?v=\d+"></script>', '<!--DSI-SITE-JS-->', m.group(2))
        attrs, body = m.group(1), re.sub(r'\b(href|src)="(/[^"]*)"', rewrite, body)
        assert '"/assets/' not in body and '"/stepinn' not in body, name
        cls = (re.search(r'class="([^"]*)"', attrs) or [None, ''])[1]
        main = re.search(r'<main\b.*?</main>', body, re.S).group(0)
        ibes = re.findall(r'<ibe-up\b[^>]*></ibe-up>', main)
        if ibes:
            ibe_tag = ibes[0]
            main = re.sub(r'<ibe-up\b[^>]*></ibe-up>', '<div class="dsi-ibe-slot"></div>', main)
        templates.append(f'<template data-view="{name}" data-class="{cls}">{main}</template>')
        keys |= set(re.findall(r'data-t="([^"]+)"', body)) | {'title.' + name, 'desc.' + name}
        if name == 'index':
            head = src[:src.index('<body')]
            head_js = re.search(r'<script>(\(function\(\)\{var L=.*?)</script>', head).group(1)
            shell = body
    # header + footer from the start page; the page content is swapped in between them
    main = re.search(r'<main\b.*?</main>', shell, re.S).group(0)
    shell = shell.replace(main, '<div id="dsi-view"></div>\n<div id="dsi-ibe-park" hidden>' + ibe_tag + '</div>\n'
                          + '\n'.join(templates))
    shell = shell.replace('<!--DSI-SITE-JS-->', '<script>' + ROUTER_JS + '</script>\n<script>' + onepage_js(js) + '</script>')

    i18n = {l: {k: d[k] for k in sorted(keys) if k in d} for l, d in dicts.items()}
    i18n_js = 'window.DSI_I18N=' + json.dumps(i18n, ensure_ascii=False, separators=(',', ':')).replace('</', '<\\/') + ';'
    parts = [
        '<!-- Do Step Inn · alle Seiten in einem · Elementor: HTML-Widget, Seiten-Layout "Elementor Canvas" -->',
        '<link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.9.4/leaflet.min.css" />',
        '<style>' + ELEMENTOR_FIX + RESET + css_scoped + '</style>',
        '<script>' + head_js + i18n_js + '</script>',
        '<div id="dsi" data-page="index" class="has-hero">' + shell.strip() + '</div>',
    ]
    return '\n'.join(parts) + '\n'


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--media', default='https://do-step-inn-central.vercel.app',
                    help='where the photos load from: the published site (default, nothing to upload) '
                         'or a media-library folder such as /wp-content/uploads/2026/12/')
    ap.add_argument('--out', default=os.path.join(ROOT, 'wordpress'))
    a = ap.parse_args()
    from_site = a.media.startswith('http') and '/wp-content/' not in a.media
    media = a.media.rstrip('/') if from_site else a.media.rstrip('/') + '/'
    os.makedirs(a.out, exist_ok=True)

    dicts = {}
    for f in sorted(os.listdir(os.path.join(SITE, 'i18n'))):
        if f.endswith('.json') and f != 'de.json':
            dicts[f[:-5]] = json.load(open(os.path.join(SITE, 'i18n', f), encoding='utf-8'))
    pages_html = [open(os.path.join(SITE, p + '.html'), encoding='utf-8').read() for p, *_ in PAGES]

    css = open(os.path.join(SITE, 'style.css'), encoding='utf-8').read()
    css, font_bytes = inline_fonts(css, used_chars(pages_html, dicts))
    css = scope_css(css)
    js = transform_js(open(os.path.join(SITE, 'site.js'), encoding='utf-8').read(), media)

    images = set()
    for (p, fn, _, title), h in zip(PAGES, pages_html):
        images |= set(re.findall(r'"(/assets/img/[^"?#]+)', h))
        out = build_page(p, css, js, dicts, media)
        open(os.path.join(a.out, fn), 'w', encoding='utf-8').write(out)
        print(f'{fn:24} {len(out.encode()) / 1024:7.0f} KB')
    out = build_onepage(css, js, dicts, media)
    open(os.path.join(a.out, ONE_FILE), 'w', encoding='utf-8').write(out)
    print(f'{ONE_FILE:24} {len(out.encode()) / 1024:7.0f} KB')
    images |= {'/assets/img/logos/' + n for n in os.listdir(os.path.join(ROOT, 'assets/img/logos'))}

    zpath = os.path.join(a.out, 'bilder-fuer-mediathek.zip')
    if from_site:
        if os.path.exists(zpath):
            os.remove(zpath)
        print(f'fonts {font_bytes / 1024:.0f} KB · {len(images)} images load from {media}')
        return
    with zipfile.ZipFile(zpath, 'w', zipfile.ZIP_STORED) as z:   # JPEG/PNG are already compressed
        for path in sorted(images):
            z.write(os.path.join(ROOT, path.lstrip('/')), media_name(path))
    print(f'fonts {font_bytes / 1024:.0f} KB · {len(images)} images · {os.path.getsize(zpath) / 1e6:.1f} MB zip · media base {media}')


if __name__ == '__main__':
    main()
