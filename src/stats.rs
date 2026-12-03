//! Plant bags clicked into the safe, by rarity, and what they were worth. The
//! session counts on the Run tab start at zero each time the app starts; the
//! lifetime counts are kept in settings.json and carry on from one run of the
//! app to the next.
use std::collections::BTreeMap;

use serde::{Deserialize, Serialize};

/// The rarity name for a bag the kit cannot name. It is worth nothing.
pub const UNKNOWN: &str = "Unknown";

/// Bags clicked, by rarity name, and the money they were worth.
#[derive(Clone, Debug, Default, PartialEq, Serialize, Deserialize)]
#[serde(default)]
pub struct Tally {
    /// Bags clicked, by rarity name.
    pub bags: BTreeMap<String, u64>,
    /// Money earned: the value of every bag clicked.
    pub money: u64,
}

impl Tally {
    /// Counts one bag of `rarity`, worth `value`.
    pub fn record(&mut self, rarity: &str, value: u64) {
        *self.bags.entry(rarity.to_string()).or_insert(0) += 1;
        self.money = self.money.saturating_add(value);
    }

    /// Every bag counted, of any rarity.
    pub fn total_bags(&self) -> u64 {
        self.bags.values().sum()
    }

    /// The count per rarity, in the order of `order` (the kit's rarities, best
    /// first), then any other name in the tally, alphabetically. A rarity with
    /// no bags is listed with 0, so the display keeps its shape.
    pub fn rows(&self, order: &[String]) -> Vec<(String, u64)> {
        let mut rows: Vec<(String, u64)> =
            order.iter().map(|name| (name.clone(), self.bags.get(name).copied().unwrap_or(0))).collect();
        for (name, count) in &self.bags {
            if !order.contains(name) {
                rows.push((name.clone(), *count));
            }
        }
        rows
    }
}

/// Money per hour, from the money earned and the seconds it took. Zero for
/// less than a second, so the first moments of a run do not show a huge rate.
pub fn per_hour(money: u64, seconds: f64) -> u64 {
    if seconds < 1.0 {
        return 0;
    }
    (money as f64 * 3600.0 / seconds).round() as u64
}

/// A money amount as text: "$8,000".
pub fn money(value: u64) -> String {
    let digits = value.to_string();
    let mut out = String::from("$");
    for (i, c) in digits.chars().enumerate() {
        if i > 0 && (digits.len() - i) % 3 == 0 {
            out.push(',');
        }
        out.push(c);
    }
    out
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn recording_counts_the_bag_and_adds_its_value() {
        let mut t = Tally::default();
        t.record("Legendary", 8000);
        t.record("Normal", 4000);
        t.record("Legendary", 8000);
        assert_eq!(t.bags.get("Legendary"), Some(&2));
        assert_eq!(t.bags.get("Normal"), Some(&1));
        assert_eq!(t.total_bags(), 3);
        assert_eq!(t.money, 20_000);
    }

    #[test]
    fn rows_follow_the_kit_order_and_keep_zero_rows() {
        let mut t = Tally::default();
        t.record("Normal", 4000);
        t.record("Mystery", 0);
        let order = vec!["Legendary".to_string(), "Epic".to_string(), "Normal".to_string()];
        assert_eq!(
            t.rows(&order),
            vec![
                ("Legendary".to_string(), 0),
                ("Epic".to_string(), 0),
                ("Normal".to_string(), 1),
                ("Mystery".to_string(), 1),
            ]
        );
    }

    #[test]
    fn money_per_hour_is_money_over_the_time_run() {
        // 12,000 in half an hour is 24,000 an hour.
        assert_eq!(per_hour(12_000, 1800.0), 24_000);
        // Under a second gives nothing rather than a huge rate.
        assert_eq!(per_hour(8_000, 0.5), 0);
        assert_eq!(per_hour(0, 3600.0), 0);
    }

    #[test]
    fn money_has_thousands_separators() {
        assert_eq!(money(0), "$0");
        assert_eq!(money(950), "$950");
        assert_eq!(money(8_000), "$8,000");
        assert_eq!(money(1_234_567), "$1,234,567");
    }

    #[test]
    fn a_tally_saved_without_the_new_fields_loads_as_zero() {
        // Settings from before the stats were kept: no `lifetime` key at all.
        let t: Tally = serde_json::from_str("{}").expect("empty object loads");
        assert_eq!(t, Tally::default());
    }
}
