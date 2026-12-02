//! Route data model. A route is ONE continuous recording:
//! Home(F) -> Table1(F) .. TableN(F) -> Deposit(F) -> Home(F).
//! Between marks we store the raw input events (relative mouse deltas)
//! so replay reproduces walking and camera turns (look direction).
//!
//! Each arrival can also carry a `Snapshot`: what the game looked like at
//! that mark. Replay compares the live screen with it and corrects the
//! heading and position before acting (see `nav.rs` and `player.rs`).
use image::{GrayImage, ImageFormat};
use serde::{Deserialize, Serialize};

#[derive(Clone, Copy, Debug, Serialize, Deserialize, PartialEq)]
pub enum InputEvent {
    KeyDown(u32), // key code from keys.rs
    KeyUp(u32),
    MouseDelta { dx: i32, dy: i32 },
    ButtonDown(u8), // 0 L, 1 R, 2 M, 3 Back(X1), 4 Forward(X2)
    ButtonUp(u8),
}

#[derive(Clone, Debug, Serialize, Deserialize, PartialEq)]
pub struct TimedEvent {
    pub t_ms: u64, // ms since the start of this segment
    pub ev: InputEvent,
}

#[derive(Clone, Copy, Debug, Serialize, Deserialize, PartialEq)]
pub enum PointKind {
    Home,
    Table(u8),
    Deposit,
    HomeReturn,
}

/// A grayscale picture, one byte per pixel, row-major.
#[derive(Clone, Debug, PartialEq)]
pub struct Gray {
    pub w: u32,
    pub h: u32,
    pub px: Vec<u8>,
}

impl Gray {
    pub fn from_image(img: &GrayImage) -> Gray {
        Gray { w: img.width(), h: img.height(), px: img.as_raw().clone() }
    }

    /// The picture as an image, or None when the pixel count does not match.
    pub fn to_image(&self) -> Option<GrayImage> {
        GrayImage::from_raw(self.w, self.h, self.px.clone())
    }
}

/// What the game looked like at a mark. `heading` is the compass strip at
/// full resolution; `view` is the upper half of the frame (sky, walls and
/// ceiling; the player character sits lower) scaled to a fixed size.
#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct Snapshot {
    /// Size of the game frame the snapshot was taken from. Replay must see
    /// the same size, or the pictures do not line up.
    pub frame_w: u32,
    pub frame_h: u32,
    pub heading: Gray,
    pub view: Gray,
}

/// Events recorded while travelling FROM the previous point TO `to`.
#[derive(Clone, Debug, Serialize, Deserialize, PartialEq)]
pub struct Segment {
    pub to: PointKind,
    pub events: Vec<TimedEvent>,
    /// ms from segment start to the mark press that arrived at `to`.
    /// Replay waits until this time before doing the arrival action, so
    /// idle time after the last recorded event is kept. Defaults to 0 for
    /// files written before this field existed.
    #[serde(default)]
    pub end_ms: u64,
    /// The view at the arrival mark. Missing in older configs, and when the
    /// game window could not be seen while recording. The HomeReturn leg
    /// carries the Home view taken at the Home mark.
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub snapshot: Option<Snapshot>,
}

#[derive(Clone, Debug, Default, Serialize, Deserialize, PartialEq)]
#[serde(default)]
pub struct Route {
    pub segments: Vec<Segment>,
}

/// Pictures are stored as base64 text of a PNG, so the config stays JSON.
#[derive(Serialize, Deserialize)]
struct GrayWire {
    w: u32,
    h: u32,
    png: String,
}

impl Serialize for Gray {
    fn serialize<S: serde::Serializer>(&self, s: S) -> Result<S::Ok, S::Error> {
        let img = self.to_image().ok_or_else(|| serde::ser::Error::custom("picture size does not match its pixels"))?;
        let mut png = std::io::Cursor::new(Vec::new());
        img.write_to(&mut png, ImageFormat::Png).map_err(serde::ser::Error::custom)?;
        GrayWire { w: self.w, h: self.h, png: base64_encode(&png.into_inner()) }.serialize(s)
    }
}

impl<'de> Deserialize<'de> for Gray {
    fn deserialize<D: serde::Deserializer<'de>>(d: D) -> Result<Self, D::Error> {
        let wire = GrayWire::deserialize(d)?;
        let bytes = base64_decode(&wire.png).map_err(serde::de::Error::custom)?;
        let img = image::load_from_memory_with_format(&bytes, ImageFormat::Png)
            .map_err(serde::de::Error::custom)?
            .to_luma8();
        if img.dimensions() != (wire.w, wire.h) {
            return Err(serde::de::Error::custom("picture size does not match its data"));
        }
        Ok(Gray::from_image(&img))
    }
}

const B64: &[u8; 64] = b"ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";

/// Standard base64 with padding.
pub fn base64_encode(data: &[u8]) -> String {
    let mut out = String::with_capacity(data.len().div_ceil(3) * 4);
    for chunk in data.chunks(3) {
        let b = [chunk[0], *chunk.get(1).unwrap_or(&0), *chunk.get(2).unwrap_or(&0)];
        let n = ((b[0] as u32) << 16) | ((b[1] as u32) << 8) | b[2] as u32;
        for i in 0..4 {
            if i <= chunk.len() {
                out.push(B64[((n >> (18 - 6 * i)) & 63) as usize] as char);
            } else {
                out.push('=');
            }
        }
    }
    out
}

/// Reads standard base64 with padding. Errors on anything else.
pub fn base64_decode(text: &str) -> Result<Vec<u8>, String> {
    let bytes = text.as_bytes();
    if bytes.len() % 4 != 0 {
        return Err("base64 length is not a multiple of 4".to_string());
    }
    let mut out = Vec::with_capacity(bytes.len() / 4 * 3);
    for quad in bytes.chunks(4) {
        let pad = quad.iter().rev().take_while(|&&c| c == b'=').count();
        if pad > 2 {
            return Err("bad base64 padding".to_string());
        }
        let mut n: u32 = 0;
        for (i, &c) in quad.iter().enumerate() {
            let v = if c == b'=' {
                if i < 4 - pad {
                    return Err("bad base64 padding".to_string());
                }
                0
            } else {
                B64.iter().position(|&x| x == c).ok_or_else(|| "bad base64 character".to_string())? as u32
            };
            n = (n << 6) | v;
        }
        out.push((n >> 16) as u8);
        if pad < 2 {
            out.push((n >> 8) as u8);
        }
        if pad < 1 {
            out.push(n as u8);
        }
    }
    Ok(out)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn base64_matches_the_standard_vectors() {
        for (raw, text) in [("", ""), ("f", "Zg=="), ("fo", "Zm8="), ("foo", "Zm9v"), ("foob", "Zm9vYg=="), ("fooba", "Zm9vYmE="), ("foobar", "Zm9vYmFy")] {
            assert_eq!(base64_encode(raw.as_bytes()), text);
            assert_eq!(base64_decode(text).unwrap(), raw.as_bytes());
        }
    }

    #[test]
    fn base64_rejects_damaged_text() {
        assert!(base64_decode("Zm9").is_err());
        assert!(base64_decode("Zm$v").is_err());
        assert!(base64_decode("Z===").is_err());
    }

    fn sample_snapshot() -> Snapshot {
        let heading = GrayImage::from_fn(12, 3, |x, y| image::Luma([(x * 20 + y) as u8]));
        let view = GrayImage::from_fn(4, 2, |x, y| image::Luma([(x * 60 + y * 9) as u8]));
        Snapshot { frame_w: 1920, frame_h: 1080, heading: Gray::from_image(&heading), view: Gray::from_image(&view) }
    }

    #[test]
    fn snapshot_round_trips_through_json() {
        let snap = sample_snapshot();
        let seg = Segment { to: PointKind::Table(1), events: vec![], end_ms: 5, snapshot: Some(snap.clone()) };
        let text = serde_json::to_string(&seg).unwrap();
        assert!(!text.contains("\"w\":12,\"h\":3,\"px\""), "pictures are stored as PNG text, not pixel arrays");
        let back: Segment = serde_json::from_str(&text).unwrap();
        assert_eq!(back.snapshot, Some(snap));
    }

    #[test]
    fn segments_without_a_snapshot_still_load() {
        let old = r#"{ "to": "Deposit", "events": [], "end_ms": 900 }"#;
        let seg: Segment = serde_json::from_str(old).unwrap();
        assert_eq!(seg.snapshot, None);
        assert_eq!(seg.end_ms, 900);
        let text = serde_json::to_string(&seg).unwrap();
        assert!(!text.contains("snapshot"), "no snapshot key is written when there is none");
    }

    #[test]
    fn picture_whose_size_does_not_match_its_data_is_rejected() {
        let snap = sample_snapshot();
        let text = serde_json::to_string(&snap).unwrap();
        let broken = text.replacen("\"w\":12", "\"w\":13", 1);
        assert!(serde_json::from_str::<Snapshot>(&broken).is_err());
    }
}
