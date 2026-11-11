// Embeds the Polybot logo as the exe's icon (resource id 1): Explorer, desktop shortcut,
// Start menu, taskbar and window all use it.
fn main() {
    if std::env::var("CARGO_CFG_TARGET_OS").as_deref() == Ok("windows") {
        let mut res = winresource::WindowsResource::new();
        res.set_icon_with_id("../assets/polybot.ico", "1");
        res.set("ProductName", "Polybot");
        res.set("FileDescription", "Polybot");
        res.compile().expect("embed icon");
    }
}
