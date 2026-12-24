"""Builds index.html (the apps home page) from scripts/home_data.json.

Run from the repository root: python scripts/build_home.py
Edit home_data.json to change an app's text, links, colour or group, then run this again.
"""
import html
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sc_shell import OS_DETECT, SECURITY_META, price_span, slug_of  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = json.load(open(os.path.join(ROOT, "scripts", "home_data.json"), encoding="utf-8"))
E = html.escape

ICON = {
    "windows": '<svg viewBox="0 0 24 24" aria-hidden="true"><path fill="currentColor" d="M3 5.5 10.5 4.4v7.1H3zm0 13 7.5 1.1v-7H3zm8.4 1.2L21 21v-8.4h-9.6zm0-15.4v7.2H21V3z"/></svg>',
    "linux": '<svg viewBox="0 0 24 24" aria-hidden="true"><path fill="currentColor" d="M12 2c-2.2 0-3.6 1.9-3.6 4.6 0 1.4.3 2.3-.6 3.6-1 1.5-2.6 3.6-2.6 6 0 1 .3 1.6.8 2.1-.6.5-1.4.8-1.4 1.6 0 1 1.5 1.5 3.4 1.9 1.2.2 2.3-.2 2.9-.9.5.1 1.2.1 1.7 0 .6.7 1.7 1.1 2.9.9 1.9-.4 3.4-.9 3.4-1.9 0-.8-.8-1.1-1.4-1.6.5-.5.8-1.1.8-2.1 0-2.4-1.6-4.5-2.6-6-.9-1.3-.6-2.2-.6-3.6C15.6 3.9 14.2 2 12 2m-1.3 4c.4 0 .7.5.7 1s-.3 1-.7 1-.7-.5-.7-1 .3-1 .7-1m2.6 0c.4 0 .7.5.7 1s-.3 1-.7 1-.7-.5-.7-1 .3-1 .7-1M12 8.6c.9 0 2 .6 2 1s-1.1 1.1-2 1.1-2-.7-2-1.1 1.1-1 2-1"/></svg>',
    "android": '<svg viewBox="0 0 24 24" aria-hidden="true"><path fill="currentColor" d="M7.2 4.1 6 2.2l.8-.5 1.2 2a8 8 0 0 1 8 0l1.2-2 .8.5-1.2 1.9A7 7 0 0 1 20 10H4a7 7 0 0 1 3.2-5.9M8.5 7.2a.9.9 0 1 0 0-1.8.9.9 0 0 0 0 1.8m7 0a.9.9 0 1 0 0-1.8.9.9 0 0 0 0 1.8M4 11h16v8a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2z"/></svg>',
}
PLAT_NAME = {"windows": "Windows", "linux": "Linux", "android": "Android"}


def platforms(p):
    return '<span class="platforms" aria-label="Runs on %s">%s</span>' % (
        ", ".join(PLAT_NAME[x] for x in p), "".join('<span title="%s">%s</span>' % (PLAT_NAME[x], ICON[x]) for x in p))


def card(a):
    pay = a["model"] == "pay"
    badge = '<span class="badge%s">%s</span>' % (" badge--pay" if pay else "", E(a["badge"]))
    wide = {"all": " app-card--wide", "md": " app-card--wide-md"}.get(a.get("wide"), "")
    shot = f'<img class="app-shot" src="{E(a["shot"])}" alt="" loading="lazy">' if wide else ""
    return f'''      <a class="app-card{wide}" href="{E(a['page'])}" data-group="{E(a['group'])}" style="--app: {a['rgb']}">
        <div class="app-top"><img src="{E(a['icon'])}?v=5" alt="" width="56" height="56" loading="lazy"><div><h3>{E(a['name'])}</h3><p class="app-kicker">{E(a['kicker'])}</p></div></div>
        <p class="app-pitch">{E(a['pitch'])}</p>
        <div class="app-meta">{badge}{platforms(a['platforms'])}</div>
        <span class="app-go">See {E(a['name'])}</span>{shot}
      </a>'''


apps = DATA["apps"]
groups = DATA["groups"]
chips = '<button type="button" class="chip" aria-pressed="true" data-filter="all">All apps</button>' + "".join(
    f'<button type="button" class="chip" aria-pressed="false" data-filter="{E(k)}">{E(v)}</button>' for k, v in groups.items())
cards = "\n".join(card(a) for a in apps)
ON = ' class="on"'
shots = "".join(
    f'<img src="{E(a["shot"])}" alt="{E(a["name"])} screenshot" data-name="{E(a["name"])}" data-icon="{E(a["icon"])}?v=5"{ON if i == 0 else ""} loading="{"eager" if i == 0 else "lazy"}">'
    for i, a in enumerate(x for x in apps if x.get("hero")))
first = next(a for a in apps if a.get("hero"))
orbit_pos = ["left:0;top:6%", "right:2%;top:0", "right:-2%;bottom:24%", "left:4%;bottom:2%", "left:44%;top:-2%", "right:30%;bottom:-2%"]
orbits = "".join(
    f'<img class="orbit" src="{E(a["icon"])}?v=5" alt="" style="{orbit_pos[i]}" loading="lazy">'
    for i, a in enumerate([a for a in apps if a.get("orbit")][:6]))
suite = DATA["suite"]
suite_icons = "".join(f'<img src="assets/icons/{n}.png?v=5" alt="{E(t)}" loading="lazy">' for n, t in suite["icons"])
videos = "\n".join(f'''        <div class="video">
          <button type="button" class="video-frame" data-vid="{E(v['id'])}" aria-label="Play the {E(v['title'])} video"><img src="{E(v['thumb'])}" alt="" loading="lazy"></button>
          <div class="video-title"><span>{E(v['title'])}</span><a href="https://www.youtube.com/watch?v={E(v['id'])}" target="_blank" rel="noopener">Open on YouTube</a></div>
        </div>''' for v in DATA["videos"])
faq = "\n".join(f'''        <details><summary>{E(q)}</summary><div class="answer"><p>{a}</p></div></details>''' for q, a in DATA["faq"])
values = "\n".join(f'''      <div class="value"><i aria-hidden="true">{v[0]}</i><b>{E(v[1])}</b><p>{E(v[2])}</p></div>''' for v in DATA["values"])
n_apps = len(apps)

page = f'''<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
{SECURITY_META}
{OS_DETECT}
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>SC Software apps: offline tools for Windows, Linux and Android</title>
<meta name="description" content="{n_apps} offline apps for Windows, Linux and Android from SC Software: photos, video, music, PDFs, files, receipts, drives and retro games. Your files stay on your device.">
<meta name="msvalidate.01" content="373A2DD98340C6C5D9C2436596B910EB">
<meta name="theme-color" content="#07090f" media="(prefers-color-scheme: dark)">
<meta name="theme-color" content="#f6f8fc" media="(prefers-color-scheme: light)">
<link rel="canonical" href="https://apps.scsoftwarehq.com/">
<link rel="icon" type="image/svg+xml" href="favicon.svg?v=6">
<link rel="icon" type="image/png" sizes="32x32" href="favicon-32x32.png?v=6">
<link rel="icon" type="image/png" sizes="16x16" href="favicon-16x16.png?v=6">
<link rel="apple-touch-icon" sizes="180x180" href="apple-touch-icon.png?v=6">
<meta property="og:type" content="website">
<meta property="og:url" content="https://apps.scsoftwarehq.com/">
<meta property="og:title" content="SC Software apps: offline tools for Windows, Linux and Android">
<meta property="og:description" content="{n_apps} offline apps for photos, video, music, PDFs, files, receipts, drives and retro games. Your files stay on your device.">
<meta property="og:image" content="https://apps.scsoftwarehq.com/assets/previews/ArchiveUnpacker.png">
<meta name="twitter:card" content="summary_large_image">
<link rel="stylesheet" href="assets/sc.css?v=15">
<link rel="alternate" type="application/atom+xml" title="SC Software app releases" href="https://apps.scsoftwarehq.com/feed.xml">
{DATA["head_extra"]}
<script defer src='https://static.cloudflareinsights.com/beacon.min.js' data-cf-beacon='{{"token": "d86223512b7c4da28629d92f74abe2d7"}}'></script>
<script data-goatcounter="https://sc-software.goatcounter.com/count" async src="//gc.zgo.at/count.js"></script>
</head>
<body>
{DATA["family_bar"]}
<a class="skip" href="#main">Skip to content</a>
<header class="site-head">
  <div class="wrap">
    <a class="logo" href="./"><img src="favicon.svg?v=6" alt="" width="32" height="32">SC Software <small>apps</small></a>
    <nav class="nav" aria-label="Main">
      <a href="#applications">Apps</a><a href="#suite">Utility Suite</a><a href="guides.html">Guides</a><a href="downloads.html">Downloads</a><a href="support.html">Support</a>
    </nav>
    <details class="menu"><summary>Menu <span aria-hidden="true">&#9776;</span></summary>
      <nav class="menu-panel" aria-label="Main">
        <a href="#applications">All apps</a><a href="#suite">SC Utility Suite</a><a href="#videos">Videos</a><a href="guides.html">Guides</a><a href="downloads.html">Downloads</a><a href="support.html">Support</a><a href="#faq">Questions</a>
      </nav>
    </details>
  </div>
</header>

<main id="main">
  <section class="hero">
    <div class="wrap hero-grid">
      <div>
        <p class="eyebrow">{n_apps} apps &middot; Windows, Linux and Android</p>
        <h1>Good tools that <em>stay on your device</em>.</h1>
        <p class="lead">Convert photos, trim and edit video, make music, tame PDFs, tidy folders, file receipts, flash USB drives and shrink retro game discs. Every app works offline and never uploads your files.</p>
        <div class="hero-ctas">
          <a class="btn btn--primary os-only-android" href="https://scsoftware.itch.io/" target="_blank" rel="noopener" data-goatcounter-click="itch-home">Get the apps for Android</a>
          <a class="btn btn--primary btn--lead" href="#applications">Browse the apps</a>
          <a class="btn btn--ghost" href="#suite">Get the free Utility Suite</a>
        </div>
        <ul class="trust"><li>Works offline</li><li>No account needed</li><li>Free versions that never expire</li><li>Pay once, no subscription</li></ul>
        <aside class="tester-cta" aria-label="Android testers"><p class="tester-cta__and"><span><b>Try our apps early.</b> Get our Android apps on Google Play before they go public.</span><span class="tester-cta__btns"><a class="tester-cta__btn" href="https://scsoftwarehq.com/testers/" data-goatcounter-click="testers-home">Become an Android tester</a></span></p><p class="tester-cta__pc">Got an Android phone? <a href="https://scsoftwarehq.com/testers/" data-goatcounter-click="testers-home-pc">Help us test our apps</a></p></aside>
      </div>
      <div class="stage" aria-hidden="true">
        {orbits}
        <div class="stage-shot">{shots}<span class="stage-cap"><img src="{E(first['icon'])}?v=5" alt=""><span>{E(first['name'])}</span></span></div>
      </div>
    </div>
  </section>

  <section class="section" id="applications" aria-labelledby="apps-title">
    <div class="wrap">
      <div class="section-head"><div><p class="eyebrow">The apps</p><h2 id="apps-title">Pick the tool for the job</h2><p>Each app does one thing well. Tap one to see it in action, compare free and paid, and get it.</p></div></div>
      <div class="chips" role="group" aria-label="Filter apps">{chips}</div>
      <div class="catalogue">
{cards}
      </div>
    </div>
  </section>

  <section class="section" id="suite" aria-labelledby="suite-title">
    <div class="wrap">
      <div class="suite">
        <div>
          <p class="eyebrow">Free bundle</p>
          <h2 id="suite-title">{E(suite["title"])}</h2>
          <p>{E(suite["text"])}</p>
          <p>{E(suite["pro"])}</p>
          <div class="suite-ctas">
            <a class="btn btn--primary" href="{E(suite["store"])}" target="_blank" rel="noopener" data-goatcounter-click="store-suite">Get it from Microsoft Store</a>
            <a class="btn btn--buy" href="{E(suite["pro_link"])}" target="_blank" rel="noopener" referrerpolicy="strict-origin-when-cross-origin" data-goatcounter-click="buy-suite-pro"><span>Buy Suite PRO{price_span("gumroad", slug_of(suite["pro_link"]))}</span><small>Pay once, instant licence key</small></a>
          </div>
          <p class="suite-more"><a href="downloads.html">Other downloads: Windows installer, portable ZIP and Linux</a></p>
        </div>
        <div class="suite-icons">{suite_icons}</div>
      </div>
    </div>
  </section>

  <section class="section" id="why" aria-labelledby="why-title">
    <div class="wrap">
      <div class="section-head"><div><p class="eyebrow">Why people choose them</p><h2 id="why-title">Built the old-fashioned way</h2></div></div>
      <div class="values">
{values}
      </div>
    </div>
  </section>

  <section class="section" id="videos" aria-labelledby="videos-title">
    <div class="wrap">
      <div class="section-head"><div><p class="eyebrow">Watch</p><h2 id="videos-title">See them in action</h2><p>Short trailers. They play right here; open one on YouTube for the full channel.</p></div></div>
      <div class="reel">
{videos}
      </div>
    </div>
  </section>

  <section class="section" id="faq" aria-labelledby="faq-title">
    <div class="wrap">
      <div class="section-head"><div><p class="eyebrow">Questions</p><h2 id="faq-title">Good to know</h2></div></div>
      <div class="faq">
{faq}
      </div>
    </div>
  </section>

  <section class="section" id="downloads" aria-label="Downloads">
    <div class="wrap">
      <div class="dl">
        <div><h2>Prefer a direct download?</h2><p>Installers, portable ZIPs, .deb, AppImage and checksums for every app, all on one page.</p></div>
        <div class="dl-ctas"><a class="btn" href="downloads.html">All downloads</a><a class="btn btn--ghost" href="support.html">Get help</a></div>
      </div>
    </div>
  </section>
</main>

<footer class="site-foot">
  <div class="wrap">
    <div class="foot-grid">
      <div><a class="logo" href="./"><img src="favicon.svg?v=6" alt="" width="32" height="32">SC Software</a><p>Offline apps for Windows, Linux and Android. Made in the UK.</p></div>
      <div><h4>Apps</h4><ul><li><a href="#applications">All apps</a></li><li><a href="#suite">Utility Suite</a></li><li><a href="downloads.html">Downloads</a></li><li><a href="guides.html">Guides</a></li></ul></div>
      <div><h4>Help</h4><ul><li><a href="support.html">Support</a></li><li><a href="mailto:support@scsoftwarehq.com">Email us</a></li><li><a href="#faq">Questions</a></li></ul></div>
      <div><h4>SC Software</h4><ul><li><a href="https://scsoftwarehq.com/">Home</a></li><li><a href="https://games.scsoftwarehq.com/">Games</a></li><li><a href="https://suite.scsoftwarehq.com/">Jira apps</a></li><li><a href="privacy/">Privacy</a></li></ul></div>
    </div>
    <p class="legal-line">&copy; 2026 SC Software. Microsoft Store is a trademark of Microsoft. Windows, Linux and Android are trademarks of their owners.</p>
  </div>
</footer>
<script src="mobile.js?v=4"></script>
<script src="assets/sc.js?v=7"></script>
</body>
</html>
'''
open(os.path.join(ROOT, "index.html"), "w", encoding="utf-8", newline="\n").write(page)
print("index.html written:", n_apps, "apps")
