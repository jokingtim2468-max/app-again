//! The detection kit: the BAG title picture, the two plant-bag pictures and the
//! grid settings the bag detector needs (see vision.rs).
//!
//! A signed-in app gets the kit from the server, in the login reply (`kit.data`).
//! It is kept in memory only and dropped on sign-out; it is never written to
//! disk. Without a kit the macro cannot start. Tests build the same kit from the
//! pictures in assets/ (`Kit::bundled`), and a test checks that the server
//! format in tests/fixtures/kit_v1.json carries those pictures byte for byte.
use base64::Engine;
use image::{GrayImage, RgbImage};
use serde::Deserialize;
use serde_json::Value;

use crate::vision::{self, Template};

/// Largest base64 picture accepted from the server, in characters.
const MAX_PICTURE_B64: usize = 512 * 1024;
/// Largest picture side accepted, in pixels.
const MAX_SIDE: u32 = 1024;
/// Most title scales searched. Bounds the work a bad kit can cause.
const MAX_SCALE_STEPS: f32 = 200.0;

/// The numbers the bag detector is tuned with. Scales are relative to the
/// title picture (1.0 is the size at the game's native 1920 x 1080).
#[derive(Clone, Copy, Debug, PartialEq, Deserialize)]
pub struct GridSettings {
    /// The title counts as found when its score reaches this.
    pub title_threshold: f32,
    pub scale_min: f32,
    pub scale_max: f32,
    pub scale_step: f32,
    /// Bag grid at scale 1.0.
    pub bag_cols: u8,
    pub bag_rows: u8,
    pub bag_pitch: f32,
    /// From the top-left corner of the title picture to the centre of cell (0, 0).
    pub title_to_cell0: (f32, f32),
}

impl GridSettings {
    /// Refuses values the detector cannot use (zero sizes, reversed ranges,
    /// or so many scales that a scan would never finish).
    pub fn check(&self) -> Result<(), String> {
        let finite = [self.title_threshold, self.scale_min, self.scale_max, self.scale_step, self.bag_pitch]
            .iter()
            .all(|v| v.is_finite())
            && self.title_to_cell0.0.is_finite()
            && self.title_to_cell0.1.is_finite();
        let ok = finite
            && self.title_threshold > 0.0
            && self.title_threshold <= 1.0
            && self.scale_min > 0.0
            && self.scale_max >= self.scale_min
            && self.scale_step >= 0.01
            && (self.scale_max - self.scale_min) / self.scale_step <= MAX_SCALE_STEPS
            && self.bag_cols > 0
            && self.bag_rows > 0
            && self.bag_pitch > 0.0;
        if ok {
            Ok(())
        } else {
            Err("the detection settings are out of range".to_string())
        }
    }
}

/// Everything the bag detector needs, for one signed-in session.
#[derive(Clone)]
pub struct Kit {
    /// The kit version the server sent (0 for the bundled test kit).
    pub version: u32,
    /// The BAG title picture, grayscale.
    pub title: GrayImage,
    /// The plant bag pictures (purple, then gold), as templates.
    pub plant_templates: Vec<Template>,
    pub grid: GridSettings,
}

impl Kit {
    /// Reads the `kit.data` object of a login reply. The pictures are base64
    /// PNGs under `bag_title`, `plant_bag_purple` and `plant_bag_gold`. The grid
    /// settings sit under `grid`; when there is no `grid` object, the same keys
    /// are read from `data` itself.
    pub fn from_json(version: u32, data: &Value) -> Result<Kit, String> {
        let title = picture(data, "bag_title")?;
        let purple = picture(data, "plant_bag_purple")?;
        let gold = picture(data, "plant_bag_gold")?;
        let grid_value = match data.get("grid") {
            Some(g) if g.is_object() => g,
            _ => data,
        };
        let grid: GridSettings = serde_json::from_value(grid_value.clone())
            .map_err(|e| format!("the detection settings are damaged ({e})"))?;
        grid.check()?;
        Ok(Kit {
            version,
            title: vision::to_gray(&title),
            plant_templates: vec![template(&purple), template(&gold)],
            grid,
        })
    }
}

impl PartialEq for Kit {
    fn eq(&self, other: &Kit) -> bool {
        self.version == other.version
            && self.grid == other.grid
            && self.title.as_raw() == other.title.as_raw()
            && self.plant_templates == other.plant_templates
    }
}

/// Only the shape is printed: the pictures are never written to a log.
impl std::fmt::Debug for Kit {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        write!(f, "Kit(version {}, {} plant pictures, grid {:?})", self.version, self.plant_templates.len(), self.grid)
    }
}

fn template(img: &RgbImage) -> Template {
    Template { w: img.width(), h: img.height(), gray: img.pixels().map(|p| vision::luma(p.0)).collect() }
}

/// Decodes one base64 PNG from the kit, checking its size first.
fn picture(data: &Value, key: &str) -> Result<RgbImage, String> {
    let text = data
        .get(key)
        .and_then(Value::as_str)
        .ok_or_else(|| format!("the detection kit has no {key}"))?;
    if text.len() > MAX_PICTURE_B64 {
        return Err(format!("the detection kit picture {key} is too large"));
    }
    let clean: String = text.chars().filter(|c| !c.is_whitespace()).collect();
    let bytes = base64::engine::general_purpose::STANDARD
        .decode(&clean)
        .or_else(|_| base64::engine::general_purpose::URL_SAFE.decode(&clean))
        .map_err(|_| format!("the detection kit picture {key} is not base64"))?;
    decode_png(&bytes).map_err(|e| format!("the detection kit picture {key} {e}"))
}

/// Decodes a PNG to RGB, refusing sizes no bag picture can have.
pub fn decode_png(bytes: &[u8]) -> Result<RgbImage, String> {
    let img = image::load_from_memory_with_format(bytes, image::ImageFormat::Png)
        .map_err(|e| format!("is not a readable PNG ({e})"))?;
    if img.width() == 0 || img.height() == 0 || img.width() > MAX_SIDE || img.height() > MAX_SIDE {
        return Err("has an unusable size".to_string());
    }
    Ok(img.to_rgb8())
}

#[cfg(test)]
pub const BUNDLED_TITLE_PNG: &[u8] = include_bytes!("../assets/bag_title.png");
#[cfg(test)]
pub const BUNDLED_PURPLE_PNG: &[u8] = include_bytes!("../assets/plant_bag_purple.png");
#[cfg(test)]
pub const BUNDLED_GOLD_PNG: &[u8] = include_bytes!("../assets/plant_bag_gold.png");

/// The grid settings the bundled pictures were measured with.
#[cfg(test)]
pub const BUNDLED_GRID: GridSettings = GridSettings {
    title_threshold: 0.85,
    scale_min: 0.6,
    scale_max: 1.6,
    scale_step: 0.05,
    bag_cols: 6,
    bag_rows: 9,
    bag_pitch: 76.0,
    title_to_cell0: (42.0, 77.0),
};

#[cfg(test)]
impl Kit {
    /// The kit built from the pictures in assets/. Tests only.
    pub fn bundled() -> Kit {
        Kit {
            version: 0,
            title: vision::to_gray(&decode_png(BUNDLED_TITLE_PNG).expect("bundled title decodes")),
            plant_templates: vec![
                template(&decode_png(BUNDLED_PURPLE_PNG).expect("bundled purple decodes")),
                template(&decode_png(BUNDLED_GOLD_PNG).expect("bundled gold decodes")),
            ],
            grid: BUNDLED_GRID,
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use base64::engine::general_purpose::STANDARD;

    const FIXTURE: &str = include_str!("../tests/fixtures/kit_v1.json");

    fn fixture_data() -> Value {
        let doc: Value = serde_json::from_str(FIXTURE).expect("kit fixture is JSON");
        assert_eq!(doc["kit"]["version"], 1);
        doc["kit"]["data"].clone()
    }

    #[test]
    fn kit_json_matches_the_bundled_pictures_byte_for_byte() {
        let data = fixture_data();
        for (key, bytes) in [
            ("bag_title", BUNDLED_TITLE_PNG),
            ("plant_bag_purple", BUNDLED_PURPLE_PNG),
            ("plant_bag_gold", BUNDLED_GOLD_PNG),
        ] {
            let sent = STANDARD.decode(data[key].as_str().expect("string")).expect("base64");
            assert_eq!(sent, bytes, "{key} differs from assets/");
        }
    }

    #[test]
    fn kit_json_parses_into_the_same_kit_as_the_bundled_one() {
        let kit = Kit::from_json(1, &fixture_data()).expect("kit parses");
        let bundled = Kit::bundled();
        assert_eq!(kit.version, 1);
        assert_eq!(kit.grid, bundled.grid);
        assert_eq!(kit.title.as_raw(), bundled.title.as_raw());
        assert_eq!(kit.plant_templates, bundled.plant_templates);
    }

    #[test]
    fn kit_with_a_missing_or_broken_picture_is_refused() {
        let mut data = fixture_data();
        data.as_object_mut().unwrap().remove("plant_bag_gold");
        assert!(Kit::from_json(1, &data).unwrap_err().contains("plant_bag_gold"));

        let mut data = fixture_data();
        data["bag_title"] = Value::String("bm90IGEgcG5n".to_string());
        assert!(Kit::from_json(1, &data).unwrap_err().contains("not a readable PNG"));
    }

    #[test]
    fn kit_grid_out_of_range_is_refused() {
        let mut data = fixture_data();
        data["grid"]["bag_cols"] = Value::from(0);
        assert!(Kit::from_json(1, &data).is_err());
        let mut data = fixture_data();
        data["grid"]["scale_step"] = Value::from(0.0001);
        assert!(Kit::from_json(1, &data).is_err(), "too many scales to search");
    }

    #[test]
    fn grid_may_sit_at_the_top_level_of_data() {
        let mut data = fixture_data();
        let grid = data["grid"].clone();
        data.as_object_mut().unwrap().remove("grid");
        for (k, v) in grid.as_object().unwrap() {
            data[k] = v.clone();
        }
        assert_eq!(Kit::from_json(1, &data).unwrap().grid, BUNDLED_GRID);
    }
}
