'use strict';

// Deterministic fit score 0-100 with an explanation list.
// niche (max 40) + audience size (max 35) + reachability/activity (max 25).
function scoreLead(lead, settings = {}) {
  const explanation = [];
  const text = [lead.name, lead.handle, lead.notes].filter(Boolean).join(' ').toLowerCase();
  const keywords = (settings.keywords || []).map((k) => String(k).trim().toLowerCase()).filter(Boolean);

  let niche = 0;
  for (const kw of keywords) {
    if (text.includes(kw)) {
      niche += 20;
      explanation.push(`niche match "${kw}" (+20)`);
    } else {
      const words = kw.split(/\s+/).filter((w) => w.length >= 4);
      if (words.some((w) => text.includes(w))) {
        niche += 8;
        explanation.push(`partial niche match for "${kw}" (+8)`);
      }
    }
  }
  niche = Math.min(40, niche);
  if (niche === 0) explanation.push('no niche keyword match (+0)');

  const f = Number(lead.followers);
  let size;
  if (lead.followers === null || lead.followers === undefined || !Number.isFinite(f) || f < 0) {
    size = 0;
    explanation.push('audience size unknown (+0)');
  } else if (f < 100) {
    size = 5;
    explanation.push('very small audience under 100 (+5)');
  } else if (f < 1000) {
    size = 15;
    explanation.push('small audience 100-999 (+15)');
  } else if (f <= 200000) {
    size = 35;
    explanation.push('sweet-spot audience 1k-200k (+35)');
  } else if (f <= 1000000) {
    size = 20;
    explanation.push('large audience 200k-1M (+20)');
  } else {
    size = 10;
    explanation.push('very large audience over 1M (+10)');
  }

  let activity = 0;
  if (lead.contact && /@/.test(lead.contact)) { activity += 10; explanation.push('has a contact email (+10)'); }
  if (lead.url) { activity += 5; explanation.push('has a profile link (+5)'); }
  if (lead.notes && String(lead.notes).trim()) { activity += 5; explanation.push('has notes (+5)'); }
  if (/\b(active|weekly|daily|posts?|uploads?|streams?|new video)\b/i.test(String(lead.notes || ''))) {
    activity += 5;
    explanation.push('activity hint in notes (+5)');
  }
  activity = Math.min(25, activity);

  const total = Math.max(0, Math.min(100, Math.round(niche + size + activity)));
  return { score: total, explanation, breakdown: { niche, size, activity } };
}

function createScoring({ store, getSettings }) {
  return {
    // Score a lead object supplied by the caller (not saved).
    async explain(lead) {
      return scoreLead(lead, await getSettings());
    },
    // Recompute scores for every saved lead.
    async rescoreAll() {
      const s = await getSettings();
      return store.transact('leads', (items) => {
        for (const l of items) {
          const r = scoreLead(l, s);
          l.score = r.score;
          l.explanation = r.explanation;
        }
        return { updated: items.length };
      });
    }
  };
}

module.exports = { scoreLead, createScoring };
