//! Decoding of pump.fun program logs.
//!
//! Sources (checked 2026-11-13):
//! - Program id 6EF8rrecthR5Dkzon8Nwu78hRvfCKubJ14M5uBEwF6P (pump.fun bonding-curve program):
//!   https://docs.solanatracker.io/yellowstone-grpc/examples/pumpfun-transactions
//!   https://substreams.dev/packages/daiko-pump-fun-substreams/latest (lists CreateEvent, TradeEvent, CompleteEvent)
//! - Events are Anchor events: the program writes "Program data: <base64>" log lines, and the payload is
//!   an 8-byte discriminator (sha256("event:<Name>")[..8], computed locally and checked) followed by
//!   Borsh-encoded fields. The field order below follows the pump.fun IDL as described by the sources
//!   above; fields after the ones read here are ignored. NOT verified against the official IDL file.
//!
//! A field that cannot be decoded reliably makes the whole event skipped (and counted), never guessed.

pub const PUMP_PROGRAM: &str = "6EF8rrecthR5Dkzon8Nwu78hRvfCKubJ14M5uBEwF6P";
/// sha256("event:CreateEvent")[..8]
pub const CREATE_DISC: [u8; 8] = [27, 114, 169, 77, 222, 235, 99, 118];
/// sha256("event:TradeEvent")[..8]
pub const TRADE_DISC: [u8; 8] = [189, 219, 127, 211, 78, 230, 97, 238];
const LOG_PREFIX: &str = "Program data: ";

#[derive(Debug, PartialEq)]
pub enum Event {
    Create {
        mint: [u8; 32],
        creator: [u8; 32],
        name: String,
        symbol: String,
        total_supply: u64,
    },
    Trade {
        mint: [u8; 32],
        sol: u64,
        tokens: u64,
        is_buy: bool,
        user: [u8; 32],
        virtual_sol: u64,
        virtual_tokens: u64,
    },
}

/// Parse all pump.fun events in one transaction's log lines.
/// Returns (events, undecodable_count, a description of the first undecodable one: discriminator
/// hex and length only, for the log; never the payload).
pub fn parse_logs<S: AsRef<str>>(lines: &[S]) -> (Vec<Event>, u32, Option<String>) {
    let mut events = Vec::new();
    let mut skipped = 0u32;
    let mut first_bad: Option<String> = None;
    let bad = |bytes: &[u8], first: &mut Option<String>| {
        if first.is_none() {
            let hex: String = bytes.iter().take(8).map(|b| format!("{b:02x}")).collect();
            *first = Some(format!("disc={hex} len={}", bytes.len()));
        }
    };
    for line in lines {
        let Some(b64) = line.as_ref().strip_prefix(LOG_PREFIX) else { continue };
        // Not base64 means another program's log text in the same transaction (pump.fun's own events
        // are always valid base64), so it is not a pump.fun event and is not counted as one.
        let Some(bytes) = base64_decode(b64.trim()) else { continue };
        if bytes.len() < 8 {
            continue; // not an event (too short to have a discriminator)
        }
        let disc = &bytes[..8];
        let parsed = if disc == CREATE_DISC {
            parse_create(&bytes[8..])
        } else if disc == TRADE_DISC {
            parse_trade(&bytes[8..])
        } else {
            continue; // another program's event, or one we do not use
        };
        match parsed {
            Some(e) => events.push(e),
            None => {
                skipped += 1;
                bad(&bytes, &mut first_bad);
            }
        }
    }
    (events, skipped, first_bad)
}

struct Reader<'a> {
    b: &'a [u8],
    at: usize,
}

impl<'a> Reader<'a> {
    fn take(&mut self, n: usize) -> Option<&'a [u8]> {
        let end = self.at.checked_add(n)?;
        let s = self.b.get(self.at..end)?;
        self.at = end;
        Some(s)
    }
    fn u8(&mut self) -> Option<u8> {
        Some(self.take(1)?[0])
    }
    fn u32(&mut self) -> Option<u32> {
        Some(u32::from_le_bytes(self.take(4)?.try_into().ok()?))
    }
    fn u64(&mut self) -> Option<u64> {
        Some(u64::from_le_bytes(self.take(8)?.try_into().ok()?))
    }
    fn key(&mut self) -> Option<[u8; 32]> {
        self.take(32)?.try_into().ok()
    }
    fn string(&mut self) -> Option<String> {
        let n = self.u32()? as usize;
        if n > 1024 {
            return None; // no real token string is this long
        }
        String::from_utf8(self.take(n)?.to_vec()).ok()
    }
}

fn parse_create(body: &[u8]) -> Option<Event> {
    let mut r = Reader { b: body, at: 0 };
    let name = r.string()?;
    let symbol = r.string()?;
    let _uri = r.string()?;
    let mint = r.key()?;
    let _bonding_curve = r.key()?;
    let _user = r.key()?;
    let creator = r.key()?;
    let _timestamp = r.u64()?;
    let _virtual_tokens = r.u64()?;
    let _virtual_sol = r.u64()?;
    let _real_tokens = r.u64()?;
    let total_supply = r.u64()?;
    Some(Event::Create { mint, creator, name, symbol, total_supply })
}

fn parse_trade(body: &[u8]) -> Option<Event> {
    let mut r = Reader { b: body, at: 0 };
    let mint = r.key()?;
    let sol = r.u64()?;
    let tokens = r.u64()?;
    let is_buy = match r.u8()? {
        0 => false,
        1 => true,
        _ => return None,
    };
    let user = r.key()?;
    let _timestamp = r.u64()?;
    let virtual_sol = r.u64()?;
    let virtual_tokens = r.u64()?;
    Some(Event::Trade { mint, sol, tokens, is_buy, user, virtual_sol, virtual_tokens })
}

const B64: &[u8; 64] = b"ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";

/// Standard base64 with optional padding. None on any invalid character.
pub fn base64_decode(s: &str) -> Option<Vec<u8>> {
    let s = s.trim_end_matches('=');
    let mut out = Vec::with_capacity(s.len() * 3 / 4);
    let mut acc: u32 = 0;
    let mut bits = 0;
    for c in s.bytes() {
        let v = B64.iter().position(|&x| x == c)? as u32;
        acc = (acc << 6) | v;
        bits += 6;
        if bits >= 8 {
            bits -= 8;
            out.push((acc >> bits) as u8);
            acc &= (1 << bits) - 1;
        }
    }
    Some(out)
}

const B58: &[u8; 58] = b"123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz";

pub fn base58_encode(bytes: &[u8]) -> String {
    let zeros = bytes.iter().take_while(|&&b| b == 0).count();
    let mut digits: Vec<u8> = Vec::new(); // little-endian base58 digits
    for &byte in &bytes[zeros..] {
        let mut carry = byte as u32;
        for d in digits.iter_mut() {
            carry += (*d as u32) << 8;
            *d = (carry % 58) as u8;
            carry /= 58;
        }
        while carry > 0 {
            digits.push((carry % 58) as u8);
            carry /= 58;
        }
    }
    let mut out = String::with_capacity(zeros + digits.len());
    out.extend(std::iter::repeat('1').take(zeros));
    out.extend(digits.iter().rev().map(|&d| B58[d as usize] as char));
    out
}

/// Decodes a base58 string into exactly 32 bytes (a Solana address). None if it is not one.
pub fn base58_decode_key(s: &str) -> Option<[u8; 32]> {
    let zeros = s.bytes().take_while(|&c| c == b'1').count();
    let mut bytes: Vec<u8> = Vec::new(); // little-endian base256
    for c in s.bytes().skip(zeros) {
        let mut carry = B58.iter().position(|&x| x == c)? as u32;
        for b in bytes.iter_mut() {
            carry += (*b as u32) * 58;
            *b = (carry & 0xff) as u8;
            carry >>= 8;
        }
        while carry > 0 {
            bytes.push((carry & 0xff) as u8);
            carry >>= 8;
        }
    }
    let mut full = vec![0u8; zeros];
    full.extend(bytes.iter().rev());
    full.try_into().ok()
}

#[cfg(test)]
mod tests {
    use super::*;

    fn b64(bytes: &[u8]) -> String {
        const T: &[u8] = B64;
        let mut s = String::new();
        for c in bytes.chunks(3) {
            let n = (c[0] as u32) << 16 | (*c.get(1).unwrap_or(&0) as u32) << 8 | *c.get(2).unwrap_or(&0) as u32;
            for i in 0..4 {
                if i <= c.len() {
                    s.push(T[((n >> (18 - 6 * i)) & 63) as usize] as char);
                } else {
                    s.push('=');
                }
            }
        }
        s
    }

    fn trade_bytes(mint: [u8; 32], sol: u64, tokens: u64, is_buy: u8, user: [u8; 32]) -> Vec<u8> {
        let mut v = TRADE_DISC.to_vec();
        v.extend_from_slice(&mint);
        v.extend_from_slice(&sol.to_le_bytes());
        v.extend_from_slice(&tokens.to_le_bytes());
        v.push(is_buy);
        v.extend_from_slice(&user);
        v.extend_from_slice(&1_700_000_000i64.to_le_bytes());
        v.extend_from_slice(&30_000_000_000u64.to_le_bytes()); // virtual sol reserves
        v.extend_from_slice(&1_073_000_000_000_000u64.to_le_bytes()); // virtual token reserves
        v
    }

    fn create_bytes(mint: [u8; 32], creator: [u8; 32]) -> Vec<u8> {
        let mut v = CREATE_DISC.to_vec();
        for s in ["Test Coin", "TST", "https://example.invalid/m.json"] {
            v.extend_from_slice(&(s.len() as u32).to_le_bytes());
            v.extend_from_slice(s.as_bytes());
        }
        v.extend_from_slice(&mint);
        v.extend_from_slice(&[9u8; 32]); // bonding curve
        v.extend_from_slice(&creator); // user
        v.extend_from_slice(&creator); // creator
        v.extend_from_slice(&1_700_000_000i64.to_le_bytes());
        for n in [1_073_000_000_000_000u64, 30_000_000_000, 793_100_000_000_000, 1_000_000_000_000_000] {
            v.extend_from_slice(&n.to_le_bytes());
        }
        v
    }

    fn line(bytes: &[u8]) -> String {
        format!("{LOG_PREFIX}{}", b64(bytes))
    }

    #[test]
    fn base64_round_trip_and_known_value() {
        assert_eq!(base64_decode("Zm9v"), Some(b"foo".to_vec()));
        assert_eq!(base64_decode("Zm9vYg=="), Some(b"foob".to_vec()));
        assert_eq!(base64_decode("Zm9v!"), None);
        let data: Vec<u8> = (0..=255).collect();
        assert_eq!(base64_decode(&b64(&data)), Some(data));
    }

    #[test]
    fn base58_known_values_and_round_trip() {
        assert_eq!(base58_encode(&[0u8; 32]), "1".repeat(32));
        let mut one = [0u8; 32];
        one[31] = 1;
        assert_eq!(base58_encode(&one), "11111111111111111111111111111112");
        assert_eq!(base58_decode_key("11111111111111111111111111111112"), Some(one));
        let key = [0xabu8; 32];
        let s = base58_encode(&key);
        assert_eq!(base58_decode_key(&s), Some(key));
        assert_eq!(base58_decode_key("0OIl"), None); // characters outside the alphabet
        assert_eq!(base58_decode_key("2"), None); // not 32 bytes
    }

    #[test]
    fn pump_program_id_is_a_32_byte_address() {
        let k = base58_decode_key(PUMP_PROGRAM).expect("program id decodes");
        assert_eq!(base58_encode(&k), PUMP_PROGRAM);
    }

    #[test]
    fn parses_a_trade_log_line() {
        let mint = [7u8; 32];
        let user = [3u8; 32];
        let logs = vec![
            "Program 6EF8 invoke [1]".to_string(),
            line(&trade_bytes(mint, 500_000_000, 42_000_000, 1, user)),
            "Program 6EF8 success".to_string(),
        ];
        let (events, skipped, _) = parse_logs(&logs);
        assert_eq!(skipped, 0);
        assert_eq!(
            events,
            vec![Event::Trade {
                mint, sol: 500_000_000, tokens: 42_000_000, is_buy: true, user,
                virtual_sol: 30_000_000_000, virtual_tokens: 1_073_000_000_000_000,
            }]
        );
    }

    #[test]
    fn parses_a_create_log_line() {
        let mint = [5u8; 32];
        let creator = [6u8; 32];
        let (events, skipped, _) = parse_logs(&[line(&create_bytes(mint, creator))]);
        assert_eq!(skipped, 0);
        assert_eq!(
            events,
            vec![Event::Create {
                mint, creator, name: "Test Coin".into(), symbol: "TST".into(),
                total_supply: 1_000_000_000_000_000,
            }]
        );
    }

    #[test]
    fn bad_fields_are_skipped_and_counted_not_guessed() {
        // is_buy byte must be 0 or 1
        let bad_flag = trade_bytes([1u8; 32], 1, 1, 2, [2u8; 32]);
        // truncated trade
        let mut short = trade_bytes([1u8; 32], 1, 1, 1, [2u8; 32]);
        short.truncate(40);
        // not base64 at all: another program's text
        let broken = format!("{LOG_PREFIX}@@@@");
        let (events, skipped, _) = parse_logs(&[line(&bad_flag), line(&short), broken]);
        assert!(events.is_empty());
        assert_eq!(skipped, 2, "the non-base64 line is another program's text, not counted");
    }

    #[test]
    fn unrelated_logs_are_ignored_without_counting() {
        let other = {
            let mut v = vec![0u8; 8];
            v.extend_from_slice(&[1, 2, 3]);
            v
        };
        let (events, skipped, _) = parse_logs(&[
            "Program log: Instruction: Buy".to_string(),
            line(&other),
            "Program data: AAAA".to_string(),
        ]);
        assert!(events.is_empty());
        assert_eq!(skipped, 0);
    }
}
