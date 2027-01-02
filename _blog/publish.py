"""Build a static post, archive, top page data and sitemap. Python 3.10+, no dependencies.
Run: python3 _blog/publish.py input.json
Input: date (JST), title, description, category, image (site path), alt, body (paragraphs, ## headings).
The first six fields are also in blog/posts.json. Supply only reviewed, publishable content.
"""
from pathlib import Path
from datetime import date
from html import escape
import json
import re
import sys
import unicodedata
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parent.parent
BLOG = ROOT / 'blog'
HOST = 'https://www.medialphaplus.com'
BY = 'MEDI ALPHA PLUS 広報担当'
ARCHIVE = BLOG / 'posts.json'
SM = ROOT / 'sitemap.xml'
FIELDS = ['date', 'title', 'description', 'category', 'image', 'alt']


def check(ok, reason):
    if not ok:
        raise ValueError(reason)


def editorial(text):
    check(isinstance(text, str) and text and text.strip() == text, 'empty field or extra spaces')
    value = unicodedata.normalize('NFKC', text).casefold()
    plain = re.sub(r'[\W_\u200b-\u200f]+', '', value)
    check(not any(t in plain for t in ('ai','人工知能','生成系','自動投稿','自動生成','チャットgpt','chatgpt','codex','エーアイ')), 'check wording')
    check(not re.search(r'[<>@]|https?:|[\x00-\x1f]', value), 'plain text only')


def layout(title, summary, path, image, alt, content, article=False):
    kind = 'article' if article else 'website'
    return f"""<!doctype html>
<html lang="ja">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{escape(title)} | MEDI ALPHA PLUS</title>
<meta name="description" content="{escape(summary)}">
<meta name="author" content="{BY}">
<link rel="canonical" href="{HOST}{path}">
<meta property="og:type" content="{kind}">
<meta property="og:site_name" content="MEDI ALPHA PLUS">
<meta property="og:locale" content="ja_JP">
<meta property="og:url" content="{HOST}{path}">
<meta property="og:title" content="{escape(title)}">
<meta property="og:description" content="{escape(summary)}">
<meta property="og:image" content="{HOST}{escape(image)}">
<meta property="og:image:alt" content="{escape(alt)}">
<meta name="twitter:card" content="summary_large_image">
<meta name="theme-color" content="#0a284e">
<link rel="stylesheet" href="/blog/blog.css">
</head>
<body>
<header class="top"><div class="wrap">
<a href="/"><img src="/images/map-brand-logo.webp" width="118" height="80" alt="MEDI ALPHA PLUS ホーム"></a>
<nav aria-label="主なページ"><a href="/">ホーム</a><a href="/services.html">サービス</a><a href="/blog/" aria-current="{'location' if article else 'page'}">公式ブログ</a></nav>
</div></header>
<main>
{content}
</main>
<footer class="base"><div class="wrap">
<span>© MEDI ALPHA PLUS</span><a href="/about.html">会社概要</a><a href="https://www.instagram.com/medialphaplus/">Instagram　↗</a>
</div></footer>
</body>
</html>
"""


def meta(p):
    d = p["date"]
    return f'<div class="meta"><time datetime="{d}">{d.replace("-", ".")}</time><span>{escape(p["category"])}</span></div>'


def card(p, i):
    loading = 'lazy' if i else 'eager'
    return f"""<a class="entry" href="/blog/{p['date']}/">
<img src="{escape(p['image'])}" alt="{escape(p['alt'])}" loading="{loading}">
<div class="info">{meta(p)}
<h2>{escape(p['title'])}</h2>
<p>{escape(p['description'])}</p><span class="read">記事を読む</span></div>
</a>"""


def publish(p):
    check(set(p) == set(FIELDS + ['body']), 'unexpected fields')
    check(isinstance(p['body'], list) and len(p['body']) >= 3, 'body must be paragraphs')
    d = p['date']
    check(date.fromisoformat(d).isoformat() == d, 'expected YYYY-MM-DD')
    for field in [p['title'], p['description'], p['category'], p['alt'], *p['body']]:
        editorial(field)
    image = p['image']
    check(re.fullmatch(r'/(images|blog/\d{4}-\d{2}-\d{2})/[a-zA-Z0-9_-]+\.(webp|jpe?g|png)',image)
          and 'ai' not in image.lower(), 'check site image')
    check((ROOT / image[1:]).is_file(), 'missing image')
    out = BLOG / d / 'index.html'
    check(not out.exists(), 'post already exists')
    past = json.loads(ARCHIVE.read_text(encoding='utf8')) if ARCHIVE.exists() else []
    check(all(d > old['date'] and old['title'] != p['title'] for old in past), 'duplicate or old article')
    entries = [{k:p[k] for k in FIELDS}] + past
    path = f'/blog/{d}/'
    paragraphs = '\n'.join('<h2>'+escape(t[3:])+'</h2>' if t.startswith('## ') else '<p>'+escape(t)+'</p>' for t in p['body'])
    content = f"""<article class="story">
<a class="crumb" href="/blog/">←　公式ブログ一覧</a>
{meta(p)}
<h1>{escape(p['title']).replace('｜','<wbr>｜')}</h1>
<div class="stamp">{BY}</div>
<figure><img src="{escape(image)}" alt="{escape(p['alt'])}" fetchpriority="high"></figure>
<div class="copy">
{paragraphs}
<p class="sign">{BY}</p>
</div>
<div class="bar"><a class="more" href="/blog/">←　記事一覧に戻る</a><a class="more" href="/services.html">サービスを見る　→</a></div>
</article>"""
    page = layout(p['title'],p['description'],path,image,p['alt'],content,True)
    summary = '医療輸送や検査キットの準備にまつわる工夫、私たちの取り組みを、広報担当がお届けします。'
    cards = '\n'.join(card(item,i) for i,item in enumerate(entries))
    listing = layout('公式ブログ',summary,'/blog/',image,p['alt'],f"""<div class="wrap">
<header class="intro"><span class="kicker" lang="en">MEDI ALPHA PLUS</span><h1>公式ブログ</h1><p>{summary}</p></header>
<div class="entries">
{cards}
</div>
</div>""")
    site = SM.read_text(encoding='utf8')
    check(site.count('</urlset>') == 1 and HOST+path+'<' not in site, 'check sitemap')
    site = re.sub(r'(<loc>'+re.escape(HOST)+r'/</loc>\s*<lastmod>)[^<]+',rf'\g<1>{d}',site)
    index_loc = f'<loc>{HOST}/blog/</loc>'
    if index_loc in site:
        site = re.sub('('+re.escape(index_loc)+r'\s*<lastmod>)[^<]+',rf'\g<1>{d}',site)
    else:
        site = site.replace('</urlset>',f'  <url>{index_loc}<lastmod>{d}</lastmod></url>\n</urlset>')
    site = site.replace('</urlset>',f'  <url><loc>{HOST}{path}</loc><lastmod>{d}</lastmod></url>\n</urlset>')
    ET.fromstring(site)
    out.parent.mkdir(parents=True,exist_ok=True)
    out.write_text(page,encoding='utf8')
    (BLOG/'index.html').write_text(listing,encoding='utf8')
    ARCHIVE.write_text(json.dumps(entries,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    SM.write_text(site,encoding='utf8')


if __name__ == '__main__':
    publish(json.loads(Path(sys.argv[1]).read_text(encoding='utf8')))
