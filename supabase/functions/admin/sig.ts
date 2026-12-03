// Request signing shared by the Greenhouse functions.
// Headers: x-gh-ts (unix seconds), x-gh-nonce (32 hex chars, random per request),
// x-gh-sig = hex(HMAC-SHA256(key, ts + "\n" + nonce + "\n" + action + "\n" + hex(SHA-256(raw body))))
// where key is the 32-byte key given as 64 hex chars.

export const MAX_BODY = 5_000_000;
const SKEW = 120;

function hexToBytes(h: string): Uint8Array {
  const out = new Uint8Array(h.length / 2);
  for (let i = 0; i < out.length; i++) out[i] = parseInt(h.substr(i * 2, 2), 16);
  return out;
}

function toHex(b: ArrayBuffer): string {
  return [...new Uint8Array(b)].map((x) => x.toString(16).padStart(2, "0")).join("");
}

export async function sha256Hex(data: Uint8Array): Promise<string> {
  return toHex(await crypto.subtle.digest("SHA-256", data));
}

export type SigParts = { ts: string; nonce: string; sig: string };

export function sigHeaders(req: Request): SigParts | null {
  const ts = req.headers.get("x-gh-ts") ?? "";
  const nonce = req.headers.get("x-gh-nonce") ?? "";
  const sig = req.headers.get("x-gh-sig") ?? "";
  if (!/^\d{9,11}$/.test(ts) || !/^[0-9a-f]{32}$/.test(nonce) || !/^[0-9a-f]{64}$/.test(sig)) return null;
  if (Math.abs(Math.floor(Date.now() / 1000) - Number(ts)) > SKEW) return null;
  return { ts, nonce, sig };
}

export async function sigValid(keyHex: string | null | undefined, p: SigParts, action: string, body: Uint8Array): Promise<boolean> {
  if (!keyHex || !/^[0-9a-f]{64}$/.test(keyHex)) return false;
  const key = await crypto.subtle.importKey("raw", hexToBytes(keyHex), { name: "HMAC", hash: "SHA-256" }, false, ["sign"]);
  const msg = `${p.ts}\n${p.nonce}\n${action}\n${await sha256Hex(body)}`;
  const want = toHex(await crypto.subtle.sign("HMAC", key, new TextEncoder().encode(msg)));
  let diff = 0;
  for (let i = 0; i < 64; i++) diff |= want.charCodeAt(i) ^ p.sig.charCodeAt(i);
  return diff === 0;
}
