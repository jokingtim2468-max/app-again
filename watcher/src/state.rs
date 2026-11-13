//! Per-coin state. Every struct here has a fixed size (no heap per coin), so RAM is
//! `coins x size_of::<Coin>()`, which is also the estimate the memory cap uses.
//!
//! Keys: a coin is keyed by the first 8 bytes of its mint, and a user by the first 8 bytes of its
//! wallet. A collision between two different mints is counted and the newcomer is skipped, so no
//! coin is ever mixed with another. User keys only feed the unique-buyer and sniper counts, where a
//! collision between two wallets (about 2^-64 per pair) is negligible.

use std::collections::HashMap;
use std::mem::size_of;

pub const TRADES: usize = 64; // recent trades kept per coin (ring buffer)
pub const EARLY: usize = 50; // early buyers tracked per coin (first same-slot buyers)

#[derive(Clone, Copy, Default, Debug, PartialEq)]
pub struct Trade {
    pub sol: u64,
    pub tokens: u64,
    pub user: u64,
    /// unix seconds in the low 31 bits, is_buy in the top bit (keeps Trade at 32 bytes)
    ts_buy: u32,
    price: f32,
}

impl Trade {
    pub fn ts(&self) -> u32 {
        self.ts_buy & 0x7fff_ffff
    }
    pub fn is_buy(&self) -> bool {
        self.ts_buy >> 31 == 1
    }
    pub fn price(&self) -> f64 {
        self.price as f64
    }
}

#[derive(Clone, Copy, Default)]
pub struct Early {
    pub user: u64,
    /// tokens this early buyer holds now (buys minus sells, floored at 0)
    pub net: u64,
}

#[derive(Clone, Copy)]
pub struct Coin {
    pub mint: [u8; 32],
    /// UTF-8 bytes, NUL padded (names longer than this are cut at a character boundary)
    pub name: [u8; 24],
    pub symbol: [u8; 12],
    pub creator: u64,
    pub created: u32,
    pub last_trade: u32,
    /// slot of the create transaction; the same-slot buyers are the "first block"
    pub create_slot: u64,
    pub total_supply: u64,
    pub total_trades: u32,
    pub ring: [Trade; TRADES],
    /// how many ring slots are filled (grows to TRADES, then the ring is full)
    pub filled: u8,
    pub head: u8,
    pub early: [Early; EARLY],
    pub early_len: u8,
    /// more same-slot buyers than EARLY: the sniper share is then a lower bound
    pub early_overflow: bool,
    pub creator_bought: bool,
    pub creator_sold: bool,
    pub last_price: f32,
}

pub const COIN_BYTES: usize = size_of::<Coin>();

/// Writes `s` into a fixed buffer, cut at a character boundary, NUL padded.
fn fixed<const N: usize>(s: &str) -> [u8; N] {
    let mut cut = s.len().min(N);
    while !s.is_char_boundary(cut) {
        cut -= 1;
    }
    let mut out = [0u8; N];
    out[..cut].copy_from_slice(&s.as_bytes()[..cut]);
    out
}

pub fn unfixed(b: &[u8]) -> &str {
    let end = b.iter().position(|&c| c == 0).unwrap_or(b.len());
    std::str::from_utf8(&b[..end]).unwrap_or("")
}

pub fn key_of(bytes: &[u8; 32]) -> u64 {
    u64::from_le_bytes(bytes[..8].try_into().expect("32-byte key"))
}

#[derive(Default, Clone, Copy, Debug)]
pub struct WindowStats {
    pub buys: u32,
    pub sells: u32,
    pub volume_sol: f64,
    pub unique_buyers: u32,
    pub high: f64,
    pub low: f64,
    /// the ring holds fewer trades than the window needs, so the counts are a lower bound
    pub truncated: bool,
}

#[derive(Default, Clone, Copy, Debug)]
pub struct Counters {
    pub events: u64,
    pub creates: u64,
    pub trades: u64,
    pub skipped: u64,
    pub unknown_mint_trades: u64,
    pub key_collisions: u64,
    pub drops_idle: u64,
    pub drops_cap: u64,
}

pub struct Store {
    pub coins: HashMap<u64, Coin>,
    pub idle_secs: u32,
    pub max_bytes: usize,
    pub counters: Counters,
}

impl Store {
    pub fn new(idle_secs: u32, max_mb: u64) -> Store {
        Store { coins: HashMap::new(), idle_secs, max_bytes: (max_mb as usize) * 1024 * 1024, counters: Counters::default() }
    }

    /// Estimated RAM for the coin table: entries x (key + Coin + a control byte).
    pub fn est_bytes(&self) -> usize {
        self.coins.len() * (size_of::<(u64, Coin)>() + 1)
    }

    #[allow(clippy::too_many_arguments)]
    pub fn on_create(&mut self, now: u32, slot: u64, mint: [u8; 32], creator: [u8; 32], name: &str, symbol: &str,
                     total_supply: u64) -> bool {
        self.counters.creates += 1;
        let key = key_of(&mint);
        match self.coins.get(&key) {
            Some(c) if c.mint == mint => return false, // the same create seen twice
            Some(_) => {
                self.counters.key_collisions += 1;
                return false;
            }
            None => {}
        }
        let coin = Coin {
            mint,
            name: fixed(name),
            symbol: fixed(symbol),
            creator: key_of(&creator),
            created: now,
            last_trade: now,
            create_slot: slot,
            total_supply,
            total_trades: 0,
            ring: [Trade::default(); TRADES],
            filled: 0,
            head: 0,
            early: [Early::default(); EARLY],
            early_len: 0,
            early_overflow: false,
            creator_bought: false,
            creator_sold: false,
            last_price: 0.0,
        };
        self.coins.insert(key, coin);
        true
    }

    /// Returns false when the mint is not a coin we saw being created (its create was before we
    /// connected, or the create could not be decoded): such trades are counted, never guessed at.
    #[allow(clippy::too_many_arguments)]
    pub fn on_trade(&mut self, now: u32, slot: u64, mint: [u8; 32], sol: u64, tokens: u64, is_buy: bool,
                    user: [u8; 32], virtual_sol: u64, virtual_tokens: u64) -> bool {
        self.counters.trades += 1;
        let key = key_of(&mint);
        let Some(coin) = self.coins.get_mut(&key) else {
            self.counters.unknown_mint_trades += 1;
            return false;
        };
        if coin.mint != mint {
            self.counters.key_collisions += 1;
            return false;
        }
        let who = key_of(&user);
        let price = if virtual_tokens > 0 {
            (virtual_sol as f64 / 1e9) / (virtual_tokens as f64 / 1e6)
        } else {
            0.0
        };
        let ts = now & 0x7fff_ffff;
        let trade = Trade { sol, tokens, user: who, ts_buy: ts | (u32::from(is_buy) << 31), price: price as f32 };
        coin.ring[coin.head as usize] = trade;
        coin.head = ((coin.head as usize + 1) % TRADES) as u8;
        if (coin.filled as usize) < TRADES {
            coin.filled += 1;
        }
        coin.total_trades = coin.total_trades.saturating_add(1);
        coin.last_trade = now;
        coin.last_price = price as f32;
        if who == coin.creator {
            if is_buy {
                coin.creator_bought = true;
            } else {
                coin.creator_sold = true;
            }
        }
        // early buyers: a same-slot buy joins the set; every trade by a member moves its holding
        let n = coin.early_len as usize;
        if let Some(e) = coin.early[..n].iter_mut().find(|e| e.user == who) {
            e.net = if is_buy { e.net.saturating_add(tokens) } else { e.net.saturating_sub(tokens) };
        } else if is_buy && slot == coin.create_slot {
            if n < EARLY {
                coin.early[n] = Early { user: who, net: tokens };
                coin.early_len += 1;
            } else {
                coin.early_overflow = true;
            }
        }
        true
    }

    /// Drops idle coins, then the least recently active ones while the table is over the memory cap.
    pub fn sweep(&mut self, now: u32) {
        let idle = self.idle_secs;
        let before = self.coins.len();
        self.coins.retain(|_, c| now.saturating_sub(c.last_trade) <= idle);
        self.counters.drops_idle += (before - self.coins.len()) as u64;
        if self.est_bytes() > self.max_bytes {
            let keep = self.max_bytes / (size_of::<(u64, Coin)>() + 1);
            let over = self.coins.len().saturating_sub(keep);
            if over > 0 {
                let mut by_age: Vec<(u32, u64)> = self.coins.iter().map(|(k, c)| (c.last_trade, *k)).collect();
                let pivot = over - 1; // the `over` least recently active sit before this index
                by_age.select_nth_unstable(pivot);
                let doomed: Vec<u64> = by_age[..over].iter().map(|&(_, k)| k).collect();
                for k in doomed {
                    self.coins.remove(&k);
                    self.counters.drops_cap += 1;
                }
            }
        }
        if self.coins.capacity() > 64 && self.coins.len() < self.coins.capacity() / 4 {
            self.coins.shrink_to_fit();
        }
    }

    /// Trades inside the last `secs` seconds, from the ring.
    pub fn window(coin: &Coin, now: u32, secs: u32) -> WindowStats {
        let from = now.saturating_sub(secs);
        let filled = coin.filled as usize;
        let mut w = WindowStats { low: f64::INFINITY, ..Default::default() };
        let mut buyers: Vec<u64> = Vec::new();
        let mut oldest = u32::MAX;
        for t in &coin.ring[..filled] {
            oldest = oldest.min(t.ts());
            if t.ts() < from {
                continue;
            }
            if t.is_buy() {
                w.buys += 1;
                buyers.push(t.user);
            } else {
                w.sells += 1;
            }
            w.volume_sol += t.sol as f64 / 1e9;
            if t.price > 0.0 {
                w.high = w.high.max(t.price());
                w.low = w.low.min(t.price());
            }
        }
        buyers.sort_unstable();
        buyers.dedup();
        w.unique_buyers = buyers.len() as u32;
        if w.low == f64::INFINITY {
            w.low = 0.0;
        }
        w.truncated = filled == TRADES && oldest >= from;
        w
    }

    /// Share of supply held by the tracked same-slot buyers (0-1), None when it cannot be computed.
    pub fn sniper_share(coin: &Coin) -> Option<f64> {
        if coin.total_supply == 0 || coin.create_slot == 0 {
            return None;
        }
        let held: u128 = coin.early[..coin.early_len as usize].iter().map(|e| e.net as u128).sum();
        Some((held as f64 / coin.total_supply as f64).min(1.0))
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn mint(n: u8) -> [u8; 32] {
        let mut m = [0u8; 32];
        m[0] = n;
        m[1] = 0xee;
        m
    }

    fn make(idle: u32, max_mb: u64) -> Store {
        Store::new(idle, max_mb)
    }

    fn buy(s: &mut Store, now: u32, slot: u64, m: [u8; 32], user: u8, tokens: u64, vsol: u64) -> bool {
        let mut u = [0u8; 32];
        u[0] = user;
        u[9] = 1; // keep user keys distinct from mint keys
        s.on_trade(now, slot, m, 100_000_000, tokens, true, u, vsol, 1_000_000_000_000)
    }

    fn sell(s: &mut Store, now: u32, m: [u8; 32], user: u8, tokens: u64) -> bool {
        let mut u = [0u8; 32];
        u[0] = user;
        u[9] = 1;
        s.on_trade(now, 999, m, 50_000_000, tokens, false, u, 30_000_000_000, 1_000_000_000_000)
    }

    #[test]
    fn coin_struct_is_fixed_size_and_trade_is_packed() {
        assert_eq!(size_of::<Trade>(), 32);
        assert!(COIN_BYTES < 4096, "coin is {COIN_BYTES} bytes");
    }

    #[test]
    fn trades_need_a_seen_create_and_matching_mint() {
        let mut s = make(1800, 3072);
        assert!(!buy(&mut s, 100, 5, mint(1), 1, 10, 30_000_000_000));
        assert_eq!(s.counters.unknown_mint_trades, 1);
        assert!(s.on_create(100, 5, mint(1), [9; 32], "Coin", "C", 1_000_000));
        assert!(buy(&mut s, 101, 5, mint(1), 1, 10, 30_000_000_000));
        // a create seen twice is ignored
        assert!(!s.on_create(102, 5, mint(1), [9; 32], "Coin", "C", 1_000_000));
    }

    #[test]
    fn rolling_windows_count_only_recent_trades() {
        let mut s = make(1800, 3072);
        s.on_create(1000, 1, mint(2), [9; 32], "W", "W", 1_000_000_000);
        buy(&mut s, 1000, 1, mint(2), 1, 10, 30_000_000_000);
        buy(&mut s, 1200, 1, mint(2), 2, 10, 60_000_000_000);
        buy(&mut s, 1230, 1, mint(2), 2, 10, 45_000_000_000);
        sell(&mut s, 1250, mint(2), 3, 5);
        let c = s.coins.get(&key_of(&mint(2))).unwrap();
        let w1 = Store::window(c, 1260, 60);
        // the window is [now-60, now]: the buys at 1200 and 1230 and the sell at 1250, all by user 2
        assert_eq!((w1.buys, w1.sells, w1.unique_buyers), (2, 1, 1));
        let w5 = Store::window(c, 1260, 300);
        assert_eq!((w5.buys, w5.sells, w5.unique_buyers), (3, 1, 2)); // buys at 1000, 1200, 1230 by users 1 and 2
        assert!(!w5.truncated);
        assert!(w5.high > w5.low && w5.low > 0.0);
        assert!((w5.volume_sol - 0.35).abs() < 1e-9); // three 0.1 SOL buys + one 0.05 SOL sell
        // a later window with nothing in it is empty
        let w_late = Store::window(c, 2000, 300);
        assert_eq!((w_late.buys, w_late.sells, w_late.unique_buyers), (0, 0, 0));
    }

    #[test]
    fn ring_keeps_the_last_64_and_flags_truncated_windows() {
        let mut s = make(1800, 3072);
        s.on_create(1000, 1, mint(3), [9; 32], "R", "R", 1_000_000_000);
        for i in 0..100u32 {
            buy(&mut s, 1000 + i / 4, 1, mint(3), (i % 200) as u8, 1, 30_000_000_000);
        }
        let c = s.coins.get(&key_of(&mint(3))).unwrap();
        assert_eq!(c.filled as usize, TRADES);
        assert_eq!(c.total_trades, 100);
        let w = Store::window(c, 1025, 300);
        assert!(w.truncated, "64 trades cannot prove a 5 minute window is complete");
        assert_eq!(w.buys as usize, TRADES);
    }

    #[test]
    fn sniper_share_uses_same_slot_buyers_and_their_sells() {
        let mut s = make(1800, 3072);
        s.on_create(1000, 77, mint(4), [9; 32], "S", "S", 1_000_000);
        buy(&mut s, 1000, 77, mint(4), 1, 300_000, 30_000_000_000); // same slot: early
        buy(&mut s, 1000, 77, mint(4), 2, 200_000, 30_000_000_000); // same slot: early
        buy(&mut s, 1003, 80, mint(4), 3, 500_000, 30_000_000_000); // later slot: not early
        sell(&mut s, 1010, mint(4), 1, 100_000); // early user 1 sold a part
        let c = s.coins.get(&key_of(&mint(4))).unwrap();
        assert_eq!(c.early_len, 2);
        let share = Store::sniper_share(c).unwrap();
        assert!((share - 0.4).abs() < 1e-9, "200k + 200k of 1M supply, got {share}"); // (200_000 + 200_000) / 1_000_000
    }

    #[test]
    fn sniper_share_is_none_without_supply_or_slot_and_flags_overflow() {
        let mut s = make(1800, 3072);
        s.on_create(1000, 9, mint(5), [9; 32], "O", "O", 0);
        buy(&mut s, 1000, 9, mint(5), 1, 1, 30_000_000_000);
        assert_eq!(Store::sniper_share(s.coins.get(&key_of(&mint(5))).unwrap()), None);

        let mut s = make(1800, 3072);
        s.on_create(1000, 9, mint(6), [9; 32], "O", "O", 1_000_000);
        for u in 0..(EARLY as u8 + 5) {
            buy(&mut s, 1000, 9, mint(6), u, 1, 30_000_000_000);
        }
        let c = s.coins.get(&key_of(&mint(6))).unwrap();
        assert_eq!(c.early_len as usize, EARLY);
        assert!(c.early_overflow);
    }

    #[test]
    fn creator_flags_follow_the_creator_wallet() {
        let mut s = make(1800, 3072);
        let mut creator = [0u8; 32];
        creator[0] = 42;
        s.on_create(1000, 1, mint(7), creator, "F", "F", 1_000_000);
        let mut u = creator;
        s.on_trade(1001, 2, mint(7), 1, 1, true, u, 30_000_000_000, 1_000_000_000_000);
        u[0] = 43;
        s.on_trade(1002, 2, mint(7), 1, 1, false, u, 30_000_000_000, 1_000_000_000_000);
        let c = s.coins.get(&key_of(&mint(7))).unwrap();
        assert!(c.creator_bought);
        assert!(!c.creator_sold);
    }

    #[test]
    fn idle_coins_are_dropped_and_active_ones_kept() {
        let mut s = make(600, 3072); // 10 minutes
        s.on_create(1000, 1, mint(8), [9; 32], "I", "I", 1);
        s.on_create(1000, 1, mint(9), [9; 32], "J", "J", 1);
        buy(&mut s, 1500, 1, mint(9), 1, 1, 30_000_000_000);
        s.sweep(1000 + 601); // mint 8 has been quiet for 601 seconds
        assert!(!s.coins.contains_key(&key_of(&mint(8))));
        assert!(s.coins.contains_key(&key_of(&mint(9))));
        assert_eq!(s.counters.drops_idle, 1);
    }

    #[test]
    fn memory_cap_evicts_least_recently_active_first() {
        let mut s = make(3600, 0);
        // cap of exactly 3 coins
        s.max_bytes = 3 * (size_of::<(u64, Coin)>() + 1);
        for i in 0..5u8 {
            s.on_create(1000 + i as u32, 1, mint(20 + i), [9; 32], "M", "M", 1);
        }
        // coin 20 is the oldest, then 21 (but 21 gets a trade and becomes fresh)
        buy(&mut s, 1100, 1, mint(21), 1, 1, 30_000_000_000);
        s.sweep(1200);
        assert_eq!(s.coins.len(), 3);
        assert!(!s.coins.contains_key(&key_of(&mint(20))));
        assert!(!s.coins.contains_key(&key_of(&mint(22))));
        assert!(s.coins.contains_key(&key_of(&mint(21))));
        assert_eq!(s.counters.drops_cap, 2);
        assert!(s.est_bytes() <= s.max_bytes);
    }

    #[test]
    fn long_names_are_cut_on_a_character_boundary() {
        let name = "é".repeat(20); // 40 bytes
        let b: [u8; 24] = fixed(&name);
        let s = unfixed(&b);
        assert!(s.len() <= 24 && name.starts_with(s));
        assert_eq!(unfixed(&fixed::<12>("TST")), "TST");
    }
}
