---
id: emoji-announcements
name: "Emoji announcements"
description: "Discord and Telegram announcement style: hook line, emoji bullets, bold CTA, hashtags, emoji budget, and platform markdown rules."
default: true
---

# Emoji announcements (Discord and Telegram)

Announcements are read on a phone in a feed. Make the first line do the work.

## Layout
1. Hook line with 1-2 emojis. Under 90 characters.
2. Blank line.
3. One to three short paragraphs (1-2 sentences each).
4. Optional bullet list with emoji bullets (2-4 items).
5. Bold call to action on its own line.
6. Hashtag line (2-4 tags).

## Emoji budget
- Total 3 to 8 emojis per announcement. Count them before sending.
- Use emojis as signposts (a game icon, a bullet, a date marker), not decoration on every word.
- Never use emojis to imply false things (fire emoji on a fake stat).

## Platform markdown
- Discord: **bold**, *italic*, __underline__, ~~strike~~, `code`. Links: plain URLs are fine. Avoid headings (#) in announcements; use bold lines instead.
- Telegram, HTML mode (recommended): <b>bold</b>, <i>italic</i>, <a href="URL">text</a>. Escape &, <, > as &amp; &lt; &gt;.
- Telegram, MarkdownV2 (if the bot is set to it): escape these characters with a backslash outside code: _ * [ ] ( ) ~ ` > # + - = | { } . ! . Example: "Monkee Mystery v0\.2 is out\!" If unsure, use plain text.
- Keep the same text for both platforms when possible; only swap the bold syntax.

## Examples: templates

New partner:
"🤝 New partner: {{partner_name}}!
We're teaming up with {{partner_name}} to bring you {{game}} first.
• {{benefit_1}}
• {{benefit_2}}
**Go say hi: {{partner_link}}**
#indiegames #mysterygame"

Devlog update:
"🛠️ Devlog: {{headline}}
{{one_paragraph_of_what_changed}}
🔍 What's next: {{next_item}}
**Read the full devlog: {{link}}**
#gamedev #{{game_hashtag}}"

Playtest signup:
"🕵️ Playtest signups are open for {{game}}!
• Slots: {{count}} (first come, first served)
• You'll get: a build a week early
• You'll give: honest notes in our feedback channel
**Sign up: {{form_link}}**
#playtest #indiegames"

Trailer drop:
"🎬 The trailer is here.
{{game}} shows its first case. Watch it once with the lights on. Then again with them off.
**Watch now: {{youtube_link}}**
#mysterygame #horror"

Giveaway (only if real: prizes exist, rules are published, the draw date is set):
"🎁 Giveaway time! {{prize}} for one winner.
• Enter: {{entry_method}}
• Draw: {{date}} at {{time_zone}}
• Rules: {{rules_link}}
**Enter before {{date}}**
#giveaway #indiegames"

## Checklist
- Hook line under 90 characters with 1-2 emojis.
- 3-8 emojis total.
- One bold CTA with a real link.
- No invented stats, dates or prizes.
- Platform markdown matches the target.
