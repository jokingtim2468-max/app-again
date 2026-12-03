//! The detection kit: the BAG title picture, the plant-bag pictures, the
//! rarities (name, picture and value of each bag kind) and the grid settings
//! the bag detector needs (see vision.rs).
//!
//! A signed-in app gets the kit from the server, in the login reply (`kit.data`).
//! It is kept in memory only and dropped on sign-out; it is never written to
//! disk. Without a kit the macro cannot start. Tests build the same kit from the
//! pictures in assets/ (`Kit::bundled`), and checks that the server formats in
//! tests/fixtures/kit_v1.json and kit_v2.json carry those pictures byte for byte.
//!
//! Version 1 kits have the purple and gold pictures and no `rarities` key.
//! Version 2 kits add `plant_bag_green` (the Normal bag) and `rarities`. Both
//! load: a missing `rarities` key means the built-in rarities, for the pictures
//! the kit has.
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
/// Most rarities a kit may list.
const MAX_RARITIES: usize = 12;

/// The plant-bag pictures in template order (the index a `Rarity` refers to).
/// Purple and gold are in every kit; green is in version 2 kits.
const PLANT_KEYS: [&str; 3] = ["plant_bag_purple", "plant_bag_gold", "plant_bag_green"];

/// The rarities the game has, used when the kit does not list them: name, the
/// plant picture that shows it, the value of one bag, and the background behind
/// that bag (mean colour of the cell's left edge, measured on
/// tests/fixtures/bags_by_rarity.png). The background is what tells rarities
/// apart: the bag art is the same for all three.
const DEFAULT_RARITIES: [(&str, &str, u64, [u8; 3]); 3] = [
    ("Legendary", "plant_bag_gold", 8000, [114, 96, 34]),
    ("Epic", "plant_bag_purple", 6000, [73, 48, 81]),
    ("Normal", "plant_bag_green", 4000, [41, 59, 39]),
];

/// One kind of plant bag: its name, the template that shows it (an index into
/// `Kit::plant_templates`), what one bag is worth, and the background colour
/// behind it. `background` is None for a kit rarity whose picture has no
/// built-in background; such a rarity is told apart by its template alone.
#[derive(Clone, Debug, PartialEq)]
pub struct Rarity {
    pub name: String,
    pub template: usize,
    pub value: u64,
    pub background: Option<[u8; 3]>,
}

/// The built-in rarities whose picture the kit has, in the order of DEFAULT_RARITIES.
fn default_rarities(keys: &[&str]) -> Vec<Rarity> {
    DEFAULT_RARITIES
        .iter()
        .filter_map(|&(name, key, value, bg)| {
            let template = keys.iter().position(|&k| k == key)?;
            Some(Rarity { name: name.to_string(), template, value, background: Some(bg) })
        })
        .collect()
}

/// The built-in background for a plant picture key, if it has one.
fn default_background(key: &str) -> Option<[u8; 3]> {
    DEFAULT_RARITIES.iter().find(|r| r.1 == key).map(|r| r.3)
}

/// Reads the `rarities` list of a kit. Each entry is `{name, template, value}`,
/// where `template` is a plant picture key the kit has. Without the list, the
/// built-in rarities are used.
fn rarities_from(data: &Value, keys: &[&str]) -> Result<Vec<Rarity>, String> {
    let Some(list) = data.get("rarities").filter(|v| !v.is_null()) else {
        return Ok(default_rarities(keys));
    };
    let items = list.as_array().ok_or_else(|| "the detection kit rarities are damaged".to_string())?;
    if items.is_empty() || items.len() > MAX_RARITIES {
        return Err("the detection kit rarities are out of range".to_string());
    }
    items
        .iter()
        .map(|item| {
            let name = item.get("name").and_then(Value::as_str).map(str::trim).unwrap_or("");
            let key = item.get("template").and_then(Value::as_str).unwrap_or("");
            let value = item.get("value").and_then(Value::as_u64);
            let (Some(value), false) = (value, name.is_empty() || name.chars().count() > 32) else {
                return Err("the detection kit rarities are damaged".to_string());
            };
            let template = keys
                .iter()
                .position(|&k| k == key)
                .ok_or_else(|| format!("the detection kit rarity {name} needs {key}, which the kit does not have"))?;
            Ok(Rarity { name: name.to_string(), template, value, background: default_background(key) })
        })
        .collect()
}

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
    /// The plant bag pictures as templates, in `PLANT_KEYS` order: purple, gold,
    /// then green when the kit has it.
    pub plant_templates: Vec<Template>,
    /// The rarities, each naming a template (see `Rarity`).
    pub rarities: Vec<Rarity>,
    pub grid: GridSettings,
}

impl Kit {
    /// Reads the `kit.data` object of a login reply. The pictures are base64
    /// PNGs under `bag_title`, `plant_bag_purple` and `plant_bag_gold`, and
    /// optionally `plant_bag_green`. `rarities` is optional (see the module
    /// notes). The grid settings sit under `grid`; when there is no `grid`
    /// object, the same keys are read from `data` itself.
    pub fn from_json(version: u32, data: &Value) -> Result<Kit, String> {
        let title = picture(data, "bag_title")?;
        let mut plants = vec![
            (PLANT_KEYS[0], picture(data, PLANT_KEYS[0])?),
            (PLANT_KEYS[1], picture(data, PLANT_KEYS[1])?),
        ];
        if let Some(green) = optional_picture(data, PLANT_KEYS[2])? {
            plants.push((PLANT_KEYS[2], green));
        }
        let keys: Vec<&str> = plants.iter().map(|p| p.0).collect();
        let rarities = rarities_from(data, &keys)?;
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
            plant_templates: plants.iter().map(|(_, img)| template(img)).collect(),
            rarities,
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
            && self.rarities == other.rarities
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

/// A picture that may be left out (the green bag is version 2 only). Absent is
/// None; present but broken is an error.
fn optional_picture(data: &Value, key: &str) -> Result<Option<RgbImage>, String> {
    if data.get(key).is_none() {
        return Ok(None);
    }
    picture(data, key).map(Some)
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
#[cfg(test)]
pub const BUNDLED_GREEN_PNG: &[u8] = include_bytes!("../assets/plant_bag_green.png");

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
                template(&decode_png(BUNDLED_GREEN_PNG).expect("bundled green decodes")),
            ],
            rarities: default_rarities(&PLANT_KEYS),
            grid: BUNDLED_GRID,
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use base64::engine::general_purpose::STANDARD;

    const FIXTURE_V1: &str = include_str!("../tests/fixtures/kit_v1.json");
    const FIXTURE_V2: &str = include_str!("../tests/fixtures/kit_v2.json");

    /// The `kit.data` object of a fixture, after checking its version.
    fn fixture_data(text: &str, version: u64) -> Value {
        let doc: Value = serde_json::from_str(text).expect("kit fixture is JSON");
        assert_eq!(doc["kit"]["version"], version);
        doc["kit"]["data"].clone()
    }

    #[test]
    fn kit_json_matches_the_bundled_pictures_byte_for_byte() {
        let data = fixture_data(FIXTURE_V1, 1);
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
    fn kit_v2_json_matches_the_bundled_pictures_byte_for_byte() {
        let data = fixture_data(FIXTURE_V2, 2);
        for (key, bytes) in [
            ("bag_title", BUNDLED_TITLE_PNG),
            ("plant_bag_purple", BUNDLED_PURPLE_PNG),
            ("plant_bag_gold", BUNDLED_GOLD_PNG),
            ("plant_bag_green", BUNDLED_GREEN_PNG),
        ] {
            let sent = STANDARD.decode(data[key].as_str().expect("string")).expect("base64");
            assert_eq!(sent, bytes, "{key} differs from assets/");
        }
    }

    #[test]
    fn kit_v1_parses_with_the_built_in_rarities_for_its_pictures() {
        // No green picture and no rarities list: Legendary and Epic, at the default values.
        let kit = Kit::from_json(1, &fixture_data(FIXTURE_V1, 1)).expect("v1 kit parses");
        let bundled = Kit::bundled();
        assert_eq!(kit.version, 1);
        assert_eq!(kit.grid, bundled.grid);
        assert_eq!(kit.title.as_raw(), bundled.title.as_raw());
        assert_eq!(kit.plant_templates, bundled.plant_templates[..2]);
        assert_eq!(
            kit.rarities,
            vec![
                Rarity { name: "Legendary".into(), template: 1, value: 8000, background: Some([114, 96, 34]) },
                Rarity { name: "Epic".into(), template: 0, value: 6000, background: Some([73, 48, 81]) },
            ]
        );
    }

    #[test]
    fn kit_v2_parses_into_the_same_kit_as_the_bundled_one() {
        let kit = Kit::from_json(2, &fixture_data(FIXTURE_V2, 2)).expect("v2 kit parses");
        let bundled = Kit::bundled();
        assert_eq!(kit.version, 2);
        assert_eq!(kit.grid, bundled.grid);
        assert_eq!(kit.title.as_raw(), bundled.title.as_raw());
        assert_eq!(kit.plant_templates, bundled.plant_templates);
        assert_eq!(kit.rarities, bundled.rarities);
        let values: Vec<(&str, u64)> = kit.rarities.iter().map(|r| (r.name.as_str(), r.value)).collect();
        assert_eq!(values, vec![("Legendary", 8000), ("Epic", 6000), ("Normal", 4000)]);
    }

    #[test]
    fn kit_rarities_name_their_picture_and_a_missing_one_is_refused() {
        let mut data = fixture_data(FIXTURE_V2, 2);
        data["rarities"][2]["template"] = Value::from("plant_bag_teal");
        assert!(Kit::from_json(2, &data).unwrap_err().contains("plant_bag_teal"));

        // Green listed as a rarity, but the kit has no green picture.
        let mut data = fixture_data(FIXTURE_V2, 2);
        data.as_object_mut().unwrap().remove("plant_bag_green");
        assert!(Kit::from_json(2, &data).unwrap_err().contains("plant_bag_green"));

        let mut data = fixture_data(FIXTURE_V2, 2);
        data["rarities"][0]["value"] = Value::from(-5);
        assert!(Kit::from_json(2, &data).is_err(), "a negative value is damaged");
    }

    #[test]
    fn a_kit_may_change_the_values() {
        let mut data = fixture_data(FIXTURE_V2, 2);
        data["rarities"][0]["value"] = Value::from(9000);
        let kit = Kit::from_json(2, &data).unwrap();
        assert_eq!(kit.rarities[0].value, 9000);
        assert_eq!(kit.rarities[0].template, 1, "Legendary is the gold picture");
    }

    #[test]
    fn kit_with_a_missing_or_broken_picture_is_refused() {
        let mut data = fixture_data(FIXTURE_V1, 1);
        data.as_object_mut().unwrap().remove("plant_bag_gold");
        assert!(Kit::from_json(1, &data).unwrap_err().contains("plant_bag_gold"));

        let mut data = fixture_data(FIXTURE_V1, 1);
        data["bag_title"] = Value::String("bm90IGEgcG5n".to_string());
        assert!(Kit::from_json(1, &data).unwrap_err().contains("not a readable PNG"));
    }

    #[test]
    fn kit_grid_out_of_range_is_refused() {
        let mut data = fixture_data(FIXTURE_V1, 1);
        data["grid"]["bag_cols"] = Value::from(0);
        assert!(Kit::from_json(1, &data).is_err());
        let mut data = fixture_data(FIXTURE_V1, 1);
        data["grid"]["scale_step"] = Value::from(0.0001);
        assert!(Kit::from_json(1, &data).is_err(), "too many scales to search");
    }

    #[test]
    fn grid_may_sit_at_the_top_level_of_data() {
        let mut data = fixture_data(FIXTURE_V1, 1);
        let grid = data["grid"].clone();
        data.as_object_mut().unwrap().remove("grid");
        for (k, v) in grid.as_object().unwrap() {
            data[k] = v.clone();
        }
        assert_eq!(Kit::from_json(1, &data).unwrap().grid, BUNDLED_GRID);
    }
}
