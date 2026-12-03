//! Plant bag detection at the safe. Everything here is a pure function over
//! pixels. Screen capture lives in `capture.rs`, so these functions run the
//! same on every system and in tests.
//!
//! No calibration is needed. The bag panel is titled "BAG", and the bag grid
//! sits at a fixed offset from that title. So the search finds the title first
//! (normalised cross-correlation against a bundled picture of it, over a range
//! of scales), and the grid follows from the title's position and scale. Each
//! grid cell is then judged by its centre patch against bundled pictures of
//! harvested plant bags.
//!
//! The title search runs coarse to fine: a full scan at a quarter of the
//! resolution, then the best few places refined at half and full resolution.
//! A full-resolution scan at every scale would be too slow.
use crate::kit::{GridSettings, Kit};

use image::imageops::{self, FilterType};
use image::{GrayImage, Luma, RgbImage};

/// Half the patch size as a fraction of the cell pitch. 0.21 is the centre 42%.
/// Kept small enough that the green price text (top-left) and the white stack
/// count (bottom-right) never fall inside the patch, so neither changes a match.
pub const PATCH_HALF_FRACTION: f32 = 0.21;
/// A patch whose spread (standard deviation, gray levels 0..255) is below this
/// is flat, like an empty cell, and never matches.
pub const MIN_SPREAD: f32 = 2.0;
/// A cell is a plant bag when its best template score reaches this.
pub const CELL_THRESHOLD: f32 = 0.6;
/// Shown when the title cannot be found. Nothing is clicked then.
pub const NO_BAG_MESSAGE: &str = "Couldn't see your bag in the safe window, so nothing was moved.";

/// Ignore title matches scoring below this while searching. Only used to keep
/// the candidate lists short.
const KEEP_FLOOR: f32 = 0.3;
/// How many coarse candidates are refined.
const COARSE_KEEP: usize = 100;
/// How many half-resolution places are refined at full resolution.
const REFINE_KEEP: usize = 6;

/// Grayscale of an RGB pixel, the same formula for templates and frames.
pub fn luma(p: [u8; 3]) -> u8 {
    (0.299 * p[0] as f32 + 0.587 * p[1] as f32 + 0.114 * p[2] as f32).round().clamp(0.0, 255.0) as u8
}

pub fn to_gray(img: &RgbImage) -> GrayImage {
    GrayImage::from_fn(img.width(), img.height(), |x, y| Luma([luma(img.get_pixel(x, y).0)]))
}

/// The bag grid on screen: the centre of cell (0, 0), the pitch, and size.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Grid {
    pub left: i32,
    pub top: i32,
    pub pitch: f32,
    pub cols: u8,
    pub rows: u8,
}

impl Grid {
    /// Centre of one cell, in the same coordinates as `left` and `top`.
    pub fn centre(&self, col: u8, row: u8) -> (i32, i32) {
        (
            self.left + (col as f32 * self.pitch).round() as i32,
            self.top + (row as f32 * self.pitch).round() as i32,
        )
    }

    /// Half the centre patch's side, in pixels.
    fn patch_half(&self) -> i32 {
        (self.pitch * PATCH_HALF_FRACTION).round() as i32
    }
}

/// A title match: top-left corner of the title picture (screen pixels, sub-
/// pixel), scale and score.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct TitleMatch {
    pub x: f32,
    pub y: f32,
    pub scale: f32,
    pub score: f32,
}

impl TitleMatch {
    /// The bag grid that goes with this title. Its pitch and offsets follow
    /// the scale, so the scale is refined to about 0.001 (see `refine`).
    pub fn grid(&self, g: &GridSettings) -> Grid {
        Grid {
            left: (self.x + g.title_to_cell0.0 * self.scale).round() as i32,
            top: (self.y + g.title_to_cell0.1 * self.scale).round() as i32,
            pitch: g.bag_pitch * self.scale,
            cols: g.bag_cols,
            rows: g.bag_rows,
        }
    }
}

/// A taught patch: grayscale pixels, row-major, one byte each.
#[derive(Clone, Debug, Default, PartialEq)]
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

/// Grayscale of the centre patch of one cell, at its natural size. None when
/// the patch is not fully inside the image.
fn cell_patch(img: &RgbImage, grid: &Grid, col: u8, row: u8) -> Option<Template> {
    let (cx, cy) = grid.centre(col, row);
    let hw = grid.patch_half();
    if hw < 1 {
        return None;
    }
    let (x0, y0) = (cx - hw, cy - hw);
    let side = 2 * hw;
    if x0 < 0 || y0 < 0 || x0 + side > img.width() as i32 || y0 + side > img.height() as i32 {
        return None;
    }
    let mut gray = Vec::with_capacity((side * side) as usize);
    for y in 0..side {
        for x in 0..side {
            gray.push(luma(img.get_pixel((x0 + x) as u32, (y0 + y) as u32).0));
        }
    }
    Some(Template { w: side as u32, h: side as u32, gray })
}

/// Bilinear resample of a template to (w, h), as f32 values. Smoother than
/// nearest neighbour, so a plant bag drawn at another scale still lines up.
fn resample(t: &Template, w: u32, h: u32) -> Vec<f32> {
    let mut out = Vec::with_capacity((w * h) as usize);
    let at = |x: u32, y: u32| t.gray[(y * t.w + x) as usize] as f32;
    for y in 0..h {
        let fy = ((y as f32 + 0.5) * t.h as f32 / h as f32 - 0.5).clamp(0.0, (t.h - 1) as f32);
        let (y0, ty) = (fy.floor() as u32, fy - fy.floor());
        let y1 = (y0 + 1).min(t.h - 1);
        for x in 0..w {
            let fx = ((x as f32 + 0.5) * t.w as f32 / w as f32 - 0.5).clamp(0.0, (t.w - 1) as f32);
            let (x0, tx) = (fx.floor() as u32, fx - fx.floor());
            let x1 = (x0 + 1).min(t.w - 1);
            let top = at(x0, y0) * (1.0 - tx) + at(x1, y0) * tx;
            let bottom = at(x0, y1) * (1.0 - tx) + at(x1, y1) * tx;
            out.push(top * (1.0 - ty) + bottom * ty);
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

/// 3 x 3 mean filter (edges clamped). Both sides of a correlation are
/// softened, so resampling and the game's own scaling blur them alike.
fn box3(v: &[f32], w: u32, h: u32) -> Vec<f32> {
    let (w, h) = (w as i64, h as i64);
    let mut out = Vec::with_capacity(v.len());
    for y in 0..h {
        for x in 0..w {
            let mut sum = 0.0;
            for dy in -1..=1 {
                for dx in -1..=1 {
                    let (xx, yy) = ((x + dx).clamp(0, w - 1), (y + dy).clamp(0, h - 1));
                    sum += v[(yy * w + xx) as usize];
                }
            }
            out.push(sum / 9.0);
        }
    }
    out
}

/// Normalised cross-correlation of a cell patch with a template, in -1..=1.
/// None when either side is flat or the template is invalid.
pub fn correlation(patch: &Template, template: &Template) -> Option<f32> {
    if !template.is_valid() || !patch.is_valid() {
        return None;
    }
    let a = normalise(&box3(&resample(patch, template.w, template.h), template.w, template.h))?;
    let b = normalise(&box3(&template.gray.iter().map(|&v| v as f32).collect::<Vec<f32>>(), template.w, template.h))?;
    let sum: f32 = a.iter().zip(b.iter()).map(|(x, y)| x * y).sum();
    Some(sum / a.len() as f32)
}

/// Best template score of one cell (0 when its patch cannot be read), and the
/// index of the template that scores it (0 when none does).
fn cell_best(img: &RgbImage, grid: &Grid, col: u8, row: u8, templates: &[Template]) -> (f32, usize) {
    let Some(patch) = cell_patch(img, grid, col, row) else {
        return (0.0, 0);
    };
    let mut best = (0.0_f32, 0_usize);
    for (i, t) in templates.iter().enumerate() {
        if let Some(s) = correlation(&patch, t) {
            if s > best.0 {
                best = (s, i);
            }
        }
    }
    best
}

/// Best template score of one cell (0 when its patch cannot be read). Tests only.
#[cfg(test)]
fn cell_score(img: &RgbImage, grid: &Grid, col: u8, row: u8, templates: &[Template]) -> f32 {
    cell_best(img, grid, col, row, templates).0
}

/// Strip of a cell's background that the rarity is read from: the four columns
/// left of the bag (the bag art starts about 8 px into the cell) and the rows
/// from `BG_UP` above the cell centre to `BG_DOWN` below it. In the bag panel
/// that is the coloured background, below the price text.
const BG_LEFT: i32 = 36;
const BG_UP: i32 = 29;
const BG_DOWN: i32 = 31;
/// A background hue this close (degrees) to a rarity's reference hue is that rarity.
pub const RARITY_HUE_TOLERANCE: f32 = 30.0;
/// Backgrounds with less colour than this ((max - min) / max) have no hue, so the
/// template decides the rarity instead.
const MIN_CHROMA: f32 = 0.2;

/// One plant bag in the bag panel: the centre of its cell and its rarity, an
/// index into `Kit::rarities` (None when the kit cannot name it).
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Bag {
    pub centre: (i32, i32),
    pub rarity: Option<usize>,
}

/// Mean colour of a cell's background strip, or None when the strip is not in the image.
fn background_of(img: &RgbImage, grid: &Grid, col: u8, row: u8) -> Option<[f32; 3]> {
    let (cx, cy) = grid.centre(col, row);
    let (x0, x1) = (cx - BG_LEFT, cx - BG_LEFT + 3);
    let (y0, y1) = (cy - BG_UP, cy + BG_DOWN);
    if x0 < 0 || y0 < 0 || x1 >= img.width() as i32 || y1 >= img.height() as i32 {
        return None;
    }
    let mut sum = [0.0_f64; 3];
    let mut n = 0.0_f64;
    for y in y0..=y1 {
        for x in x0..=x1 {
            let p = img.get_pixel(x as u32, y as u32).0;
            for (s, v) in sum.iter_mut().zip(p) {
                *s += f64::from(v);
            }
            n += 1.0;
        }
    }
    Some([(sum[0] / n) as f32, (sum[1] / n) as f32, (sum[2] / n) as f32])
}

/// Hue in degrees (0..360) of an RGB colour, or None when it is nearly grey.
pub fn hue_of(c: [f32; 3]) -> Option<f32> {
    let [r, g, b] = c;
    let max = r.max(g).max(b);
    let min = r.min(g).min(b);
    if max <= 0.0 || (max - min) / max < MIN_CHROMA {
        return None;
    }
    Some((3.0_f32.sqrt() * (g - b)).atan2(2.0 * r - g - b).to_degrees().rem_euclid(360.0))
}

/// The distance between two hues on the colour circle, in degrees (0..=180).
fn hue_gap(a: f32, b: f32) -> f32 {
    let d = (a - b).abs() % 360.0;
    d.min(360.0 - d)
}

/// The rarity of a plant bag: the rarity whose background hue is nearest the
/// cell's background, if within `RARITY_HUE_TOLERANCE`. Otherwise (no clear
/// background, or no rarity with one) the rarity whose template matched best.
///
/// The template alone cannot name the rarity. The bag art is the same in every
/// rarity, and the background is a small part of the patch: on the fixture the
/// green template scores 1.000 on the Normal cell and 0.999 on the Epic one.
fn rarity_of(kit: &Kit, img: &RgbImage, grid: &Grid, col: u8, row: u8, template: usize) -> Option<usize> {
    let by_template = kit.rarities.iter().position(|r| r.template == template);
    let hue = background_of(img, grid, col, row).and_then(hue_of);
    let by_hue = hue.and_then(|h| {
        kit.rarities
            .iter()
            .enumerate()
            .filter_map(|(i, r)| {
                let reference = hue_of(r.background?.map(f32::from))?;
                let gap = hue_gap(h, reference);
                (gap <= RARITY_HUE_TOLERANCE).then_some((i, gap))
            })
            .min_by(|a, b| a.1.total_cmp(&b.1))
            .map(|(i, _)| i)
    });
    by_hue.or(by_template)
}

/// How many rows to scan: the grid's rows, plus any further row whose centre
/// patch still lies inside the image.
fn rows_to_scan(grid: &Grid, height: u32) -> u8 {
    let mut rows = grid.rows;
    while rows < u8::MAX - 1 {
        let (_, cy) = grid.centre(0, rows);
        if cy + grid.patch_half() > height as i32 {
            break;
        }
        rows += 1;
    }
    rows
}

/// The plant bags in a grid, row-major, each with its rarity. Rows are scanned
/// as `rows_to_scan` says.
pub fn bags_in_grid(kit: &Kit, img: &RgbImage, grid: &Grid) -> Vec<Bag> {
    let mut out = Vec::new();
    for row in 0..rows_to_scan(grid, img.height()) {
        for col in 0..grid.cols {
            let (score, template) = cell_best(img, grid, col, row, &kit.plant_templates);
            if score >= CELL_THRESHOLD {
                let rarity = rarity_of(kit, img, grid, col, row, template);
                out.push(Bag { centre: grid.centre(col, row), rarity });
            }
        }
    }
    out
}

/// Finds the plant bags in the bag panel of a game frame, with their rarity.
/// Err when the bag title is not on screen, so the caller knows nothing can be
/// clicked.
pub fn find_bags(kit: &Kit, img: &RgbImage) -> Result<Vec<Bag>, String> {
    let title = find_bag_title(kit, &to_gray(img)).ok_or_else(|| NO_BAG_MESSAGE.to_string())?;
    let grid = title.grid(&kit.grid);
    // A title with no bag panel under it (a crop of the title alone) cannot be
    // read: the first cell's patch must lie inside the frame.
    if cell_patch(img, &grid, 0, 0).is_none() {
        return Err(NO_BAG_MESSAGE.to_string());
    }
    Ok(bags_in_grid(kit, img, &grid))
}

/// Finds the plant bags in the bag panel of a game frame. Returns cell
/// centres in image coordinates, row-major. Err when the bag title is not
/// on screen, so the caller knows nothing can be clicked. The app uses
/// `find_bags`, which also gives each bag's rarity.
#[cfg(test)]
pub fn find_plant_bags(kit: &Kit, img: &RgbImage) -> Result<Vec<(i32, i32)>, String> {
    Ok(find_bags(kit, img)?.iter().map(|b| b.centre).collect())
}

/// Standard deviation of the grey levels below which a frame counts as a
/// loading, black or blank screen (the safety stop in player.rs).
pub const BLANK_SPREAD: f32 = 6.0;

/// Standard deviation of a frame's grey levels (0..255).
pub fn grey_spread(img: &RgbImage) -> f32 {
    let n = img.width() as f64 * img.height() as f64;
    if n == 0.0 {
        return 0.0;
    }
    let (mut sum, mut sq) = (0.0_f64, 0.0_f64);
    for p in img.pixels() {
        let v = luma(p.0) as f64;
        sum += v;
        sq += v * v;
    }
    let mean = sum / n;
    (sq / n - mean * mean).max(0.0).sqrt() as f32
}

/// True when a game frame is nearly one colour: a loading, black or blank screen.
pub fn looks_blank(img: &RgbImage) -> bool {
    grey_spread(img) < BLANK_SPREAD
}

/// One grid cell as the test tool reports it.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct CellReport {
    pub col: u8,
    pub row: u8,
    /// Centre in frame pixels.
    pub centre: (i32, i32),
    /// Best template score of the cell's centre patch.
    pub score: f32,
    /// True when the score reaches CELL_THRESHOLD.
    pub plant: bool,
    /// The rarity of a plant bag, an index into `Kit::rarities` (None for other cells).
    pub rarity: Option<usize>,
}

/// Every number the detector produces for one frame, for the Setup tab's test.
/// `find_plant_bags` makes the same decisions and returns only the cells.
#[derive(Clone, Debug, PartialEq)]
pub struct Inspection {
    /// The BAG title, when it scores at least the kit's title threshold.
    pub title: Option<TitleMatch>,
    /// The best title score in the frame, found or not.
    pub title_best: f32,
    /// The bag grid, when the title was found and its grid lies in the frame.
    pub grid: Option<Grid>,
    /// Every cell of the grid, row-major (empty without a grid).
    pub cells: Vec<CellReport>,
    /// Why no cells were read, when the title was found but its grid is not in the frame.
    pub error: Option<String>,
}

impl Inspection {
    pub fn plant_count(&self) -> usize {
        self.cells.iter().filter(|c| c.plant).count()
    }

    /// Lowest score among the cells that are plant bags.
    pub fn lowest_plant(&self) -> Option<f32> {
        self.cells.iter().filter(|c| c.plant).map(|c| c.score).reduce(f32::min)
    }

    /// Highest score among the cells that are not plant bags.
    pub fn highest_other(&self) -> Option<f32> {
        self.cells.iter().filter(|c| !c.plant).map(|c| c.score).reduce(f32::max)
    }

    /// The one-line result shown on the Setup tab.
    pub fn summary(&self) -> String {
        if self.grid.is_none() {
            return match (&self.title, &self.error) {
                (Some(_), Some(e)) => e.clone(),
                _ => format!("The BAG title was not found (best score {:.3}), so no cells were read.", self.title_best),
            };
        }
        let other = match self.highest_other() {
            Some(v) => format!("{v:.3}"),
            None => "none".to_string(),
        };
        match (self.plant_count(), self.lowest_plant()) {
            (0, _) => format!("Found 0 plant bags (highest non-plant {other})."),
            (1, Some(low)) => format!("Found 1 plant bag (lowest score {low:.3}, highest non-plant {other})."),
            (n, Some(low)) => format!("Found {n} plant bags (lowest score {low:.3}, highest non-plant {other})."),
            (n, None) => format!("Found {n} plant bags (highest non-plant {other})."),
        }
    }
}

/// Runs the whole detector on one frame and keeps every number. Makes the same
/// decisions as `find_plant_bags`.
pub fn inspect_frame(kit: &Kit, img: &RgbImage) -> Inspection {
    let cands = title_candidates(kit, &to_gray(img));
    let title_best = cands.first().map(|c| c.score).unwrap_or(0.0);
    let Some(title) = cands.first().copied().filter(|m| m.score >= kit.grid.title_threshold) else {
        return Inspection { title: None, title_best, grid: None, cells: Vec::new(), error: None };
    };
    let grid = title.grid(&kit.grid);
    if cell_patch(img, &grid, 0, 0).is_none() {
        return Inspection {
            title: Some(title),
            title_best,
            grid: None,
            cells: Vec::new(),
            error: Some(NO_BAG_MESSAGE.to_string()),
        };
    }
    let templates = &kit.plant_templates;
    let mut cells = Vec::new();
    for row in 0..rows_to_scan(&grid, img.height()) {
        for col in 0..grid.cols {
            let (score, template) = cell_best(img, &grid, col, row, templates);
            let plant = score >= CELL_THRESHOLD;
            let rarity = if plant { rarity_of(kit, img, &grid, col, row, template) } else { None };
            cells.push(CellReport { col, row, centre: grid.centre(col, row), score, plant, rarity });
        }
    }
    Inspection { title: Some(title), title_best, grid: Some(grid), cells, error: None }
}

/// The "BAG" title in a grayscale frame, if it scores at least the kit's title threshold.
pub fn find_bag_title(kit: &Kit, gray: &GrayImage) -> Option<TitleMatch> {
    title_candidates(kit, gray).into_iter().next().filter(|m| m.score >= kit.grid.title_threshold)
}

/// Scales from `lo` to `hi` in steps of `step`, both ends included.
fn scales_between(lo: f32, hi: f32, step: f32) -> Vec<f32> {
    let n = ((hi - lo) / step).round() as i32;
    (0..=n).map(|i| lo + step * i as f32).collect()
}

/// Grayscale pixels as floats, row-major.
#[derive(Clone)]
struct Plane {
    w: usize,
    h: usize,
    px: Vec<f32>,
}

impl Plane {
    fn from_gray(g: &GrayImage) -> Self {
        Plane {
            w: g.width() as usize,
            h: g.height() as usize,
            px: g.as_raw().iter().map(|&v| v as f32).collect(),
        }
    }

    /// Box average by a whole factor. Edge pixels that do not fill a block are dropped.
    fn down(&self, f: usize) -> Plane {
        let (w, h) = (self.w / f, self.h / f);
        let area = (f * f) as f32;
        let mut px = Vec::with_capacity(w * h);
        for y in 0..h {
            for x in 0..w {
                let mut sum = 0.0;
                for dy in 0..f {
                    let row = (y * f + dy) * self.w + x * f;
                    sum += self.px[row..row + f].iter().sum::<f32>();
                }
                px.push(sum / area);
            }
        }
        Plane { w, h, px }
    }
}

/// Summed-area tables of values and of squared values, in f64 so window
/// sums stay exact on a full screen.
struct Integral {
    stride: usize,
    sum: Vec<f64>,
    sq: Vec<f64>,
}

impl Integral {
    fn new(p: &Plane) -> Self {
        let stride = p.w + 1;
        let mut sum = vec![0.0; stride * (p.h + 1)];
        let mut sq = vec![0.0; stride * (p.h + 1)];
        for y in 0..p.h {
            let (mut row_s, mut row_q) = (0.0, 0.0);
            for x in 0..p.w {
                let v = p.px[y * p.w + x] as f64;
                row_s += v;
                row_q += v * v;
                let i = (y + 1) * stride + x + 1;
                sum[i] = sum[y * stride + x + 1] + row_s;
                sq[i] = sq[y * stride + x + 1] + row_q;
            }
        }
        Integral { stride, sum, sq }
    }

    /// Sum and sum of squares over the w x h window whose top-left is (x, y).
    fn window(&self, x: usize, y: usize, w: usize, h: usize) -> (f64, f64) {
        let s = self.stride;
        let (x1, y1) = (x + w, y + h);
        let sum = self.sum[y1 * s + x1] - self.sum[y * s + x1] - self.sum[y1 * s + x] + self.sum[y * s + x];
        let sq = self.sq[y1 * s + x1] - self.sq[y * s + x1] - self.sq[y1 * s + x] + self.sq[y * s + x];
        (sum, sq)
    }
}

/// The title picture at one pyramid level and one scale, zero mean and unit norm.
struct Kernel {
    w: usize,
    h: usize,
    t: Vec<f32>,
}

impl Kernel {
    fn new(picture: &GrayImage, level: u32, scale: f32) -> Option<Kernel> {
        let w = (picture.width() as f32 * scale / level as f32).round() as u32;
        let h = (picture.height() as f32 * scale / level as f32).round() as u32;
        if w < 3 || h < 3 {
            return None;
        }
        let resized = imageops::resize(picture, w, h, FilterType::Triangle);
        let vals: Vec<f32> = resized.as_raw().iter().map(|&v| v as f32).collect();
        let mean = vals.iter().sum::<f32>() / vals.len() as f32;
        let centred: Vec<f32> = vals.iter().map(|v| v - mean).collect();
        let norm = centred.iter().map(|v| v * v).sum::<f32>().sqrt();
        if norm < 1e-3 {
            return None;
        }
        Some(Kernel { w: w as usize, h: h as usize, t: centred.iter().map(|v| v / norm).collect() })
    }
}

/// Normalised cross-correlation of a kernel with the window at (x, y).
/// Zero for a flat window. The kernel is zero mean, so the window mean drops
/// out of the dot product and only the window's spread is needed.
fn ncc(p: &Plane, ii: &Integral, k: &Kernel, x: usize, y: usize) -> f32 {
    let n = (k.w * k.h) as f64;
    let (s, q) = ii.window(x, y, k.w, k.h);
    let var = q - s * s / n;
    if var < (MIN_SPREAD as f64).powi(2) * n {
        return 0.0;
    }
    let mut dot = 0.0_f32;
    for ty in 0..k.h {
        let base = (y + ty) * p.w + x;
        let kb = ty * k.w;
        for tx in 0..k.w {
            dot += p.px[base + tx] * k.t[kb + tx];
        }
    }
    dot / var.sqrt() as f32
}

/// A place where the title matched, in its level's pixels.
#[derive(Clone, Copy, Debug)]
struct Hit {
    x: usize,
    y: usize,
    scale: f32,
    score: f32,
}

/// Keeps the best `keep` hits, where hits closer than `gap` in both axes
/// count as one place (the better one is kept).
fn insert(best: &mut Vec<Hit>, hit: Hit, keep: usize, gap: usize) {
    if let Some(i) = best.iter().position(|b| b.x.abs_diff(hit.x) < gap && b.y.abs_diff(hit.y) < gap) {
        if hit.score <= best[i].score {
            return;
        }
        best[i] = hit;
    } else if best.len() < keep || best.last().is_some_and(|last| hit.score > last.score) {
        best.push(hit);
    } else {
        return;
    }
    best.sort_by(|a, b| b.score.total_cmp(&a.score));
    best.truncate(keep);
}

/// How a scan samples the picture: the region of top-left positions
/// (x0..=x1, y0..=y1), every `stride` pixels, at each scale in `scales`.
struct Scan<'a> {
    picture: &'a GrayImage,
    level: u32,
    scales: &'a [f32],
    region: (usize, usize, usize, usize),
    stride: usize,
}

/// Scores the picture over a scan and returns the best `keep` hits, where
/// hits within `gap` pixels count as one place.
fn scan(p: &Plane, ii: &Integral, s: &Scan, keep: usize, gap: usize) -> Vec<Hit> {
    let mut best = Vec::new();
    let (x0, x1, y0, y1) = s.region;
    for &scale in s.scales {
        let Some(k) = Kernel::new(s.picture, s.level, scale) else {
            continue;
        };
        if p.w < k.w || p.h < k.h {
            continue;
        }
        let xmax = x1.min(p.w - k.w);
        let ymax = y1.min(p.h - k.h);
        for y in (y0..=ymax).step_by(s.stride) {
            for x in (x0..=xmax).step_by(s.stride) {
                let score = ncc(p, ii, &k, x, y);
                if score >= KEEP_FLOOR {
                    insert(&mut best, Hit { x, y, scale, score }, keep, gap);
                }
            }
        }
    }
    best
}

/// Where the title picture sits: top-left corner (sub-pixel) and scale.
#[derive(Clone, Copy, Debug)]
struct Place {
    x: f32,
    y: f32,
    scale: f32,
}

/// Bilinear sample of a plane at a continuous position. A pixel k covers
/// k..k+1, so its centre is at k + 0.5. Positions outside are clamped.
fn sample(p: &Plane, u: f32, v: f32) -> f32 {
    let fu = (u - 0.5).clamp(0.0, (p.w - 1) as f32);
    let fv = (v - 0.5).clamp(0.0, (p.h - 1) as f32);
    let (x0, y0) = (fu.floor() as usize, fv.floor() as usize);
    let (x1, y1) = ((x0 + 1).min(p.w - 1), (y0 + 1).min(p.h - 1));
    let (ax, ay) = (fu - x0 as f32, fv - y0 as f32);
    let at = |x: usize, y: usize| p.px[y * p.w + x];
    let top = at(x0, y0) * (1.0 - ax) + at(x1, y0) * ax;
    let bottom = at(x0, y1) * (1.0 - ax) + at(x1, y1) * ax;
    top * (1.0 - ay) + bottom * ay
}

/// NCC of the title picture (kernel `t`, at full size) placed at `place`:
/// the picture pixel (i, j) is sampled at the frame position place + (i, j) * scale.
fn score_place(p: &Plane, t: &Kernel, place: Place) -> f32 {
    let n = (t.w * t.h) as f32;
    let mut vals = Vec::with_capacity(t.w * t.h);
    for j in 0..t.h {
        for i in 0..t.w {
            let u = place.x + (i as f32 + 0.5) * place.scale;
            let v = place.y + (j as f32 + 0.5) * place.scale;
            vals.push(sample(p, u, v));
        }
    }
    let mean = vals.iter().sum::<f32>() / n;
    let var: f32 = vals.iter().map(|v| (v - mean) * (v - mean)).sum();
    if var < MIN_SPREAD * MIN_SPREAD * n {
        return 0.0;
    }
    let dot: f32 = vals.iter().zip(&t.t).map(|(v, k)| v * k).sum();
    dot / var.sqrt()
}

/// Refines a seed place: first a sweep of scales +-0.1 (steps of 0.0125) with
/// a 3 x 3 grid of positions (+-0.5 px), then a pattern search that halves
/// its steps whenever a round finds no better place. Ends at about 0.03 px and
/// 0.0002 in scale.
fn refine(p: &Plane, t: &Kernel, start: Place) -> (Place, f32) {
    let mut best = start;
    let mut best_score = score_place(p, t, start);
    let try_place = |cand: Place, best: &mut Place, best_score: &mut f32| -> bool {
        let score = score_place(p, t, cand);
        if score > *best_score {
            *best = cand;
            *best_score = score;
            true
        } else {
            false
        }
    };
    for k in -8..=8 {
        let cand = Place { x: start.x, y: start.y, scale: start.scale + k as f32 * 0.0125 };
        try_place(cand, &mut best, &mut best_score);
    }
    let (mut dx, mut dy, mut ds) = (0.5_f32, 0.5_f32, 0.0025_f32);
    for _ in 0..60 {
        if dx < 1.0 / 32.0 && ds < 0.0002 {
            break;
        }
        let mut improved = false;
        for i in -1..=1 {
            for j in -1..=1 {
                for k in -1..=1 {
                    if (i, j, k) == (0, 0, 0) {
                        continue;
                    }
                    let cand = Place {
                        x: best.x + i as f32 * dx,
                        y: best.y + j as f32 * dy,
                        scale: best.scale + k as f32 * ds,
                    };
                    improved |= try_place(cand, &mut best, &mut best_score);
                }
            }
        }
        if !improved {
            dx *= 0.5;
            dy *= 0.5;
            ds *= 0.5;
        }
    }
    (best, best_score)
}

/// A window of top-left positions around (cx, cy), `radius` either way.
fn around(cx: usize, cy: usize, radius: usize) -> (usize, usize, usize, usize) {
    (cx.saturating_sub(radius), cx + radius, cy.saturating_sub(radius), cy + radius)
}

/// Every place the title picture matches, best first, at least a few pixels
/// apart. Coarse to fine: a scan at a quarter of the resolution over every
/// scale, then the best places refined at half and at full resolution.
pub fn title_candidates(kit: &Kit, gray: &GrayImage) -> Vec<TitleMatch> {
    let picture = &kit.title;
    let g = &kit.grid;
    let fine = Plane::from_gray(gray);
    let half = fine.down(2);
    let quarter = half.down(2);

    // Stage 1: quarter resolution. Every second position and every second
    // scale (0.1 apart). Stages 2 and 3 cover the gap: 8 px and 0.05.
    let coarse_scales = scales_between(g.scale_min, g.scale_max, 2.0 * g.scale_step);
    let ii4 = Integral::new(&quarter);
    let full4 = (0, quarter.w, 0, quarter.h);
    let stage1 = Scan { picture, level: 4, scales: &coarse_scales, region: full4, stride: 2 };
    let coarse = scan(&quarter, &ii4, &stage1, COARSE_KEEP, 2);

    // Stage 2: half resolution. Around each coarse place (within 8 px) and
    // scale (within 0.2, since a quarter-size picture is too blurry to pick
    // the scale exactly), the best position and scale are kept.
    let ii2 = Integral::new(&half);
    let mut mid = Vec::new();
    for c in &coarse {
        let scales: Vec<f32> = (-4..=4).map(|i| c.scale + g.scale_step * i as f32).collect();
        let stage2 = Scan { picture, level: 2, scales: &scales, region: around(2 * c.x, 2 * c.y, 4), stride: 2 };
        mid.extend(scan(&half, &ii2, &stage2, 1, 1));
    }
    mid.sort_by(|a, b| b.score.total_cmp(&a.score));
    mid.truncate(REFINE_KEEP);

    // Stage 3: full resolution. Each place is refined to a sub-pixel position
    // and a fine scale. The pyramid kernels cannot do this: at full size the
    // title's pixel size only changes in steps of about 0.03 in scale.
    let mut out: Vec<TitleMatch> = Vec::new();
    let t1 = Kernel::new(picture, 1, 1.0).expect("title picture is a valid kernel");
    for m in &mid {
        // Neighbouring coarse places often lead to the same title. Those are
        // skipped before refining, since refining costs far more than a check.
        let (sx, sy) = (2.0 * m.x as f32, 2.0 * m.y as f32);
        if out.iter().any(|o| (o.x - sx).abs() < 4.0 && (o.y - sy).abs() < 4.0) {
            continue;
        }
        let start = Place { x: sx, y: sy, scale: m.scale };
        let (best, score) = refine(&fine, &t1, start);
        out.push(TitleMatch { x: best.x, y: best.y, scale: best.scale, score });
    }
    out.sort_by(|a, b| b.score.total_cmp(&a.score));
    out
}

/// Cell scores of a whole grid, row-major, for tests.
#[cfg(test)]
fn cell_scores(img: &RgbImage, grid: &Grid, templates: &[Template]) -> Vec<(u8, u8, f32)> {
    let mut out = Vec::new();
    for row in 0..grid.rows {
        for col in 0..grid.cols {
            out.push((col, row, cell_score(img, grid, col, row, templates)));
        }
    }
    out
}

#[cfg(test)]
pub mod fixtures {
    //! Test pictures, built from tests/fixtures/safe_and_bag.png.
    use super::*;

    /// The safe's first cell centre in the fixture (the bag's is 574, 115).
    pub const SAFE_CELL0: (i32, i32) = (67, 115);

    /// The fixture: a 1009 x 768 crop of a 1920 x 1080 screen.
    pub fn fixture() -> RgbImage {
        load_png_file(include_bytes!("../tests/fixtures/safe_and_bag.png"))
    }

    fn load_png_file(bytes: &[u8]) -> RgbImage {
        image::load_from_memory_with_format(bytes, image::ImageFormat::Png)
            .expect("fixture decodes")
            .to_rgb8()
    }

    /// Bag grid of the fixture, measured by hand.
    pub fn fixture_bag_grid() -> Grid {
        Grid { left: 574, top: 115, pitch: 76.0, cols: 6, rows: 9 }
    }

    /// Safe cells that hold a plant bag: row 0 cols 0-5, then row 1 cols 0-1.
    pub fn safe_plant_cells() -> Vec<(u8, u8)> {
        let mut v: Vec<(u8, u8)> = (0..6).map(|c| (c, 0)).collect();
        v.extend((0..2).map(|c| (c, 1)));
        v
    }

    /// Empty bag cells in the fixture (std of the centre patch below 0.5),
    /// rows 2 and 3, columns 0 to 3. The pasted plant bags go here.
    pub fn empty_bag_cells() -> Vec<(u8, u8)> {
        let mut v: Vec<(u8, u8)> = (0..4).map(|c| (c, 2)).collect();
        v.extend((0..4).map(|c| (c, 3)));
        v
    }

    /// The fixture with the eight safe plant cells (full cells, price and
    /// count included) pasted over the empty bag cells. Returns the picture
    /// and the centres where plant bags now are, in fixture coordinates.
    pub fn fixture_with_bag_plants() -> (RgbImage, Vec<(i32, i32)>) {
        let mut img = fixture();
        let grid = fixture_bag_grid();
        let safe = Grid { left: SAFE_CELL0.0, top: SAFE_CELL0.1, pitch: 76.0, cols: 6, rows: 9 };
        let mut centres = Vec::new();
        for (&(sc, sr), &(bc, br)) in safe_plant_cells().iter().zip(empty_bag_cells().iter()) {
            let (scx, scy) = safe.centre(sc, sr);
            let (bcx, bcy) = grid.centre(bc, br);
            for dy in -37..37 {
                for dx in -37..37 {
                    let p = *img.get_pixel((scx + dx) as u32, (scy + dy) as u32);
                    img.put_pixel((bcx + dx) as u32, (bcy + dy) as u32, p);
                }
            }
            centres.push((bcx, bcy));
        }
        (img, centres)
    }

    /// The three bag cells of tests/fixtures/bags_by_rarity.png, left to right:
    /// Legendary (gold), Epic (purple) and Normal (green). Cells are 76 px apart,
    /// as at the game's native 1080p scale, so no resampling is needed.
    pub fn rarity_picture() -> RgbImage {
        load_png_file(include_bytes!("../tests/fixtures/bags_by_rarity.png"))
    }

    /// The grid of `rarity_picture`: the art centre of cell 0 is (37, 43), so
    /// the centre patch lies below the price text (rows 11 to 19).
    pub fn rarity_grid() -> Grid {
        Grid { left: 37, top: 43, pitch: 76.0, cols: 3, rows: 1 }
    }

    /// The rarity index of each `rarity_picture` cell in `Kit::bundled()`.
    pub const RARITY_LEGENDARY: usize = 0;
    pub const RARITY_EPIC: usize = 1;
    pub const RARITY_NORMAL: usize = 2;

    /// A bag's cell centre and its rarity index.
    pub type RarityBag = ((i32, i32), usize);

    /// The safe fixture with the three rarity cells pasted over the first three
    /// empty bag cells (row 2). Returns the picture and each bag's centre and
    /// rarity, in fixture coordinates.
    pub fn fixture_with_rarity_bags() -> (RgbImage, Vec<RarityBag>) {
        let mut img = fixture();
        let grid = fixture_bag_grid();
        let src = rarity_picture();
        let mut bags = Vec::new();
        for (col, rarity) in [RARITY_LEGENDARY, RARITY_EPIC, RARITY_NORMAL].into_iter().enumerate() {
            let (bcx, bcy) = grid.centre(col as u8, 2);
            // The source cell box is 74 px wide at x 76 * col, and 78 px tall.
            for y in 0..78 {
                for x in 0..74 {
                    let p = *src.get_pixel(76 * col as u32 + x, y);
                    img.put_pixel((bcx - 37 + x as i32) as u32, (bcy - 43 + y as i32) as u32, p);
                }
            }
            bags.push(((bcx, bcy), rarity));
        }
        (img, bags)
    }

    /// A 1920 x 1080 noisy purple and brown canvas with `pic` at (ox, oy).
    pub fn canvas_with(pic: &RgbImage, (ox, oy): (u32, u32)) -> RgbImage {
        let mut seed: u32 = 0x1234_5678;
        let mut img = RgbImage::from_fn(1920, 1080, |_, _| {
            let mut next = || {
                seed = seed.wrapping_mul(1_664_525).wrapping_add(1_013_904_223);
                (seed >> 24) as u8
            };
            let n = next() / 4;
            image::Rgb([60 + n, 40 + n / 2, 70 + n])
        });
        imageops::replace(&mut img, pic, ox as i64, oy as i64);
        img
    }

    /// Shifts a centre by the canvas offset.
    pub fn shifted(c: (i32, i32), (ox, oy): (u32, u32)) -> (i32, i32) {
        (c.0 + ox as i32, c.1 + oy as i32)
    }
}

#[cfg(test)]
mod tests {
    use super::fixtures::*;
    use super::*;
    use crate::kit::Kit;
    use std::time::Instant;

    /// The kit built from assets/, the same pictures and settings the app ships with.
    fn kit() -> Kit {
        Kit::bundled()
    }

    const CANVAS_AT: (u32, u32) = (311, 147);

    fn gray_fixture() -> GrayImage {
        to_gray(&fixture())
    }

    /// Row-major: the order bags_in_grid reports them in.
    fn sorted(mut v: Vec<(i32, i32)>) -> Vec<(i32, i32)> {
        v.sort_by_key(|&(x, y)| (y, x));
        v
    }

    #[test]
    fn fixture_is_the_expected_size() {
        assert_eq!(fixture().dimensions(), (1009, 768));
    }

    #[test]
    fn reference_pictures_match_the_fixture_they_were_cut_from() {
        // The bundled title is the fixture's BAG title with a 3 px margin.
        let title = &kit().title;
        let fx = to_gray(&fixture());
        for dy in 0..title.height() {
            for dx in 0..title.width() {
                assert_eq!(title.get_pixel(dx, dy), fx.get_pixel(532 + dx, 38 + dy), "title pixel {dx},{dy}");
            }
        }
        // The plant pictures are the centre patches of safe cells (0,0) and (2,0).
        let safe = Grid { left: 67, top: 115, pitch: 76.0, cols: 6, rows: 9 };
        let [purple, gold] = [kit().plant_templates[0].clone(), kit().plant_templates[1].clone()];
        assert_eq!(purple, cell_patch(&fixture(), &safe, 0, 0).unwrap());
        assert_eq!(gold, cell_patch(&fixture(), &safe, 2, 0).unwrap());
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
    fn resample_keeps_shape_corners_and_blends_between() {
        let t = Template { w: 2, h: 2, gray: vec![0, 100, 200, 255] };
        assert_eq!(resample(&t, 2, 2), vec![0.0, 100.0, 200.0, 255.0]);
        let big = resample(&t, 4, 4);
        assert_eq!(big.len(), 16);
        assert_eq!(big[0], 0.0);
        assert_eq!(big[15], 255.0);
        assert!(big[1] > 0.0 && big[1] < 100.0, "first row blends from 0 towards 100: {}", big[1]);
    }

    #[test]
    fn grid_centres_follow_the_pitch() {
        let g = Grid { left: 100, top: 200, pitch: 76.0, cols: 6, rows: 9 };
        assert_eq!(g.centre(0, 0), (100, 200));
        assert_eq!(g.centre(5, 8), (480, 808));
    }

    #[test]
    fn title_grid_offset_scales_with_the_title() {
        let m = TitleMatch { x: 532.0, y: 38.0, scale: 1.0, score: 1.0 };
        assert_eq!(m.grid(&kit().grid).centre(0, 0), (574, 115));
        let big = TitleMatch { x: 100.0, y: 50.0, scale: 1.25, score: 1.0 };
        assert_eq!(big.grid(&kit().grid).pitch, 95.0);
        assert_eq!(big.grid(&kit().grid).centre(0, 0), (100 + 53, 50 + 96));
    }

    #[test]
    fn title_is_found_at_scale_one_on_the_fixture() {
        let m = find_bag_title(&kit(), &gray_fixture()).expect("title found");
        eprintln!("fixture title: x {} y {} scale {:.2} score {:.3}", m.x, m.y, m.scale, m.score);
        assert!((m.x - 532.0).abs() <= 1.0 && (m.y - 38.0).abs() <= 1.0, "at {},{}", m.x, m.y);
        assert!((m.scale - 1.0).abs() <= 0.03, "scale {}", m.scale);
        assert!(m.score >= kit().grid.title_threshold);
    }

    #[test]
    fn bag_cell_zero_is_found_from_the_title() {
        let m = find_bag_title(&kit(), &gray_fixture()).unwrap();
        let (x, y) = m.grid(&kit().grid).centre(0, 0);
        assert!((x - 574).abs() <= 2 && (y - 115).abs() <= 2, "cell 0,0 at {x},{y}");
    }

    #[test]
    fn title_margin_over_other_text_is_clear() {
        let cands = title_candidates(&kit(), &gray_fixture());
        let best = cands[0];
        let runner_up = cands
            .iter()
            .find(|c| (c.x - best.x).abs() > 10.0 || (c.y - best.y).abs() > 10.0)
            .map(|c| c.score)
            .unwrap_or(0.0);
        eprintln!("title: best {:.3}, best other text {:.3}, threshold {}", best.score, runner_up, kit().grid.title_threshold);
        assert!(runner_up < kit().grid.title_threshold - 0.1, "other text scored {runner_up}");
    }

    #[test]
    fn fixture_bag_has_no_plant_bags() {
        let img = fixture();
        let grid = fixture_bag_grid();
        let plant = cell_scores(&img, &grid, &kit().plant_templates);
        let top = plant.iter().map(|s| s.2).fold(f32::MIN, f32::max);
        eprintln!("bag without plants: highest cell score {top:.3} (threshold {CELL_THRESHOLD})");
        assert_eq!(find_plant_bags(&kit(), &img), Ok(vec![]));
    }

    #[test]
    fn safe_plant_cells_score_high_and_empty_cells_low() {
        let img = fixture();
        let safe = Grid { left: 67, top: 115, pitch: 76.0, cols: 6, rows: 9 };
        let scores = cell_scores(&img, &safe, &kit().plant_templates);
        let plant: Vec<f32> = safe_plant_cells()
            .iter()
            .map(|&(c, r)| scores.iter().find(|s| s.0 == c && s.1 == r).unwrap().2)
            .collect();
        let low_plant = plant.iter().cloned().fold(f32::MAX, f32::min);
        eprintln!("safe plant cells: lowest {low_plant:.3}");
        assert!(low_plant >= 0.9);
    }

    #[test]
    fn bag_with_plants_finds_exactly_the_pasted_cells() {
        let (img, centres) = fixture_with_bag_plants();
        assert_eq!(find_plant_bags(&kit(), &img), Ok(sorted(centres)));
    }

    #[test]
    fn pasted_plants_are_found_after_embedding_in_a_1080p_screen() {
        let (pic, centres) = fixture_with_bag_plants();
        let screen = canvas_with(&pic, CANVAS_AT);
        let want: Vec<(i32, i32)> = centres.iter().map(|&c| shifted(c, CANVAS_AT)).collect();
        assert_eq!(find_plant_bags(&kit(), &screen), Ok(sorted(want)));
    }

    #[test]
    fn pasted_plants_are_found_at_scales_1_25_and_0_8() {
        let (pic, centres) = fixture_with_bag_plants();
        let screen = canvas_with(&pic, CANVAS_AT);
        for s in [1.25_f32, 0.8] {
            let w = (1920.0 * s).round() as u32;
            let h = (1080.0 * s).round() as u32;
            let scaled = imageops::resize(&screen, w, h, FilterType::Triangle);
            let found = find_plant_bags(&kit(), &scaled).expect("title found at this scale");
            let want: Vec<(i32, i32)> = centres
                .iter()
                .map(|&c| {
                    let (x, y) = shifted(c, CANVAS_AT);
                    ((x as f32 * s).round() as i32, (y as f32 * s).round() as i32)
                })
                .collect();
            assert_eq!(found.len(), want.len(), "scale {s}: {found:?}");
            for (f, w) in sorted(found).iter().zip(sorted(want)) {
                assert!((f.0 - w.0).abs() <= 3 && (f.1 - w.1).abs() <= 3, "scale {s}: {f:?} vs {w:?}");
            }
        }
    }

    #[test]
    fn crop_without_the_title_is_an_error() {
        let (pic, _) = fixture_with_bag_plants();
        let screen = canvas_with(&pic, CANVAS_AT);
        // Keeps the safe window, drops the bag panel and its title.
        let cropped = imageops::crop_imm(&screen, 0, 0, 800, 1080).to_image();
        assert_eq!(find_plant_bags(&kit(), &cropped), Err(NO_BAG_MESSAGE.to_string()));
    }

    #[test]
    fn title_only_crop_is_an_error() {
        // The BAG title by itself (36 x 26 px, its 3 px margin included): the
        // grid it implies lies below the crop, so nothing can be read.
        let title = imageops::crop_imm(&fixture(), 532, 38, 36, 26).to_image();
        assert_eq!(find_plant_bags(&kit(), &title), Err(NO_BAG_MESSAGE.to_string()));
    }

    #[test]
    fn find_plant_bags_on_a_1080p_frame_is_fast_enough() {
        let (pic, _) = fixture_with_bag_plants();
        let screen = canvas_with(&pic, CANVAS_AT);
        // The first call also decodes the bundled pictures, which happens once
        // per app run. Each deposit is a later call, so that one is timed.
        let start = Instant::now();
        find_plant_bags(&kit(), &screen).unwrap();
        let first = start.elapsed();
        let start = Instant::now();
        let found = find_plant_bags(&kit(), &screen).unwrap();
        let took = start.elapsed();
        eprintln!(
            "find_plant_bags on 1920x1080 (debug): first call {:.0} ms, timed call {:.0} ms, {} bags",
            first.as_secs_f64() * 1000.0,
            took.as_secs_f64() * 1000.0,
            found.len()
        );
        assert!(took.as_secs_f64() < 1.5, "took {took:?}");
    }

    #[test]
    fn flat_and_black_frames_look_blank_and_the_game_does_not() {
        let black = RgbImage::from_pixel(640, 360, image::Rgb([0, 0, 0]));
        let grey = RgbImage::from_pixel(640, 360, image::Rgb([90, 90, 90]));
        assert!(looks_blank(&black));
        assert!(looks_blank(&grey), "one colour, whatever the level");
        assert!(!looks_blank(&fixture()), "the fixture is a real game frame");
        assert!(grey_spread(&fixture()) > 20.0);
    }

    #[test]
    fn inspection_of_a_frame_without_the_title_says_so() {
        let noise = fixtures::canvas_with(&RgbImage::from_pixel(1, 1, image::Rgb([0, 0, 0])), (0, 0));
        let ins = inspect_frame(&kit(), &noise);
        assert!(ins.title.is_none());
        assert!(ins.cells.is_empty());
        assert!(ins.summary().starts_with("The BAG title was not found (best score "), "{}", ins.summary());
    }

    #[test]
    fn inspection_of_the_fixture_with_plants_lists_every_cell_and_the_eight_plants() {
        let (pic, centres) = fixture_with_bag_plants();
        let ins = inspect_frame(&kit(), &pic);
        assert!(ins.error.is_none());
        assert_eq!(ins.cells.len(), 6 * 9, "the bag's nine rows of six, all inside the frame");
        assert_eq!(ins.plant_count(), 8);
        let plant_centres: Vec<(i32, i32)> = ins.cells.iter().filter(|c| c.plant).map(|c| c.centre).collect();
        assert_eq!(sorted(plant_centres), sorted(centres), "the same cells find_plant_bags returns");
        assert!(ins.lowest_plant().unwrap() >= 0.9);
        assert!(ins.highest_other().unwrap() < CELL_THRESHOLD);
        assert_eq!(
            ins.summary(),
            format!(
                "Found 8 plant bags (lowest score {:.3}, highest non-plant {:.3}).",
                ins.lowest_plant().unwrap(),
                ins.highest_other().unwrap()
            )
        );
    }

    #[test]
    fn inspection_of_an_empty_bag_reports_zero_plants_and_the_best_other_score() {
        let ins = inspect_frame(&kit(), &fixture());
        assert_eq!(ins.plant_count(), 0);
        assert!(ins.lowest_plant().is_none());
        assert!(ins.summary().starts_with("Found 0 plant bags (highest non-plant "), "{}", ins.summary());
    }

    #[test]
    fn title_only_crop_reports_the_title_but_no_readable_grid() {
        let title = imageops::crop_imm(&fixture(), 532, 38, 36, 26).to_image();
        let ins = inspect_frame(&kit(), &title);
        assert!(ins.title.is_some(), "the title itself is in the crop (best {:.3})", ins.title_best);
        assert!(ins.grid.is_none());
        assert_eq!(ins.error.as_deref(), Some(NO_BAG_MESSAGE));
    }

    #[test]
    fn green_template_is_the_normal_cell_of_the_rarity_picture() {
        // Cut the same way as the purple and gold ones: the centre patch of the cell.
        let green = cell_patch(&rarity_picture(), &rarity_grid(), 2, 0).expect("patch fits");
        assert_eq!(kit().plant_templates[2], green);
        assert_eq!(kit().rarities[RARITY_NORMAL].template, 2);
    }

    #[test]
    fn the_three_rarity_cells_are_bags_of_their_own_rarity() {
        let k = kit();
        let bags = bags_in_grid(&k, &rarity_picture(), &rarity_grid());
        let got: Vec<((i32, i32), Option<usize>)> = bags.iter().map(|b| (b.centre, b.rarity)).collect();
        assert_eq!(
            got,
            vec![((37, 43), Some(RARITY_LEGENDARY)), ((113, 43), Some(RARITY_EPIC)), ((189, 43), Some(RARITY_NORMAL))]
        );
        let worth: Vec<(&str, u64)> = bags
            .iter()
            .map(|b| {
                let r = &k.rarities[b.rarity.unwrap()];
                (r.name.as_str(), r.value)
            })
            .collect();
        assert_eq!(worth, vec![("Legendary", 8000), ("Epic", 6000), ("Normal", 4000)]);
    }

    #[test]
    fn the_background_names_the_rarity_even_when_the_template_is_wrong() {
        // Every cell is given the purple template as its best match. The
        // background still says which rarity each cell is.
        let k = kit();
        let img = rarity_picture();
        let grid = rarity_grid();
        let names: Vec<Option<usize>> = (0..3).map(|c| rarity_of(&k, &img, &grid, c, 0, 0)).collect();
        assert_eq!(names, vec![Some(RARITY_LEGENDARY), Some(RARITY_EPIC), Some(RARITY_NORMAL)]);
    }

    #[test]
    fn the_rarity_backgrounds_are_far_apart_in_hue() {
        let k = kit();
        let hues: Vec<f32> = k.rarities.iter().map(|r| hue_of(r.background.unwrap().map(f32::from)).unwrap()).collect();
        for i in 0..hues.len() {
            for j in i + 1..hues.len() {
                let gap = hue_gap(hues[i], hues[j]);
                assert!(gap > 2.0 * RARITY_HUE_TOLERANCE, "hues {} and {} are {gap} degrees apart", hues[i], hues[j]);
            }
        }
        assert_eq!(hue_of([0.0, 0.0, 0.0]), None, "black has no hue");
        assert_eq!(hue_of([120.0, 120.0, 120.0]), None, "grey has no hue");
    }

    #[test]
    fn the_rarity_cells_pasted_into_the_bag_panel_are_found_with_their_rarity() {
        let (img, expected) = fixture_with_rarity_bags();
        let found = find_bags(&kit(), &img).expect("title found");
        let got: Vec<((i32, i32), Option<usize>)> = found.iter().map(|b| (b.centre, b.rarity)).collect();
        let want: Vec<((i32, i32), Option<usize>)> = expected.iter().map(|&(c, r)| (c, Some(r))).collect();
        assert_eq!(got, want);
    }

    #[test]
    fn inspection_names_the_rarity_of_each_plant_cell() {
        let (img, _) = fixture_with_rarity_bags();
        let ins = inspect_frame(&kit(), &img);
        assert_eq!(ins.plant_count(), 3);
        let plant: Vec<Option<usize>> = ins.cells.iter().filter(|c| c.plant).map(|c| c.rarity).collect();
        assert_eq!(plant, vec![Some(RARITY_LEGENDARY), Some(RARITY_EPIC), Some(RARITY_NORMAL)]);
        assert!(ins.cells.iter().filter(|c| !c.plant).all(|c| c.rarity.is_none()));
    }

    #[test]
    fn empty_bag_cells_match_no_template_of_any_rarity() {
        let img = fixture();
        let grid = fixture_bag_grid();
        for (c, r) in empty_bag_cells() {
            let (score, _) = cell_best(&img, &grid, c, r, &kit().plant_templates);
            assert!(score < CELL_THRESHOLD, "empty cell {c},{r} scored {score}");
        }
        let flat = RgbImage::from_pixel(227, 78, image::Rgb([60, 60, 60]));
        assert!(bags_in_grid(&kit(), &flat, &rarity_grid()).is_empty(), "a flat cell is never a bag");
    }
}
