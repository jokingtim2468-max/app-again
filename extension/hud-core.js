// Pure logic for the Axiom HUD (hud.js): no DOM and no chrome.* calls, so node can test it.
// The HUD is display and navigation only: it never clicks Axiom's buy or sell buttons.

export const LOGO_PX = 28;          // the collapsed logo: the same height as Axiom's search bar
export const SIDEBAR_W = 300;       // the docked sidebar's width (it overlays the page's right edge)
export const SEARCH_HINT = /search by token/i;
export const NAV_WAIT_MS = 800;     // how long a client-side navigation gets to show before we fall back

// The search bar: the first input whose placeholder (or aria-label) says "Search by token".
// inputs = [{placeholder, label, ...}] in page order; returns the matching entry or null.
export function findSearchInput(inputs) {
  return (inputs || []).find(i => SEARCH_HINT.test(String(i.placeholder || "")) ||
                                 SEARCH_HINT.test(String(i.label || ""))) || null;
}

// Where the collapsed logo goes. search and header are plain rects ({left, top, right, width, height}) or null.
// Right of the search bar, centred on its height; else the header's right side; else the top-right corner.
export function logoSpot(search, header, view) {
  let left, top;
  if (search && search.width > 0) {
    left = search.right + 8;
    top = search.top + (search.height - LOGO_PX) / 2;
  } else if (header && header.width > 0) {
    left = header.right - LOGO_PX - 12;
    top = header.top + (header.height - LOGO_PX) / 2;
  } else {
    left = view.width - LOGO_PX - 12;
    top = 12;
  }
  return {
    left: Math.round(Math.min(Math.max(0, left), Math.max(0, view.width - LOGO_PX))),
    top: Math.round(Math.min(Math.max(0, top), Math.max(0, view.height - LOGO_PX))),
  };
}

// The docked sidebar: full height below Axiom's header, on the right edge. headerRect may be null.
export function sidebarBox(headerRect, view) {
  const headerBottom = headerRect && headerRect.height > 0 ? Math.max(0, headerRect.bottom) : 0;
  const top = Math.min(headerBottom, Math.max(0, view.height - 1));
  return { top: Math.round(top), height: Math.max(1, Math.round(view.height - top)), width: Math.min(SIDEBAR_W, view.width) };
}

// The stored state, cleaned: a bad or missing value falls back to "open".
export function sanitizeHud(saved) {
  return { minimized: !!(saved && saved.minimized === true) };
}

// Sidebar open shows the panel; collapsed shows only the logo next to the search bar.
export function hudView(state) {
  return { panel: !state.minimized, logo: !!state.minimized };
}

export function minimize(state) {
  return { ...state, minimized: true };
}

export function restore(state) {
  return { ...state, minimized: false };
}

// The count on the logo. Nothing when there is nothing to do.
export function hudBadge(count) {
  const n = Number(count) || 0;
  return n > 99 ? "99+" : n > 0 ? String(n) : "";
}

// Soft navigation check: the page is on the target path, and it reacted (title changed or DOM changed).
export function softNavOk({ wantPath, gotPath, titleChanged, mutations }) {
  return !!wantPath && wantPath === gotPath && (!!titleChanged || Number(mutations) > 0);
}

// The path of a link (for comparing with location.pathname). Null when it is not a usable URL.
export function pathOf(url) {
  try { return new URL(url).pathname; } catch (e) { return null; }
}
