# inkpuppet step-by-step — personal reference

Your workflow for making one real inkpuppet video. One chat. The skill drives everything.

## The entire workflow (OpenCode-adapted)

**1.** Find a reference video on YouTube in the animation style you want. Screen-record 30-90 seconds of it as `reference.mp4`. (You're copying the drawing style, lighting, and motion feel — not the characters or story.)

**2.** In OpenCode, ensure this skill is installed at `.opencode/skills/inkpuppet-doc/`. Load it when prompted/requested.

**3.** Attach `reference.mp4` in chat. Say *"use the inkpuppet-doc skill"*.

**4.** The skill takes over from here. It will:

   - Prompt you to drop the reference (done — already attached).
   - Analyze the animation style silently.
   - Offer two paths: exact-copy (declined — plagiarism risk) or use-the-animation-style-with-original-content.
   - Ask whether you have a script, or an idea.
   - If idea: ask for the idea, then the duration (30 s / 1 min / 2 min / 3 min / 5 min / 10 min / custom).
   - Write a script in the 4-act structure, auto-scored against the prose-craft rubric, rewritten once if below 8/10.
   - Show you the script and ask **"go"** or specific edits.
   - Design the visual flow (one shot per line, max 5 s hold, camera move on every non-card shot).
   - Show you the shot plan and ask **"render"** or specific edits.
   - Render stills first, show a contact sheet, ask for approval.
   - Render all shots, concat them, synthesize the music bed + SFX, mix voices (generated invisibly or from voices you dropped in), master to -14 LUFS.
   - Deliver `final.mp4`.

**5.** Watch the video. Any shot wrong? Tell the skill *"re-render shot 7 with LUSTIG's arm `gesture` not `present`"* — it re-renders just that shot and splices it in, no full re-render needed.

**6.** When you're happy, upload.

## If the script needs another polish pass

Step 4 pauses on "go or edit". If the draft isn't quite right:

- Copy the script.
- Paste it into a separate chat/assistant session for focused rewrite.
- Ask for a 10-point rubric score and a rewrite to 10/10.
- Paste the polished version back into this OpenCode chat: *"here's the updated script, use this instead."*
- Skill proceeds with the new version.

This off-chat polish round is optional. The skill's built-in self-check gets most scripts to 8-9 on the first pass.

## If you want to supply your own voices

Before starting the render flow, make a `voices/` folder containing one `<line_id>.wav` per line (e.g. `voices/n1.wav`, `voices/l1.wav`). Generate the files in your preferred TTS tool and place the folder in the project/skill working directory.

The skill detects the folder and uses those files instead of generating voices itself. It won't mention which tool made them.

If you skip this step, the skill generates voices automatically — you don't need to do anything.

## Common fixes

| Problem | Fix |
|---|---|
| "Script sounds dry" | *"Rewrite with more sensory detail — one physical image per sentence."* |
| "Too many stats stacked" | *"Split that sentence — max two stats per sentence."* |
| "Character has no face" | *"Shot 5 — mouth is missing, set `mouth: smirk`."* |
| "Scene look wrong" | *"Office_wide — lamp should be on the desk, not the floor."* |
| "Style extract didn't match reference" | *"Ink_width in the profile is too thick, drop to 4. Re-render."* |
| "Audio clips are peaky" | Skill normalizes to -14 LUFS. If it's still loud in your player, your player's auto-gain is off — upload to YouTube, it'll normalize. |
| "A specific shot is too long" | Linter should've caught it. Tell the skill *"shot 8 — shorten to 4 seconds."* |

## Stop conditions

Don't proceed past a step if:

- Script's word count is outside the duration range.
- Script's self-score is below 7.0 and the skill didn't catch it (ask the skill to re-score).
- Shot plan has any shot > 5 s (linter should catch it).
- Any shot in the plan has no `camera` field (linter should catch it).
- Contact sheet shows obviously broken characters.
- Final mix level feels off in your own player.

Each is cheaper to fix now than after a full re-render.

## That's it

The whole workflow is ~45 minutes end to end for a 2-minute video, and most of that is the render running in the background while you do something else. Script + flow approval are maybe 10 minutes of your active attention.
