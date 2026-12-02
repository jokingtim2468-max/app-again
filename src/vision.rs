//! Bag scan: finds harvested plant bags in a grid of inventory cells.
//! Everything here is a pure function over pixels. Screen capture lives in
//! `capture.rs`, so these functions run the same on every system and in tests.
//!
//! Each cell is judged by its centre 50%: a square a quarter of the pitch
//! either side of the cell centre. That keeps the price text (top-left) and
//! the stack count (bottom-right) out of the comparison. The patch is turned
//! to grayscale and normalised to zero mean and unit spread, so the rarity
//! tint of the cell background changes little. It is then compared with each
//! taught template by normalised cross-correlation (NCC). A cell is a plant
//! bag when its best score reaches the threshold.
use image::RgbImage;
use serde::{Deserialize, Serialize};

/// Most templates a config can hold (one per rarity, in practice).
pub const MAX_TEMPLATES: usize = 4;
/// Half the patch size as a fraction of the cell pitch. 0.21 is the centre 42%.
/// Kept small enough that the green price text (top-left, ends ~19% down the
/// cell) and the white stack count (bottom-right, starts ~70% across/down,
/// "10" is the widest) never fall inside the patch, so neither changes a match.
pub const PATCH_HALF_FRACTION: f32 = 0.21;
/// A patch whose spread (standard deviation, gray levels 0..255) is below this
/// is flat, like an empty cell, and never matches.
pub const MIN_SPREAD: f32 = 2.0;
/// Default match threshold for the NCC score.
pub const DEFAULT_THRESHOLD: f32 = 0.6;

/// Where the inventory cells are on screen. `left`/`top` are the centre of
/// the top-left cell; cell (col, row) is centred at left + col * pitch_x and
/// top + row * pitch_y.
#[derive(Clone, Copy, Debug, PartialEq, Serialize, Deserialize)]
#[serde(default)]
pub struct Grid {
    pub left: i32,
    pub top: i32,
    pub pitch_x: f32,
    pub pitch_y: f32,
    pub cols: u8,
    pub rows: u8,
}

impl Default for Grid {
    fn default() -> Self {
        Self { left: 0, top: 0, pitch_x: 76.0, pitch_y: 76.0, cols: 6, rows: 9 }
    }
}

impl Grid {
    /// Builds the grid from the centres of the top-left and bottom-right cells.
    pub fn from_corners(tl: (i32, i32), br: (i32, i32), cols: u8, rows: u8) -> Result<Grid, String> {
        if cols < 2 || rows < 2 {
            return Err("The bag grid needs at least 2 columns and 2 rows.".to_string());
        }
        if br.0 <= tl.0 || br.1 <= tl.1 {
            return Err("The bottom-right cell must be to the right of and below the top-left cell. Try again.".to_string());
        }
        Ok(Grid {
            left: tl.0,
            top: tl.1,
            pitch_x: (br.0 - tl.0) as f32 / (cols - 1) as f32,
            pitch_y: (br.1 - tl.1) as f32 / (rows - 1) as f32,
            cols,
            rows,
        })
    }

    /// Screen centre of one cell.
    pub fn centre(&self, col: u8, row: u8) -> (i32, i32) {
        (
            self.left + (col as f32 * self.pitch_x).round() as i32,
            self.top + (row as f32 * self.pitch_y).round() as i32,
        )
    }

    /// The screen rectangle (x, y, w, h) that covers every cell.
    pub fn bounds(&self) -> (i32, i32, u32, u32) {
        let x = (self.left as f32 - self.pitch_x / 2.0).floor() as i32;
        let y = (self.top as f32 - self.pitch_y / 2.0).floor() as i32;
        let w = ((self.cols.max(1) - 1) as f32 * self.pitch_x + self.pitch_x).ceil().max(1.0) as u32;
        let h = ((self.rows.max(1) - 1) as f32 * self.pitch_y + self.pitch_y).ceil().max(1.0) as u32;
        (x, y, w, h)
    }

    /// The cell whose centre is nearest (x, y), if (x, y) is inside the grid.
    pub fn cell_at(&self, x: i32, y: i32) -> Option<(u8, u8)> {
        if self.pitch_x <= 0.0 || self.pitch_y <= 0.0 || self.cols == 0 || self.rows == 0 {
            return None;
        }
        let col = ((x - self.left) as f32 / self.pitch_x).round();
        let row = ((y - self.top) as f32 / self.pitch_y).round();
        if col < 0.0 || row < 0.0 || col >= self.cols as f32 || row >= self.rows as f32 {
            return None;
        }
        Some((col as u8, row as u8))
    }
}

/// A taught patch: grayscale pixels, row-major, one byte each.
#[derive(Clone, Debug, Default, PartialEq, Serialize, Deserialize)]
#[serde(default)]
pub struct Template {
    pub w: u32,
    pub h: u32,
    pub gray: Vec<u8>,
}

impl Template {
    /// False for a template that is empty or whose pixel count does not match its size.
    pub fn is_valid(&self) -> bool {
        self.w > 0 && self.h > 0 && self.gray.len() == (self.w as usize) * (self.h as usize)
    }
}

/// Grayscale of the centre patch of one cell, at its natural size. `origin`
/// is the screen position of the image's top-left pixel. None when the patch
/// is not fully inside the image.
pub fn cell_patch(img: &RgbImage, origin: (i32, i32), grid: &Grid, col: u8, row: u8) -> Option<Template> {
    let (cx, cy) = grid.centre(col, row);
    let hw = (grid.pitch_x * PATCH_HALF_FRACTION).round() as i32;
    let hh = (grid.pitch_y * PATCH_HALF_FRACTION).round() as i32;
    if hw < 1 || hh < 1 {
        return None;
    }
    let x0 = cx - hw - origin.0;
    let y0 = cy - hh - origin.1;
    let (w, h) = (2 * hw, 2 * hh);
    if x0 < 0 || y0 < 0 || x0 + w > img.width() as i32 || y0 + h > img.height() as i32 {
        return None;
    }
    let mut gray = Vec::with_capacity((w * h) as usize);
    for y in 0..h {
        for x in 0..w {
            let p = img.get_pixel((x0 + x) as u32, (y0 + y) as u32).0;
            let v = 0.299 * p[0] as f32 + 0.587 * p[1] as f32 + 0.114 * p[2] as f32;
            gray.push(v.round().clamp(0.0, 255.0) as u8);
        }
    }
    Some(Template { w: w as u32, h: h as u32, gray })
}

/// Nearest-neighbour resample of a template to (w, h), as f32 values.
fn resample(t: &Template, w: u32, h: u32) -> Vec<f32> {
    let mut out = Vec::with_capacity((w * h) as usize);
    for y in 0..h {
        let sy = (((y as f32 + 0.5) * t.h as f32 / h as f32) as u32).min(t.h - 1);
        for x in 0..w {
            let sx = (((x as f32 + 0.5) * t.w as f32 / w as f32) as u32).min(t.w - 1);
            out.push(t.gray[(sy * t.w + sx) as usize] as f32);
        }
    }
    out
}

/// Zero mean, unit spread. None for a flat patch, where correlation is undefined.
fn normalise(values: &[f32]) -> Option<Vec<f32>> {
    if values.is_empty() {
        return None;
    }
    let n = values.len() as f32;
    let mean = values.iter().sum::<f32>() / n;
    let var = values.iter().map(|v| (v - mean) * (v - mean)).sum::<f32>() / n;
    let spread = var.sqrt();
    if spread < MIN_SPREAD {
        return None;
    }
    Some(values.iter().map(|v| (v - mean) / spread).collect())
}

/// Normalised cross-correlation of a cell patch with a template, in -1..=1.
/// None when either side is flat or the template is invalid.
pub fn correlation(patch: &Template, template: &Template) -> Option<f32> {
    if !template.is_valid() || !patch.is_valid() {
        return None;
    }
    let a = normalise(&resample(patch, template.w, template.h))?;
    let b = normalise(&template.gray.iter().map(|&v| v as f32).collect::<Vec<f32>>())?;
    let sum: f32 = a.iter().zip(b.iter()).map(|(x, y)| x * y).sum();
    Some(sum / a.len() as f32)
}

/// Best score of every cell, row-major, as (col, row, score). A cell whose
/// patch cannot be read, or is flat, scores 0.
pub fn cell_scores(img: &RgbImage, origin: (i32, i32), grid: &Grid, templates: &[Template]) -> Vec<(u8, u8, f32)> {
    let mut out = Vec::with_capacity(grid.cols as usize * grid.rows as usize);
    for row in 0..grid.rows {
        for col in 0..grid.cols {
            let best = cell_patch(img, origin, grid, col, row)
                .map(|patch| {
                    templates
                        .iter()
                        .filter_map(|t| correlation(&patch, t))
                        .fold(0.0_f32, f32::max)
                })
                .unwrap_or(0.0);
            out.push((col, row, best));
        }
    }
    out
}

/// Screen centres of the cells that hold a plant bag, row-major.
pub fn plant_cells(img: &RgbImage, origin: (i32, i32), grid: &Grid, templates: &[Template], threshold: f32) -> Vec<(i32, i32)> {
    cell_scores(img, origin, grid, templates)
        .into_iter()
        .filter(|&(_, _, score)| score >= threshold)
        .map(|(col, row, _)| grid.centre(col, row))
        .collect()
}

/// Teaches a template from one cell of the image (the centre patch).
pub fn template_from_cell(img: &RgbImage, origin: (i32, i32), grid: &Grid, col: u8, row: u8) -> Option<Template> {
    cell_patch(img, origin, grid, col, row)
}

#[cfg(test)]
pub fn test_fixture() -> RgbImage {
    image::load_from_memory_with_format(include_bytes!("../tests/fixtures/safe_and_bag.png"), image::ImageFormat::Png)
        .expect("fixture decodes")
        .to_rgb8()
}

#[cfg(test)]
mod tests {
    use super::*;

    /// Safe grid, measured from tests/fixtures/safe_and_bag.png: cell 0 spans
    /// x 30..104, y 78..152; pitch 76 px; 6 columns, 9 rows.
    fn safe_grid() -> Grid {
        Grid { left: 67, top: 115, pitch_x: 76.0, pitch_y: 76.0, cols: 6, rows: 9 }
    }

    /// Bag grid, measured the same way: cell 0 spans x 537..611, y 78..152.
    fn bag_grid() -> Grid {
        Grid { left: 574, top: 115, pitch_x: 76.0, pitch_y: 76.0, cols: 6, rows: 9 }
    }

    /// The eight plant bags in the fixture's safe: row 0 cols 0-5, row 1 cols 0-1.
    fn safe_bag_centres() -> Vec<(i32, i32)> {
        let g = safe_grid();
        let mut v: Vec<(i32, i32)> = (0..6).map(|c| g.centre(c, 0)).collect();
        v.extend((0..2).map(|c| g.centre(c, 1)));
        v
    }

    fn cells_on(grid: &Grid, img: &RgbImage, origin: (i32, i32), templates: &[Template]) -> Vec<(i32, i32)> {
        plant_cells(img, origin, grid, templates, DEFAULT_THRESHOLD)
    }

    fn lowest_of(scores: &[(u8, u8, f32)], cells: &[(i32, i32)], grid: &Grid) -> f32 {
        scores
            .iter()
            .filter(|(c, r, _)| cells.contains(&grid.centre(*c, *r)))
            .map(|&(_, _, s)| s)
            .fold(f32::MAX, f32::min)
    }

    fn highest_of(scores: &[(u8, u8, f32)], cells: &[(i32, i32)], grid: &Grid) -> f32 {
        scores
            .iter()
            .filter(|(c, r, _)| !cells.contains(&grid.centre(*c, *r)))
            .map(|&(_, _, s)| s)
            .fold(f32::MIN, f32::max)
    }

    #[test]
    fn ncc_of_identical_patch_is_one_and_inverse_is_minus_one() {
        let t = Template { w: 4, h: 4, gray: (0..16).map(|i| (i * 13) as u8).collect() };
        let inv = Template { w: 4, h: 4, gray: t.gray.iter().map(|v| 255 - v).collect() };
        assert!((correlation(&t, &t).unwrap() - 1.0).abs() < 1e-5);
        assert!((correlation(&inv, &t).unwrap() + 1.0).abs() < 1e-5);
    }

    #[test]
    fn brightness_and_contrast_do_not_change_the_score() {
        let t = Template { w: 4, h: 4, gray: (0..16).map(|i| (i * 9) as u8).collect() };
        // A tint: same shape, lifted and stretched.
        let tinted = Template { w: 4, h: 4, gray: t.gray.iter().map(|v| (*v / 2) + 90).collect() };
        assert!((correlation(&tinted, &t).unwrap() - 1.0).abs() < 1e-4);
    }

    #[test]
    fn flat_patch_has_no_correlation() {
        let flat = Template { w: 4, h: 4, gray: vec![50; 16] };
        let t = Template { w: 4, h: 4, gray: (0..16).map(|i| (i * 9) as u8).collect() };
        assert_eq!(correlation(&flat, &t), None);
        assert_eq!(correlation(&t, &flat), None);
    }

    #[test]
    fn invalid_template_never_matches() {
        let bad = Template { w: 4, h: 4, gray: vec![1, 2, 3] };
        let good = Template { w: 2, h: 2, gray: vec![0, 255, 255, 0] };
        assert!(!bad.is_valid());
        assert_eq!(correlation(&good, &bad), None);
    }

    #[test]
    fn resample_keeps_shape_and_picks_nearest_pixel() {
        let t = Template { w: 2, h: 2, gray: vec![0, 100, 200, 255] };
        assert_eq!(resample(&t, 2, 2), vec![0.0, 100.0, 200.0, 255.0]);
        assert_eq!(resample(&t, 4, 4)[0], 0.0);
        assert_eq!(resample(&t, 4, 4)[15], 255.0);
    }

    #[test]
    fn grid_centres_and_cell_lookup() {
        let g = Grid::from_corners((100, 200), (100 + 5 * 76, 200 + 8 * 76), 6, 9).unwrap();
        assert_eq!(g.pitch_x, 76.0);
        assert_eq!(g.pitch_y, 76.0);
        assert_eq!(g.centre(0, 0), (100, 200));
        assert_eq!(g.centre(5, 8), (480, 808));
        assert_eq!(g.cell_at(100 + 76 + 3, 200 + 2 * 76 - 4), Some((1, 2)));
        assert_eq!(g.cell_at(50, 200), None, "left of the grid");
        assert_eq!(g.cell_at(100, 200 + 9 * 76), None, "below the grid");
    }

    #[test]
    fn grid_bounds_cover_every_cell() {
        let g = safe_grid();
        let (x, y, w, h) = g.bounds();
        let (last_x, last_y) = g.centre(5, 8);
        assert!(x <= g.left && y <= g.top);
        assert!(x + w as i32 > last_x + 30 && y + h as i32 > last_y + 30);
    }

    #[test]
    fn from_corners_rejects_bad_input() {
        assert!(Grid::from_corners((10, 10), (100, 100), 1, 9).is_err());
        assert!(Grid::from_corners((100, 100), (10, 10), 6, 9).is_err());
    }

    #[test]
    fn fixture_is_the_expected_size() {
        let img = test_fixture();
        assert_eq!(img.dimensions(), (1009, 768));
    }

    /// Overwrite a cell-relative rectangle (x0..x1, y0..y1) with a colour.
    fn paint(img: &mut RgbImage, cell_tl: (u32, u32), x: std::ops::Range<u32>, y: std::ops::Range<u32>, c: [u8; 3]) {
        for yy in y {
            for xx in x.clone() {
                img.put_pixel(cell_tl.0 + xx, cell_tl.1 + yy, image::Rgb(c));
            }
        }
    }

    /// Draw a fake white stack count for `n` (1..=10) in the bottom-right corner,
    /// as wide as the real "10" (cell-relative x 52..72, y 54..72).
    fn draw_count(img: &mut RgbImage, cell_tl: (u32, u32), n: u32) {
        paint(img, cell_tl, 52..72, 54..72, [120, 70, 150]); // clear old digits to purple
        let digits = if n >= 10 { 2 } else { 1 };
        for d in 0..digits {
            let x0 = 72 - 9 * (digits - d);
            // Bar pattern varies with n so every count looks different.
            for k in 0..((n + d) % 4 + 1) {
                paint(img, cell_tl, (x0 + 2 * k)..(x0 + 2 * k + 1), 55..71, [235, 235, 235]);
            }
            paint(img, cell_tl, x0..(x0 + 7), (55 + n % 5)..(57 + n % 5), [235, 235, 235]);
        }
    }

    #[test]
    fn match_ignores_price_text_and_stack_count_1_to_10() {
        let clean = test_fixture();
        let g = safe_grid();
        let t = template_from_cell(&clean, (0, 0), &g, 0, 0).unwrap();
        // Safe cell (1,0) top-left corner in the fixture.
        let tl = (30 + 76, 78);
        let base = correlation(&cell_patch(&clean, (0, 0), &g, 1, 0).unwrap(), &t).unwrap();
        assert!(base >= 0.9, "baseline {base}");

        // No price: paint the whole price band with the cell background.
        let mut img = clean.clone();
        paint(&mut img, tl, 0..74, 0..17, [96, 60, 120]);
        let no_price = correlation(&cell_patch(&img, (0, 0), &g, 1, 0).unwrap(), &t).unwrap();
        assert!((no_price - base).abs() < 1e-6, "price changed score: {base} -> {no_price}");

        for n in 1..=10 {
            for with_price in [true, false] {
                let mut img = clean.clone();
                if !with_price {
                    paint(&mut img, tl, 0..74, 0..17, [96, 60, 120]);
                }
                draw_count(&mut img, tl, n);
                let s = correlation(&cell_patch(&img, (0, 0), &g, 1, 0).unwrap(), &t).unwrap();
                assert!((s - base).abs() < 1e-6, "count {n} (price {with_price}) changed score: {base} -> {s}");
                let found = plant_cells(&img, (0, 0), &g, std::slice::from_ref(&t), DEFAULT_THRESHOLD);
                assert!(found.contains(&g.centre(1, 0)), "count {n} (price {with_price}) not matched");
            }
        }
    }

    #[test]
    fn template_taught_without_price_matches_bags_with_prices() {
        let mut img = test_fixture();
        let g = safe_grid();
        paint(&mut img, (30, 78), 0..74, 0..17, [96, 60, 120]);
        draw_count(&mut img, (30, 78), 1);
        let t = template_from_cell(&img, (0, 0), &g, 0, 0).unwrap();
        let clean = test_fixture();
        assert_eq!(cells_on(&g, &clean, (0, 0), std::slice::from_ref(&t)), safe_bag_centres());
    }

    #[test]
    fn safe_template_finds_exactly_the_eight_bags() {
        let img = test_fixture();
        let g = safe_grid();
        let t = template_from_cell(&img, (0, 0), &g, 0, 0).expect("cell 0,0 in image");
        let found = cells_on(&g, &img, (0, 0), std::slice::from_ref(&t));
        assert_eq!(found, safe_bag_centres(), "scores: {:?}", cell_scores(&img, (0, 0), &g, &[t]));
    }

    #[test]
    fn bag_grid_has_no_plant_bags_and_no_false_positives() {
        let img = test_fixture();
        let t = template_from_cell(&img, (0, 0), &safe_grid(), 0, 0).unwrap();
        assert!(cells_on(&bag_grid(), &img, (0, 0), std::slice::from_ref(&t)).is_empty());
    }

    #[test]
    fn legendary_template_matches_the_purple_bags() {
        let img = test_fixture();
        let g = safe_grid();
        // Row 0, col 2: the yellow ("legendary") bag in the fixture.
        let gold = template_from_cell(&img, (0, 0), &g, 2, 0).unwrap();
        assert_eq!(cells_on(&g, &img, (0, 0), std::slice::from_ref(&gold)), safe_bag_centres());
    }

    #[test]
    fn margin_between_bags_and_everything_else_is_clear() {
        let img = test_fixture();
        let g = safe_grid();
        let t = template_from_cell(&img, (0, 0), &g, 0, 0).unwrap();
        let scores = cell_scores(&img, (0, 0), &g, std::slice::from_ref(&t));
        let bags = safe_bag_centres();
        let low_bag = lowest_of(&scores, &bags, &g);
        let high_empty = highest_of(&scores, &bags, &g);
        eprintln!("safe: lowest plant score {low_bag:.3}, highest other safe cell {high_empty:.3}");
        assert!(low_bag >= DEFAULT_THRESHOLD, "plant bag scored {low_bag}");
        assert!(high_empty < DEFAULT_THRESHOLD, "non-bag cell scored {high_empty}");

        let bag_scores = cell_scores(&img, (0, 0), &bag_grid(), std::slice::from_ref(&t));
        let high_bag_cells = bag_scores.iter().map(|s| s.2).fold(f32::MIN, f32::max);
        eprintln!("bag grid: highest score {high_bag_cells:.3}");
        assert!(high_bag_cells < DEFAULT_THRESHOLD);
    }

    #[test]
    fn origin_offset_is_applied() {
        let img = test_fixture();
        let g = safe_grid();
        let t = template_from_cell(&img, (0, 0), &g, 0, 0).unwrap();
        // Same image, but the screen position of its top-left pixel is shifted.
        let shifted_grid = Grid { left: g.left + 100, top: g.top + 50, ..g };
        let found = plant_cells(&img, (100, 50), &shifted_grid, std::slice::from_ref(&t), DEFAULT_THRESHOLD);
        let expected: Vec<(i32, i32)> = safe_bag_centres().iter().map(|&(x, y)| (x + 100, y + 50)).collect();
        assert_eq!(found, expected);
    }

    #[test]
    fn empty_template_list_finds_nothing() {
        let img = test_fixture();
        assert!(plant_cells(&img, (0, 0), &safe_grid(), &[], DEFAULT_THRESHOLD).is_empty());
    }
}
