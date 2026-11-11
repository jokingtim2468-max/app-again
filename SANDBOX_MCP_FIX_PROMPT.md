# Prompt: Fix and extend the Sandbox_Pass MCP server

You are working on my **Sandbox_Pass MCP server** (the bridge that exposes `python`, `javascript`, `go`, `rust`, `java`, `shell`, `network-tools`, `apisix`, `blender_headless`, `unity_headless`, `obsidian_vault`). It was tested on 2026-11-11. Make the changes below, keep each one small, add a test for each, and do not change tools that already work (`python`, `javascript`, `rust`, `shell`, `blender_headless`).

---

## 1. Fix: `go`, `java`, `network-tools`, `apisix` never run (BUG, high priority)

**What happens:** each tool only passes a `code` string to the inner "Sandbox MCP" server (v0.1.0). The inner server needs named files, so every call fails before any code runs:

| Tool | Error returned |
|---|---|
| `go` | `-32603 go.mod file is required` |
| `java` | `-32603 main.java file is required` |
| `network-tools` | `-32603 main.sh file is required` |
| `apisix` | `-32603 main.sh file is required` |

It also leaks the raw JSON-RPC handshake (`{"jsonrpc":"2.0","id":1,...}`) into the output.

**Fix:** in the bridge, wrap `code` into the files the inner server expects before calling it (mirror how `python`/`rust`/`shell` already do it):
- `go` → `main.go` = code, plus a generated `go.mod` (`module sandbox\n\ngo 1.24\n`).
- `java` → `main.java` = code (and if the inner server compiles by class, also accept `Main.java`; find out which it uses).
- `network-tools`, `apisix` → `main.sh` = code.
- Return only the program's stdout/stderr, never the raw JSON-RPC lines.

**Acceptance tests:**
- `go`: `package main; import "fmt"; func main(){fmt.Println("go ok")}` → prints `go ok`.
- `java`: `public class Main { public static void main(String[] a){ System.out.println("java ok"); } }` → prints `java ok`.
- `network-tools`: `ping -c1 -W2 1.1.1.1` → runs and shows the network is blocked.
- `apisix`: `apisix version` → prints a version.

---

## 2. Fix: `obsidian_vault` write silently renames blocked files (BUG, medium)

**What happens:** writing `note_name: "evil.sh"` returned `Note 'evil.sh' successfully saved` but actually created `evil.sh.md`. The protection worked, but the message is misleading.

**Fix:** if the requested name has a non-`.md` extension, either refuse with a clear message (`[BLOCKED] only .md notes allowed; use attach_media for media`) or return the real saved name (`Saved as 'evil.sh.md'`). Refusing is preferred.

**Acceptance test:** write `evil.sh` → clear refusal or the real name in the reply; `Normal_Note` → still saves as `Normal_Note.md`.

---

## 3. Fix: `unity_headless` gives no reason on failure (IMPROVEMENT, medium)

**What happens:** a bad project path returns only `[ERROR] Unity batchmode failed with exit code 1`.

**Fix:** always run Unity with `-logFile <temp path>`, and on a non-zero exit return the last ~40 lines of that log. Also check the project path exists *before* launching Unity and return `[ERROR] project path not found: ...` if it doesn't. Keep `-batchmode -nographics -quit`.

**Acceptance test:** `project_path: C:\does\not\exist` → "project path not found" with no Unity launch; a real project with a compile error → the error lines from the log.

---

## 4. Add: `obsidian_vault` action `attach_media` (NEW FEATURE, high priority)

**Why:** the vault tool only writes text, so images/videos can't go into notes. Blender (running on the host) already saves media to `C:\Users\tj_do\Documents\ClaudeMedia\` — this action moves it into the vault and embeds it.

**Interface (add to the existing `action` enum):**
```json
{
  "action": "attach_media",
  "source_path": "C:\\Users\\tj_do\\Documents\\ClaudeMedia\\renders\\shot.png",
  "note_name": "My_Model_Note",
  "caption": "optional text placed under the embed"
}
```

**Behaviour:**
1. Resolve `source_path` to an absolute real path; it **must** be inside `C:\Users\tj_do\Documents\ClaudeMedia\` (reject `..`, symlinks out, other folders).
2. Extension allowlist: `png, jpg, jpeg, webp, gif, svg, mp4, webm, mov`. Reject everything else.
3. Size cap: 200 MB per file.
4. Copy (don't move) into `<vault>\attachments\`. If the name exists, add `_2`, `_3`… rather than overwrite.
5. Append `![[attachments/<file>]]` (plus caption line if given) to the note; create the note with YAML frontmatter if it doesn't exist.
6. Reply with the saved file name and the exact embed text.

**Acceptance tests:**
- Attach `ClaudeMedia\renders\media_storage_test.png` to `Media_Storage_Protocol` → file in `attachments\`, embed appended, image visible in Obsidian.
- Same for `ClaudeMedia\videos\media_storage_test_0001-0024.mp4` → video plays in the note.
- `source_path: C:\Windows\win.ini` → rejected (outside ClaudeMedia).
- `source_path: ...\ClaudeMedia\x.exe` → rejected (extension).
- Attaching the same file twice → second copy named `_2`, nothing overwritten.

---

## 5. Add: `obsidian_vault` action `delete` (NEW FEATURE, low priority)

**Why:** test notes can't be removed by Claude. Currently left behind: `Sandbox_MCP_Write_Test.md`, `evil.sh.md`.

**Behaviour:** delete one `.md` note (or one file in `attachments\`) by name. Move it to the vault's `.trash\` folder instead of permanently deleting. Same path-traversal protection as `read`.

**Acceptance test:** delete `Sandbox_MCP_Write_Test` → file in `.trash\`, gone from `list`.

---

## 6. Optional cleanup (low)
- `blender_headless`: the BlenderMCP add-on prints `cannot start server in background mode` on every run. Launch headless Blender with `--factory-startup` or disable that add-on when `--background` is set.
- `obsidian_vault list`: duplicate notes exist at the root and under `notes\...` (e.g. `Claude_Connectors_Zero_SignIn_Guide`, `Secure_AI_MCP_Gateway_Architecture`). Don't auto-delete; just report them.

---

## When done
Run every acceptance test above and report each as **pass / fail** with its actual output. Then I will re-run the full tool check from Claude.
