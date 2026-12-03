"""Privacy policy and terms of use: docs/privacy.html and docs/terms.html, built by build_site.py.

Plain-language pages that describe what the site actually does. Update UPDATED (and the text) when that changes: a new
form, a new outside service the browser talks to, selling something, ads, accounts. Contact details come from
site_config.json "contact" (never a personal address unless one is put there on purpose).
"""
import os, re, html
from gamepages import LOGO

UPDATED = 'December 3, 2026'
esc = html.escape
P = lambda *a: os.path.join(os.path.dirname(os.path.abspath(__file__)), *a)


def contact_html(c):
    """'message @PocketProtect1 on X, email …, or reply to any Pocket Protector email' from site_config.json contact."""
    ways = []
    if (c.get('email') or '').strip():
        e = esc(c['email'].strip()); ways.append(f'email <a href="mailto:{e}">{e}</a>')
    if (c.get('x') or '').strip():
        h = esc(c['x'].strip().lstrip('@')); ways.append(f'message <a href="https://x.com/{h}" target="_blank" rel="noopener">@{h}</a> on X')
    if (c.get('substack') or '').strip():
        ways.append('reply to any Pocket Protector newsletter email')
    if not ways:
        return 'use the contact details on our social accounts'
    return ', '.join(ways[:-1]) + (', or ' if len(ways) > 2 else ' or ' if len(ways) == 2 else '') + ways[-1]


def shell(title, desc, slug, body, site_url, analytics, script=''):
    url = f'{site_url}{slug}.html'
    return f'''<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>{esc(title)} | Pocket Protector</title>
<meta name="description" content="{esc(desc)}">
<link rel="canonical" href="{url}">
<link rel="apple-touch-icon" href="apple-touch-icon.png">
<meta name="theme-color" content="#11162A">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Manrope:wght@400;500;600;700;800&family=Rubik:wght@400;500;600;700;800&display=swap">
<link rel="stylesheet" href="games/site.css">
<style>
.legal {{ display: grid; gap: 18px; padding-top: 22px; }}
.legal h1 {{ font-size: clamp(1.6rem, 4.5vw, 2.2rem); font-weight: 800; line-height: 1.15; margin-top: 4px; }}
.legal h2 {{ font-size: 1.15rem; color: var(--ink); }}
.legal .prose {{ max-width: 72ch; }}
.legal .prose a {{ color: var(--link); }}
.legal .tldr li::marker {{ color: var(--accent); }}
.legal .btnrow {{ display: flex; flex-wrap: wrap; gap: 10px; align-items: center; }}
.legal button {{ font: 700 0.95rem var(--font-display); background: var(--surface-2); color: var(--ink); border: 1px solid var(--line-strong);
  padding: 10px 16px; border-radius: 999px; cursor: pointer; }}
.legal button.warn {{ border-color: var(--bad); }}
.legal .status {{ color: var(--ink-2); min-height: 1.4em; }}
</style>
</head>
<body>
<header class="top"><div class="wrap"><div class="brand"><a class="logo" href="./" aria-label="Pocket Protector home">{LOGO}<span class="brandname">Pocket <span>Protector</span></span></a>
<nav class="pagenav" aria-label="Site"><a href="./#week">Games</a><a href="./#fantasy">Fantasy</a><a href="./#about">About</a></nav></div></div></header>
<main class="wrap legal">
<div><p class="label">Last updated {UPDATED}</p><h1>{esc(title)}</h1></div>
{body}
<footer class="foot"><span>Pocket Protector · NFL picks, pools and fantasy by the numbers</span><span><a href="privacy.html">Privacy</a> · <a href="terms.html">Terms</a> · Not affiliated with the NFL</span></footer>
</main>
{script}
{analytics}
</body>
</html>
'''


def sec(h, inner):
    return f'<section class="panel prose"><h2>{h}</h2>{inner}</section>'


def privacy(site_url, analytics, contact):
    who = contact_html(contact)
    body = (
        sec('The short version', '<ul class="tldr"><li>No accounts, no ads and no tracking cookies.</li>'
            '<li>We count visits without cookies and never sell or share your information.</li>'
            '<li>Your settings stay in your own browser. You can delete them below at any time.</li>'
            '<li>If you sign up for the newsletter, Substack keeps your email address so it can send it.</li></ul>') +
        sec('Who we are', f'<p>Pocket Protector (pocketprotector.live) is a free, independent NFL analytics site. It is not affiliated with '
            f'the NFL or any team. Questions or requests about your information: {who}.</p>') +
        sec('What we collect', '<ul>'
            '<li><strong>Visit counts.</strong> We use Cloudflare Web Analytics to see how many people visit, which pages they open, the site '
            'that sent them, their browser and device type, and their country. It sets no cookies and does not follow you to other sites. '
            'You can switch it off on your device below.</li>'
            '<li><strong>Host logs.</strong> The site is hosted on GitHub Pages, which logs visitors’ IP addresses for security '
            '(see <a href="https://docs.github.com/en/site-policy/privacy-policies/github-general-privacy-statement" target="_blank" rel="noopener">GitHub’s privacy statement</a>).</li>'
            '<li><strong>Newsletter sign-ups.</strong> If you enter your email address, it goes to Substack, which sends the newsletter and stores '
            'your subscription (see <a href="https://substack.com/privacy" target="_blank" rel="noopener">Substack’s privacy policy</a>). We use it only '
            'to send the emails you signed up for. Every email has an unsubscribe link.</li>'
            '<li><strong>Your settings.</strong> Things like your scoring format, favorite team, survivor teams you’ve used, trades you’re testing, '
            'pool picks and card collection are saved in your browser’s local storage. They never leave your device and we can’t see them.</li>'
            '</ul><p>We don’t ask for your name, phone number, address, location or payment details.</p>') +
        sec('Other services your browser connects to', '<ul>'
            '<li><strong>Google Fonts</strong> serves the site’s fonts, so Google receives your IP address and browser details when a page loads.</li>'
            '<li><strong>ESPN</strong> supplies live scores. While a game is on and you’re viewing the Games tab, your browser asks ESPN for the score, '
            'so ESPN receives your IP address.</li>'
            '<li><strong>Cloudflare</strong> runs the visit counting described above.</li>'
            '<li><strong>Substack</strong>, only if you sign up for the newsletter.</li></ul>'
            '<p>Links to other sites, including partner links such as Kalshi, take you to services with their own privacy policies. Partner links are '
            'referral links, so the partner can tell you came from Pocket Protector, and we may earn a commission. They never change our picks.</p>') +
        sec('Cookies', '<p>Pocket Protector doesn’t set cookies, and there are no advertising or tracking cookies, so there’s no cookie banner. '
            'Your settings use your browser’s local storage instead, only for features you use. Deleting them below, or clearing this site’s data in '
            'your browser, removes them.</p>') +
        sec('How we use information', '<p>Only to run and improve the site and to send the newsletter to people who asked for it. We don’t sell or '
            '“share” personal information as California law defines those words, we don’t show ads, and we don’t build profiles of visitors.</p>') +
        sec('Children', '<p>Pocket Protector isn’t meant for children under 13, and we don’t knowingly collect personal information from them. '
            'Content about sports betting and prediction markets is for adults of legal age where they live (21 or older in most US states). '
            f'If you think a child signed up for the newsletter, {who} and we’ll remove the address.</p>') +
        sec('Your choices and deleting your data',
            '<p><strong>Settings saved in this browser:</strong> delete them here. This can’t be undone.</p>'
            '<div class="btnrow"><button type="button" id="pp-clear" class="warn">Delete my saved settings</button><span class="status" id="pp-clear-st" role="status"></span></div>'
            '<p><strong>Visit counting on this device:</strong> turn it off or back on. This is saved in this browser only.</p>'
            '<div class="btnrow"><button type="button" id="pp-count"></button><span class="status" id="pp-count-st" role="status"></span></div>'
            '<noscript><p>These buttons need JavaScript. You can also clear this site’s data in your browser settings.</p></noscript>'
            '<p><strong>Newsletter:</strong> use the unsubscribe link in any email. To have your address deleted completely, unsubscribe and ask us, '
            'or manage it from your Substack account.</p>'
            f'<p><strong>Anything else:</strong> to ask what we hold about you, or to have it corrected or deleted, {who}. We’ll respond within 30 days. '
            'Where privacy laws such as the GDPR or California’s CCPA give you more rights, we honor them.</p>') +
        sec('How long we keep things', '<p>Settings stay in your browser until you delete them. Cloudflare shows us visit counts only as totals, '
            'so we can’t see who visited. Newsletter addresses are kept until you unsubscribe or ask us to delete them.</p>') +
        sec('Changes', '<p>If this policy changes, we’ll update the date at the top of this page, and we’ll point out big changes on the site.</p>')
    )
    script = '''<script>
(function () {
  var clear = document.getElementById('pp-clear'), cst = document.getElementById('pp-clear-st');
  var count = document.getElementById('pp-count'), nst = document.getElementById('pp-count-st'), K = 'pp_ignore_analytics', armed = false;
  function keys() { var out = []; try { for (var i = 0; i < localStorage.length; i++) { var k = localStorage.key(i); if (k && k.indexOf('gm:') === 0) out.push(k); } } catch (e) {} return out; }
  clear.onclick = function () {
    var ks = keys();
    if (!ks.length) { cst.textContent = 'Nothing is saved in this browser.'; return; }
    if (!armed) { armed = true; clear.textContent = 'Tap again to delete ' + ks.length + (ks.length === 1 ? ' item' : ' items'); cst.textContent = ''; return; }
    try { ks.forEach(function (k) { localStorage.removeItem(k); }); cst.textContent = 'Done. Your saved settings are deleted from this browser.'; }
    catch (e) { cst.textContent = 'Your browser blocked this. Clear this site’s data in your browser settings instead.'; }
    armed = false; clear.textContent = 'Delete my saved settings';
  };
  function off() { try { return localStorage.getItem(K) === '1'; } catch (e) { return false; } }
  function show() { count.textContent = off() ? 'Turn visit counting back on' : 'Don’t count my visits'; }
  count.onclick = function () {
    try { if (off()) { localStorage.removeItem(K); nst.textContent = 'Visits from this device are counted again.'; } else { localStorage.setItem(K, '1'); nst.textContent = 'Done. Visits from this device won’t be counted.'; } }
    catch (e) { nst.textContent = 'Your browser blocked this setting.'; }
    show();
  };
  show();
})();
</script>'''
    return shell('Privacy policy', 'What Pocket Protector collects (very little), the services it uses, and how to delete your data.', 'privacy',
                 body, site_url, analytics, script)


def terms(site_url, analytics, contact):
    who = contact_html(contact)
    body = (
        sec('Using Pocket Protector', '<p>By using pocketprotector.live you agree to these terms. If you don’t agree, please don’t use the site. '
            'Pocket Protector is free. There are no accounts and nothing to buy.</p>') +
        sec('Information, not advice', '<p>Predictions, projections, rankings and records on this site are statistical estimates for information and '
            'entertainment. They aren’t guarantees, and nothing here is betting, financial or other professional advice. Data can be late or wrong, '
            'so check official sources, such as team injury reports, before you rely on it. Our full track record, losses included, is on the '
            '<a href="./#model">Model</a> page.</p>') +
        sec('Betting and prediction markets', '<p>Pocket Protector doesn’t take bets or hold money. If you choose to bet or trade, you alone are '
            'responsible for following the law where you are and for any money you risk. Betting content is for adults of legal age (21 or older in '
            'most US states). Only bet what you can afford to lose. Gambling problem? Call 1-800-GAMBLER.</p>') +
        sec('Partner links', '<p>Some links are referral links. Pocket Protector may earn a commission if you sign up through them. Partners don’t '
            'see or influence our picks, and sponsored spots are labeled.</p>') +
        sec('Who can use the site', '<p>You must be at least 13 to use Pocket Protector, and of legal age where you live to act on betting '
            'content.</p>') +
        sec('Fair use of the site', '<p>Please don’t try to break, overload or scrape the site at abusive rates, and don’t present our content as '
            'your own. Sharing links and screenshots with credit to Pocket Protector is welcome.</p>') +
        sec('Ownership, names and credits', '<p>The site’s writing, design, graphics and model output belong to Pocket Protector. Team names are '
            'used only to identify teams, and Pocket Protector isn’t affiliated with or endorsed by the NFL, the NFL Players Association or any team. '
            'Player illustrations are original drawings, not photos.</p><ul>'
            '<li>Play-by-play, schedules, injury reports, snap counts and betting lines come from '
            '<a href="https://github.com/nflverse" target="_blank" rel="noopener">nflverse</a> (shared under CC BY 4.0).</li>'
            '<li>Weather forecasts come from <a href="https://open-meteo.com" target="_blank" rel="noopener">Open-Meteo</a> (CC BY 4.0).</li>'
            '<li>Live scores come from ESPN’s public scoreboard.</li>'
            '<li>Fonts: Manrope and Rubik, served by Google Fonts under the SIL Open Font License 1.1.</li></ul>') +
        sec('No warranty', '<p>The site is provided “as is” and “as available”, without warranties of any kind. It may change, break or go offline '
            'at any time.</p>') +
        sec('Limits on liability', '<p>To the fullest extent the law allows, Pocket Protector isn’t liable for any loss or damage from using or '
            'relying on the site, including betting, trading or fantasy decisions.</p>') +
        sec('Other sites', '<p>Links to other sites are for convenience. Their terms and privacy policies apply there, and we aren’t responsible '
            'for them.</p>') +
        sec('Privacy', '<p>See the <a href="privacy.html">privacy policy</a> for what the site collects and how to delete it.</p>') +
        sec('Changes and contact', f'<p>We may update these terms. The date at the top shows the latest version, and using the site after a change '
            f'means you accept it. Questions: {who}.</p>')
    )
    return shell('Terms of use', 'The terms for using Pocket Protector: information and entertainment only, not betting advice.', 'terms',
                 body, site_url, analytics)


def build(site_url, analytics='', contact=None):
    contact = contact or {}
    for name, fn in (('privacy', privacy), ('terms', terms)):
        open(P('docs', name + '.html'), 'w', encoding='utf-8').write(fn(site_url, analytics, contact))
    sm = P('docs', 'sitemap.xml')   # add both pages to the sitemap gamepages.build just wrote
    if os.path.exists(sm):
        s = open(sm, encoding='utf-8').read()
        day = (re.search(r'<lastmod>([^<]+)</lastmod>', s) or [None, ''])[1]
        add = ''.join(f'<url><loc>{site_url}{n}.html</loc>' + (f'<lastmod>{day}</lastmod>' if day else '') + '</url>\n'
                      for n in ('privacy', 'terms') if f'{site_url}{n}.html' not in s)
        open(sm, 'w', encoding='utf-8').write(s.replace('</urlset>', add + '</urlset>'))
    return 2
