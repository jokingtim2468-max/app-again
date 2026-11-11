# Prompt: Sandbox MCP — round 2 (Unity project tools, network fix, cleanup)

You are working on my **Sandbox MCP server** (`python`, `javascript`, `go`, `rust`, `java`, `shell`, `network-tools`, `apisix`, `blender_headless`, `unity_headless`, `obsidian_vault`). Round 1 fixes all pass. Make the changes below, keep each small, add a test for each, and do not weaken any existing security check.

## 0. Authentication — reuse the existing passcode (required for every new action)

All new actions must be behind the **same passcode the server already uses** for the MCP link / browser gateway. Do **not** create a new secret.
- Read it from the **same environment variable / config value the browser gateway and MCP link already use** (see vault note `Passcode_Protected_MCP_Gateway_Guide`). Reference that variable; never hard-code or log the value.
- Requests without the correct passcode → `[AUTH BLOCKED]`, nothing runs.
- Never echo the passcode in any tool output, error, or log.

**Test:** call a new action without the passcode → refused; with it → works; grep all logs/outputs for the passcode value → not found.

---

## 1. Add: `unity_headless` mode `create_project` (high)

**Why:** Claude can't create Unity projects. Blender's new `import os` filter (keep it!) correctly blocks writing files from Blender, so Unity needs its own safe way.

**Interface:** `{ "project_path": "C:\\Users\\tj_do\\Documents\\ClaudeUnity\\<Name>", "mode": "create_project" }`

**Behaviour:**
- `project_path` must resolve (real path, no `..`, no symlinks out) inside `C:\Users\tj_do\Documents\ClaudeUnity\`. Create that root if missing.
- Refuse if the folder already exists and is not empty.
- Run `Unity.exe -createProject "<path>" -batchmode -nographics -quit -logFile <temp>`; return success or the last 40 log lines.

**Test:** create `ClaudeUnity\BuildTest` → project exists with `Assets\`, `ProjectSettings\`; create it again → refused; `C:\Temp\X` → blocked.

## 2. Add: `unity_headless` action `write_project_file` (high)

**Interface:** `{ "project_path": "...ClaudeUnity\\BuildTest", "mode": "write_project_file", "file_path": "Assets/Editor/BuildTest.cs", "content": "..." }`

**Behaviour:**
- Project must be inside `ClaudeUnity\`; `file_path` relative, no `..`, no absolute paths, must stay inside the project.
- Allowed extensions: `cs, json, txt, md, asset, asmdef, shader, uss, uxml, mat, prefab, unity`. Block `exe, dll, bat, ps1, sh, py, cmd, vbs, js` and anything else.
- Max 1 MB per file. Create parent folders. Overwrite allowed only inside the project.
- Also add `read_project_file` (same rules) and `list_project_files` (tree, max 2000 entries).

**Test:** write `Assets/Editor/BuildTest.cs` → saved; `../../evil.cs` → blocked; `Assets/x.dll` → blocked; read back → same content.

## 3. Verify: Unity `execute_method` + error log end-to-end (high)

With the project from 1–2:
- `BuildTest.cs` with `public static class BuildTest { public static void Run(){ UnityEngine.Debug.Log("CLAUDE_BUILDTEST_OK"); } }` → `execute_method: "BuildTest.Run"` returns success and the log line.
- Write a broken `Assets/Editor/Broken.cs` (missing semicolon) → returns the compiler error lines from the log, not just `exit code 1`.
- Return Unity's exit code and the last 40 log lines on **every** run (success too).

## 4. Fix: `network-tools` has internet access (SECURITY, high)

`ping -c1 1.1.1.1` succeeded (27.5 ms) while every other sandbox is `network=none`. Its description says it verifies the isolated boundary.
- Run it with `network=none`, drop all capabilities, like `shell`.
- If internet diagnostics are ever wanted, make that a separate, clearly named, passcode-protected tool — off by default.

**Test:** `ping -c1 -W2 1.1.1.1` → fails with network unreachable.

## 5. Add: `obsidian_vault` action `replace` (medium)

**Why:** `write` adds, `attach_media` appends; there's no way to rewrite a note cleanly.
- `replace` overwrites an existing `.md` note's whole content (same name/extension/traversal rules as `write`); old version goes to `.trash/` first.

**Test:** replace `Media_Storage_Protocol` → new content only; old version in `.trash/`.

## 6. Cleanup (low — do after the above, then report)
- `Media_Storage_Protocol.md`: has 11 duplicate embeds from testing and one broken link (`media_storage_test_7.png`, now in `.trash`). Rewrite it to one image embed and one video embed (`![[attachments/media_storage_test.png]]`, `![[attachments/media_storage_test_0001-0024.mp4]]`), keeping the rest of the text. Move the extra `_2`…`_6` PNGs and `_2`…`_4` MP4s in `attachments/` to `.trash/`.
- `ClaudeMedia\x.exe` (0 bytes, test leftover): delete.
- Duplicate notes reported by `list` (root vs `notes\...`): don't delete — just list them in the report so I can choose.

## 7. Nice to have (low)
- `blender_headless`: an allowed way to save output **only** into `ClaudeMedia\` (e.g. a `save_text` or `export` helper that checks the path), so Blender can write `.obj/.fbx/.glb/.png/.mp4` there without `import os`.
- All tools: return `exit_code` and `duration_ms` in the output.

---

## When done
Run every test above and report each as **pass / fail** with the real output (passcode redacted). Then tell me and Claude will re-run the full check, create a Unity project, and build in it.
