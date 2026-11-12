// Renders src/ui/index.html in Chromium with a mocked window.api and saves
// docs/screenshots/ui.png (chat view with a seeded conversation and an open tool card).
// Usage: NODE_PATH=/opt/node22/lib/node_modules node build/scripts/screenshot-ui.js
const path = require('path');
const { chromium } = require('playwright');

const root = path.resolve(__dirname, '..', '..');
const out = path.join(root, 'docs', 'screenshots', 'ui.png');

// Runs in the page before app scripts. Mirrors the shapes main.js/preload.js return.
function mockApi() {
  const now = Date.now();
  const day = 86400000;
  const convs = [
    { id: 'c1', title: 'Creator DMs for Monkee Mystery', updatedAt: new Date(now).toISOString() },
    { id: 'c2', title: 'Partner announcement: Sunny Arcade', updatedAt: new Date(now - 0.5 * day).toISOString() },
    { id: 'c3', title: 'TikTok plan for this week', updatedAt: new Date(now - 2 * day).toISOString() },
    { id: 'c4', title: 'Discord partner servers', updatedAt: new Date(now - 4 * day).toISOString() },
    { id: 'c5', title: 'Old YouTube outreach', updatedAt: new Date(now - 40 * day).toISOString() },
  ];
  const drafts = [
    { id: 'd1', name: 'Sunny Arcade', handle: '@sunnyarcade', url: 'https://www.tiktok.com/@sunnyarcade', status: 'draft',
      body: 'Hi Sunny! Monkee Mystery is a small detective game with a night-market map. Your puzzle streams fit it well. Want an early build key?' },
    { id: 'd2', name: 'Pixel Lantern', handle: '@pixellantern', url: 'https://www.tiktok.com/@pixellantern', status: 'draft',
      body: 'Hey Pixel, love the lantern-lit level design in your last video. We are launching a mystery game next month and think your audience would enjoy it.' },
    { id: 'd3', name: 'Retro Kestrel', handle: '@retrokestrel', url: 'https://www.tiktok.com/@retrokestrel', status: 'sent',
      body: 'Hi! Retro Kestrel, your retro horror playthroughs are great. Monkee Mystery is a pre-release game with a similar tone. Happy to share a demo.' },
  ];
  const convDetail = {
    id: 'c1',
    title: 'Creator DMs for Monkee Mystery',
    messages: [
      { role: 'user', content: 'Here are some creators, draft a DM for each' },
      {
        role: 'assistant',
        content: 'I drafted one short DM per creator from your captured list. Each one mentions a specific video, and you send them yourself.',
        tools: [{ id: 't1', name: 'drafts.generate', title: 'Drafted 3 DMs', status: 'done', result: { drafts } }],
      },
      {
        role: 'assistant',
        content: '**Next steps**\n- Copy each draft and open the profile\n- Paste it yourself, then mark it sent\n- Use `Mark replied` when they answer',
      },
    ],
  };
  const skills = [
    { id: 'outreach-dm', name: 'Outreach DM', description: 'Short, specific creator messages', source: 'builtin' },
    { id: 'emoji-announcements', name: 'Emoji Announcements', description: 'Launch posts with emoji', source: 'builtin' },
    { id: 'partner-recap', name: 'Partner Recap', description: 'Weekly partner summary', source: 'user' },
  ];
  const logs = [
    { ts: new Date(now - 60000).toISOString(), level: 'info', module: 'llm', message: 'Ollama available: true' },
    { ts: new Date(now - 30000).toISOString(), level: 'info', module: 'leads.tiktok', message: 'Imported 4 profiles' },
    { ts: new Date(now - 9000).toISOString(), level: 'warn', module: 'announce', message: 'Telegram not configured' },
  ];
  const handlers = {
    'store.getSettings': () => ({ gameName: 'Monkee Mystery', keywords: ['indie horror', 'retro mystery'] }),
    'llm.isAvailable': () => true,
    'conversations.list': () => convs,
    'conversations.search': () => convs,
    'conversations.get': () => convDetail,
    'skills.list': () => skills,
    'logger.getRecent': () => logs,
    'leads.listAll': () => [],
    'drafts.list': () => drafts,
    'announce.triggers.list': () => [],
    'leads.tiktok.searchUrls': () => [],
    'leads.listAll': () => [],
  };
  window.api = {
    call: (p, ...args) => Promise.resolve(handlers[p] ? handlers[p](...args) : []),
    on: () => () => {},
    win: { minimize() {}, maximize() {}, close() {} },
    openExternal: () => Promise.resolve(true),
    appInfo: () => Promise.resolve({}),
    agent: { stream() {}, abort() {}, onEvent: () => () => {} },
    browser: {
      captured: () => Promise.resolve([]),
      state: () => Promise.resolve({}),
      show: () => Promise.resolve({}),
      hide: () => Promise.resolve(true),
      setBounds() {},
      navigate: () => Promise.resolve(true),
      back: () => Promise.resolve({}),
      forward: () => Promise.resolve({}),
      reload: () => Promise.resolve(true),
      capture: () => Promise.resolve({}),
      autoScroll: () => Promise.resolve({}),
    },
  };
}

(async () => {
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: 1280, height: 820 }, deviceScaleFactor: 1 });
  await page.addInitScript(mockApi);
  await page.goto('file://' + path.join(root, 'src', 'ui', 'index.html'));
  await page.waitForSelector('.conv-item');
  await page.click('.conv-item[data-id="c1"] .conv-title');
  await page.waitForSelector('.tool-card');
  await page.click('.tool-head');
  await page.waitForTimeout(400);
  await page.screenshot({ path: out });
  await browser.close();
  console.log('wrote', out);
})().catch((e) => {
  console.error(e);
  process.exit(1);
});
