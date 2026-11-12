'use strict';
const { createLeadRepo } = require('./repo');
const { createYoutubeLeads } = require('./youtube');
const { createTiktokLeads } = require('./tiktok');
const { createDiscordLeads } = require('./discord');

// Builds the leads service: per-platform objects plus importCaptured for the built-in browser.
function createLeads({ store, getSettings, logger, fetchImpl }) {
  const repo = createLeadRepo({ store, getSettings });
  const leads = {
    youtube: createYoutubeLeads({ repo, getSettings, logger, fetchImpl }),
    tiktok: createTiktokLeads({ repo, getSettings }),
    discord: createDiscordLeads({ repo }),
    // Items from page extractors: [{platform, handle, name, url, followers, notes}].
    // Normalized, deduped by platform+handle and platform+url, scored, saved.
    async importCaptured(items) {
      if (!Array.isArray(items)) throw new Error('importCaptured expects an array');
      const result = await repo.addLeads(items.slice(0, 500));
      logger && logger.info('captured leads imported', { received: items.length, added: result.added.length, skipped: result.skipped });
      return { added: result.added, skipped: result.skipped };
    },
    listAll: (filter = {}) => repo.listLeads(filter),
    setStatus: repo.setStatus,
    remove: repo.removeLead
  };
  return leads;
}

module.exports = { createLeads };
