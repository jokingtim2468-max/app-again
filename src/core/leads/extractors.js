'use strict';
// Page extractors for the built-in browser. Each extractor is a self-contained
// JS string meant to run inside the page (executeJavaScript). It returns an
// array of {platform, handle, name, url, followers, notes}. Nothing here
// clicks, follows, or messages anyone: it only reads what is already on screen.

// Parses "12.3K", "1.2M", "4,512", "900" into an integer. Returns null if unparseable.
// Must stay self-contained: it is serialized into page scripts via toString().
function parseCount(input) {
  if (typeof input === 'number') return Number.isFinite(input) && input >= 0 ? Math.round(input) : null;
  if (typeof input !== 'string') return null;
  var s = input.replace(/[\s ]+/g, '');
  var m = /^(\d+(?:[.,]\d+)*)([kKmMbB])?$/.exec(s);
  if (!m) return null;
  var num = m[1];
  var suffix = (m[2] || '').toLowerCase();
  var value;
  if (suffix) {
    var mult = suffix === 'k' ? 1e3 : suffix === 'm' ? 1e6 : 1e9;
    value = parseFloat(num.replace(',', '.')) * mult;
  } else if (/^\d{1,3}([.,]\d{3})+$/.test(num)) {
    value = parseInt(num.replace(/[.,]/g, ''), 10);
  } else {
    value = parseFloat(num.replace(',', '.'));
  }
  return Number.isFinite(value) ? Math.round(value) : null;
}

// The page-side extractor. Self-contained: it only uses its arguments and the
// page globals document, location and URL. Every anchor is handled in its own
// try/catch, and any unexpected failure returns [].
function pageExtractor(kind, parseCountFn) {
  var out = [];
  var seen = {};
  try {
    var anchors = Array.prototype.slice.call(document.querySelectorAll('a[href]'));
    var baseHref = (typeof location !== 'undefined' && location.href) || '';
    var textOf = function (el) { return String((el && el.textContent) || '').replace(/\s+/g, ' ').trim(); };
    var hrefOf = function (el) { return String((el && el.getAttribute && el.getAttribute('href')) || (el && el.href) || ''); };
    var absUrl = function (href) { try { return new URL(href, baseHref).href; } catch (e) { return ''; } };
    var within = function (node, card) {
      var n = node;
      for (var i = 0; n && i < 15; i++) { if (n === card) return true; n = n.parentElement; }
      return false;
    };
    // Smallest ancestor (up to 6 levels) whose text matches re; falls back to the 6th ancestor.
    var cardFor = function (el, re) {
      var n = el;
      var fallback = el;
      for (var i = 0; n && i < 6; i++) {
        if (re.test(textOf(n))) return n;
        fallback = n;
        n = n.parentElement;
      }
      return fallback;
    };
    var countIn = function (card, re) {
      var m = re.exec(textOf(card));
      return m ? parseCountFn(m[1]) : null;
    };
    var add = function (rec) {
      if (!rec.handle) return;
      var key = (rec.platform + ':' + rec.handle).toLowerCase();
      if (seen[key]) return;
      seen[key] = true;
      out.push(rec);
    };
    var cleanName = function (s, fallback) {
      var t = String(s || '').replace(/^@/, '').trim();
      if (!t || t.length > 80 || /^(follow|following|profile|view|visit|join|more|subscribe)$/i.test(t)) return fallback;
      return t;
    };
    var each = function (fn) {
      anchors.forEach(function (a) { try { fn(a); } catch (e) { /* skip this anchor */ } });
    };

    if (kind === 'tiktok') {
      each(function (a) {
        var m = /\/@([A-Za-z0-9._]{2,24})(?=[\/?#]|$)/.exec(hrefOf(a));
        if (!m) return;
        var handle = m[1];
        var card = cardFor(a, /follower/i);
        add({
          platform: 'tiktok',
          handle: handle,
          name: cleanName(textOf(a), handle),
          url: 'https://www.tiktok.com/@' + handle,
          followers: countIn(card, /([\d.,]+\s*[KMBkmb]?)\s*followers?/i),
          notes: ''
        });
      });
    } else if (kind === 'youtube') {
      each(function (a) {
        var href = hrefOf(a);
        var handle = null;
        var url = '';
        var m = /(?:^|youtube\.com)\/@([^\/?#\s]{2,100})/.exec(href);
        if (m) {
          handle = decodeURIComponent(m[1]);
          url = 'https://www.youtube.com/@' + handle;
        } else {
          m = /\/channel\/(UC[\w-]{20,})/.exec(href);
          if (m) {
            handle = m[1];
            url = 'https://www.youtube.com/channel/' + handle;
          }
        }
        if (!handle) return;
        var card = cardFor(a, /subscriber/i);
        add({
          platform: 'youtube',
          handle: handle,
          name: cleanName(textOf(a), handle),
          url: url,
          followers: countIn(card, /([\d.,]+\s*[KMBkmb]?)\s*subscribers?/i),
          notes: ''
        });
      });
    } else {
      // Discord server listings: disboard.org, top.gg, discord.com/servers
      var listRe = kind === 'disboard'
        ? /\/server\/(?:join\/)?([A-Za-z0-9_-]{3,40})(?=[\/?#]|$)/
        : kind === 'topgg'
          ? /\/servers\/(\d{5,25})(?=[\/?#]|$)/
          : /\/servers\/([A-Za-z0-9_-]{2,60})(?=[\/?#]|$)/;
      each(function (a) {
        var href = hrefOf(a);
        var m = listRe.exec(href);
        if (!m) return;
        var slug = m[1];
        var card = cardFor(a, /member/i);
        var invite = null;
        var tags = [];
        anchors.forEach(function (b) {
          try {
            if (!within(b, card)) return;
            var bh = hrefOf(b);
            if (!invite) {
              var im = /discord(?:\.gg|(?:app)?\.com\/invite)\/([A-Za-z0-9-]{2,32})/i.exec(bh);
              if (im) invite = im[1];
            }
            if (/\/(tags?|categor(?:y|ies))\//i.test(bh)) {
              var t = textOf(b);
              if (t && t.length <= 40 && tags.indexOf(t) < 0) tags.push(t);
            }
          } catch (e) { /* skip */ }
        });
        add({
          platform: 'discord',
          handle: invite || slug,
          name: cleanName(textOf(a), slug),
          url: invite ? 'https://discord.gg/' + invite : absUrl(href),
          followers: countIn(card, /([\d.,]+\s*[KMBkmb]?)\s*members?/i),
          notes: tags.join(', ')
        });
      });
    }
  } catch (e) {
    return [];
  }
  return out;
}

const HOST_KINDS = [
  [/(^|\.)tiktok\.com$/i, 'tiktok'],
  [/(^|\.)youtube\.com$/i, 'youtube'],
  [/(^|\.)disboard\.org$/i, 'disboard'],
  [/(^|\.)top\.gg$/i, 'topgg'],
  [/(^|\.)discord\.com$/i, 'discordweb']
];

function extractorKind(hostname) {
  const h = String(hostname || '').toLowerCase();
  for (const [re, kind] of HOST_KINDS) if (re.test(h)) return kind;
  return null;
}

// Returns a self-contained IIFE string for the given page hostname. Unsupported
// hosts get a no-op script that evaluates to [].
function extractorScript(hostname) {
  const kind = extractorKind(hostname);
  if (!kind) return '(function () { return []; })()';
  return `(${pageExtractor.toString()})(${JSON.stringify(kind)}, ${parseCount.toString()})`;
}

module.exports = { parseCount, extractorScript, extractorKind, pageExtractor };
