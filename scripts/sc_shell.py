"""Shared page shell for the apps site (2026 design): head, family bar, header, footer, analytics and scripts.

Used by build_guides.py and build_pages.py. `base` is the path back to the site root ("" or "../").
"""
import html
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HOME = json.load(open(os.path.join(ROOT, "scripts", "home_data.json"), encoding="utf-8"))
SITE = "https://apps.scsoftwarehq.com/"
E = html.escape


def price_span(store, key, fmt=" {p}"):
    """Empty placeholder that sc.js fills from assets/prices.json (written from the stores, never typed by hand).
    If the prices cannot be loaded it stays empty, so the text still reads correctly without a number."""
    if not key:
        return ""
    return f'<span class="price" data-price-{store}="{E(key)}" data-price-format="{E(fmt)}"></span>'


def slug_of(url):
    return (url or "").rstrip("/").rsplit("/", 1)[-1]


# Runs first in <head>: tags <html data-os="android|ios|mac|windows|linux"> so sc.css can lead with the right
# download for the visitor's device before anything paints. No JS or an unknown device: no attribute, neutral page.
# It also sets <html class="pop"> when motion is welcome, so cards wait unseen for their pop-in from the first paint;
# if sc.js has not taken over (class "pop-on") within 4 seconds the class goes and everything simply shows.
OS_DETECT = """<script>(function(){var n=navigator,u=n.userAgent||"",p=((n.userAgentData&&n.userAgentData.platform)||"").toLowerCase(),o="";
if(/android/.test(p)||/Android/i.test(u))o="android";
else if(/iPhone|iPad|iPod/i.test(u)||(/Macintosh/.test(u)&&n.maxTouchPoints>1))o="ios";
else if(/mac/.test(p)||/Macintosh|Mac OS X/.test(u))o="mac";
else if(/windows/.test(p)||/Windows/.test(u))o="windows";
else if(/linux|chrome os|chromeos/.test(p)||/Linux|X11|CrOS/.test(u))o="linux";
if(o)document.documentElement.setAttribute("data-os",o);
var d=document.documentElement;if(window.matchMedia&&!matchMedia("(prefers-reduced-motion: reduce)").matches&&"IntersectionObserver" in window){d.classList.add("pop");setTimeout(function(){if(!d.classList.contains("pop-on"))d.classList.remove("pop");},4000);}})();</script>"""


# Browser security settings for every page (shell(), build_home.py and build_products.py all put these right after
# <meta charset>). GitHub Pages cannot send HTTP headers, so they go in as meta tags. The policy lists every outside
# address the pages load from: Cloudflare Web Analytics, GoatCounter (script from gc.zgo.at, counts sent to
# sc-software.goatcounter.com) and YouTube for the click-to-play videos. gc.zgo.at has no scheme because the pages
# load it as //gc.zgo.at (https on the live site). If a page starts loading from somewhere new, add that address
# here or the browser will block it.
CSP = "; ".join([
    "default-src 'self'",
    "script-src 'self' 'unsafe-inline' https://static.cloudflareinsights.com gc.zgo.at",
    "style-src 'self' 'unsafe-inline'",
    "img-src 'self' data: https://sc-software.goatcounter.com",
    "connect-src 'self' https://cloudflareinsights.com https://static.cloudflareinsights.com https://sc-software.goatcounter.com",
    "frame-src https://www.youtube-nocookie.com",
    "font-src 'self' data:",
    "media-src 'self'",
    "object-src 'none'",
    "base-uri 'self'",
    "form-action 'self'",
])
SECURITY_META = (f'<meta name="referrer" content="strict-origin-when-cross-origin">\n'
                 f'<meta http-equiv="Content-Security-Policy" content="{CSP}">')

def shell(title, desc, path, body, base="", extra_head="", robots="index, follow", og_type="website", og_image="assets/previews/ArchiveUnpacker.png", body_class="page"):
    url = SITE + path
    b = base
    return f'''<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
{SECURITY_META}
{OS_DETECT}
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>{E(title)}</title>
<meta name="description" content="{E(desc)}">
<meta name="robots" content="{robots}">
<meta name="theme-color" content="#07090f" media="(prefers-color-scheme: dark)">
<meta name="theme-color" content="#f6f8fc" media="(prefers-color-scheme: light)">
<link rel="canonical" href="{url}">
<link rel="icon" type="image/svg+xml" href="{b}favicon.svg?v=6">
<link rel="icon" type="image/png" sizes="32x32" href="{b}favicon-32x32.png?v=6">
<link rel="apple-touch-icon" sizes="180x180" href="{b}apple-touch-icon.png?v=6">
<meta property="og:type" content="{og_type}">
<meta property="og:url" content="{url}">
<meta property="og:title" content="{E(title)}">
<meta property="og:description" content="{E(desc)}">
<meta property="og:image" content="{SITE}{og_image}">
<meta name="twitter:card" content="summary_large_image">
<link rel="stylesheet" href="{b}assets/sc.css?v=15">
<link rel="alternate" type="application/atom+xml" title="SC Software app releases" href="https://apps.scsoftwarehq.com/feed.xml">
{extra_head}
<script defer src='https://static.cloudflareinsights.com/beacon.min.js' data-cf-beacon='{{"token": "d86223512b7c4da28629d92f74abe2d7"}}'></script>
<script data-goatcounter="https://sc-software.goatcounter.com/count" async src="//gc.zgo.at/count.js"></script>
</head>
<body class="{body_class}">
{HOME["family_bar"]}
<a class="skip" href="#main">Skip to content</a>
<header class="site-head">
  <div class="wrap">
    <a class="logo" href="{b}index.html"><img src="{b}favicon.svg?v=6" alt="" width="32" height="32">SC Software <small>apps</small></a>
    <nav class="nav" aria-label="Main">
      <a href="{b}index.html#applications">Apps</a><a href="{b}index.html#suite">Utility Suite</a><a href="{b}guides.html">Guides</a><a href="{b}downloads.html">Downloads</a><a href="{b}support.html">Support</a>
    </nav>
    <details class="menu"><summary>Menu <span aria-hidden="true">&#9776;</span></summary>
      <nav class="menu-panel" aria-label="Main">
        <a href="{b}index.html#applications">All apps</a><a href="{b}index.html#suite">SC Utility Suite</a><a href="{b}guides.html">Guides</a><a href="{b}downloads.html">Downloads</a><a href="{b}support.html">Support</a><a href="{b}privacy/">Privacy</a>
      </nav>
    </details>
  </div>
</header>
<main id="main">
{body}
</main>
<footer class="site-foot">
  <div class="wrap">
    <div class="foot-grid">
      <div><a class="logo" href="{b}index.html"><img src="{b}favicon.svg?v=6" alt="" width="32" height="32">SC Software</a><p>Offline apps for Windows, Linux and Android. Made in the UK.</p></div>
      <div><h4>Apps</h4><ul><li><a href="{b}index.html#applications">All apps</a></li><li><a href="{b}index.html#suite">Utility Suite</a></li><li><a href="{b}downloads.html">Downloads</a></li><li><a href="{b}guides.html">Guides</a></li></ul></div>
      <div><h4>Help</h4><ul><li><a href="{b}support.html">Support</a></li><li><a href="mailto:support@scsoftwarehq.com">Email us</a></li><li><a href="{b}privacy/">Privacy</a></li></ul></div>
      <div><h4>SC Software</h4><ul><li><a href="https://scsoftwarehq.com/">Home</a></li><li><a href="https://games.scsoftwarehq.com/">Games</a></li><li><a href="https://suite.scsoftwarehq.com/">Jira apps</a></li></ul></div>
    </div>
    <p class="legal-line">&copy; 2026 SC Software. Microsoft Store is a trademark of Microsoft. Windows, Linux and Android are trademarks of their owners.</p>
  </div>
</footer>
<script src="{b}mobile.js?v=4"></script>
<script src="{b}assets/sc.js?v=7"></script>
</body>
</html>
'''


def page_hero(eyebrow, title, lead, extra=""):
    return f'''<section class="page-hero"><div class="wrap"><p class="eyebrow">{E(eyebrow)}</p><h1>{E(title)}</h1><p class="lead">{lead}</p>{extra}</div></section>'''
