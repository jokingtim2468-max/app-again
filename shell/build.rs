//! Embeds the app icon in CalloutMaster.exe, so Explorer, the desktop shortcut, the Start menu,
//! the taskbar and Alt+Tab all show it.
fn main() {
    println!("cargo:rerun-if-changed=icons/app.ico");
    #[cfg(windows)]
    {
        let mut res = winresource::WindowsResource::new();
        res.set_icon("icons/app.ico");
        res.set("ProductName", "Callout Master");
        res.set("FileDescription", "Callout Master");
        res.compile().expect("embed the app icon");
    }
}
