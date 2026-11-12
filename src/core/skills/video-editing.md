---
id: video-editing
name: "Video editing craft"
description: "Editing rules for turning raw game recordings into short posts: hooks, cuts, punch-ins, captions, beat sync, platform specs and VR footage fixes."
default: false
---

# Video editing craft for game clips

Use these rules when planning or judging an edit of a raw gameplay recording (Monkee Mystery: legless monkeys swinging on their arms). The editor applies them; the owner can read them to check a plan.

## Hook in 1.5 seconds
- The strongest moment goes first. Show the peak (a fall, a long swing, a near miss) in the first 1.5 s, then play the setup it needs in the body.
- The hook text names what is on screen and claims nothing the clip does not show.
  - Good: "Arms only. No legs. Watch this."
  - Weak: "Best game ever" (no moment, no claim the viewer can check).

## Cut on action
- Cut on movement: a swing begins, a hand lets go, a landing lands. Never cut in the middle of a still frame.
- J and L cuts (audio leading or trailing the picture) are not produced by this editor; cut both picture and sound together.
- Slow down right before the hit (speed 0.5 for about 0.5 s) and speed up on plain travel (1.5x). Speed changes help only when the motion is clear.

## Punch-ins
- Zoom in on peaks, not on every cut. At most 3 punch-ins per 15 seconds. More than that feels frantic and tires the eye.
- A punch-in starts about 20 percent above the hold level and eases to it over 0.3 s.

## Captions
- 1 to 4 words per caption, on screen for the length of one shot.
  - Good: "No legs now"
  - Too long: "The monkeys are swinging on their arms with no legs at all"
- Keep captions out of the bottom 25 percent on vertical video (TikTok and Shorts put their own buttons and music bar there) and inside the side margins.
- Typewriter captions suit mystery and story styles; pop captions suit hype, meme and arcade styles.

## Beat sync
- Put cuts on the beat of the music bed. A cut within 0.12 s of a beat is moved onto it.
- Ducking: the music drops under game audio and commentary, so the speech stays clear.
- Loudness target for posts: -14 LUFS integrated, true peak -1.5 dBTP.

## Platform specifics
- TikTok and YouTube Shorts: 9:16, 1080x1920, 15 to 45 s. Aim near 30 s. The first frame must already show motion.
- YouTube (long form cut): 16:9, 1920x1080, 60 to 120 s. Allow a slower first 5 seconds only if the hook is still in the first 1.5 s.
- Discord clip: 16:9, 1280x720, up to 30 s. Keep the file small for a 25 MB attachment limit.
- 9:16 from a 16:9 recording: the crop follows the focus point (left, center, right, or a pan between two points). Pan slowly; do not jump.

## VR footage (Unity mirror captures)
- A VR mirror capture often shows the eye-mirror distortion along the edges, or two eye views side by side. Crop it away before editing, so only the clean view remains. The editor takes this as a crop rectangle (x, y, w, h as fractions of the frame).
- Handheld VR is shaky. Stabilize with deshake before the crop. Use it sparingly: it adds a little latency and crops the edges.
- A square capture (1:1) fits 9:16 with a centred crop, and 16:9 needs a bit of letterboxing or a wider crop. Check the framing on the hook frame first.

## Checks before posting
- The hook frame reads without sound (many viewers start muted).
- No dead air: every shot shows movement or sound. A 1-second still is dead air.
- The end card is short (1 to 2.5 s) and names the game.
- The edit length is inside the platform range.

## Examples
- Mystery Noir, 30 s, 9:16: a swing that nearly fails opens the edit (hook: "Did it make it?"), two slow shots with typewriter captions, a riser into the landing, a ding on the end card.
- Hype Montage, 25 s, 9:16: 0.9 s shots cut on the beat, pop captions in capitals ("NO LEGS"), a flash cut on the biggest hit, the 1.5x speed-up on travel, a 2 s end card.
- Cozy Chill, 45 s, 9:16: 3.6 s shots over a soft lo-fi bed, no punch-ins, one line of lower caption per shot, a whip cut between two calm swings.
- VR mirror capture (square, handheld): crop the mirror edges to the clean view, deshake once, then cut to 9:16 with a center crop that follows the monkey with a slow pan.
