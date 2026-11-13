// Runs in the page's own world (injected by hud.js). Moves Axiom's router to a new path without a reload:
// pushState + popstate, which the single-page app listens for. Content scripts cannot reach the page's router
// themselves, so they ask this script with a window event whose detail is the URL. Does nothing else.
window.addEventListener("callout-master:navigate", e => {
  const url = typeof e.detail === "string" ? e.detail : "";
  if (!/^https:\/\/axiom\.trade\//.test(url)) return;
  try {
    history.pushState(null, "", url);
    window.dispatchEvent(new PopStateEvent("popstate", { state: null }));
  } catch (err) { /* the content script falls back to a normal load */ }
});
