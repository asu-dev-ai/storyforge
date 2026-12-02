# storyforge tutorial step-by-step — YouTube recording workflow

Modelled on the aivxer tutorial pattern. One chat with OpenCode. The viewer never sees ChatGPT, never sees ElevenLabs. The whole magic is: find a reference on YouTube, paste it to Claude, answer four questions, get an animated video back.

Everything the skill does under the hood — extract_style, prose-craft rubric, Kokoro / ElevenLabs voice, linter — happens silently while you narrate.

## TARGET: 14-18 MINUTES OF FINISHED VIDEO

| Segment | Length | Notes |
|---|---|---|
| Hook | — | **You handle this separately. Not in this doc.** |
| **Intro on tape** | 1:30-2:00 | "Today I'm going to show you…" — long engaging explainer |
| **Find the reference on YouTube** | 2:00-3:00 | Open YouTube, show the exploding channel, download a clip |
| Setup (install plugin) | 0:30 | Drag in the plugin zip |
| Upload reference + start skill | 0:30 | Drag in the clip, say "use storyforge" |
| Watch skill drive the conversation | 2:00-3:00 | Read Claude's prompts aloud, reply |
| Script review | 0:30-1:00 | Read the script aloud, approve or push for a polish |
| Visual flow review | 0:30 | Scan the shot plan |
| **First render + narrated explanation** | 3:00 | Claude runs; you fill air with what Claude is doing under the hood |
| Review + "insult Claude" | 1:00 | Play result, point out what's not right |
| **Second render + continued narration** | 2:00 | Re-render + more filler |
| Final review | 1:00 | Play the whole polished video end to end |
| Wrap + CTA | 1:00 | Direct CTA |

Total: 14-18 minutes of finished tape. The two new segments up front (intro + find-reference) are what make this feel like a complete tutorial instead of a demo.

---

## THE HOOK

You handle this on your own, not in this doc. Classic stop-scroll opening — could be a shot of the finished animated video over the opening line *"I didn't open After Effects. I didn't touch a video generator. Claude did every frame of this — code, voice, music, mix — and I'll show you exactly how."* Record it separately and your editor stitches it on at the top.

---

## SEGMENT 1 — INTRO ON TAPE (1:30-2:00)

**Talk directly to camera.** Explain what you're going to do without giving away the ending. Long-form, warm, conversational. This is where the viewer decides whether to stay for 15 minutes.

**Script you can adapt (riff on this — don't read it word for word):**

> "Alright. So I'm going to show you something today that I genuinely think is wild. We're going to make an animated video — the kind of thing that normally takes a studio of animators weeks to put together — and we're going to do it in one chat with Claude. No After Effects. No Blender. No paid AI video generator. One tool. One conversation.
>
> Here's how it works. I'm going to go on YouTube in a second, and I'm going to find a channel that's been absolutely exploding — the kind of channel that has, you know, a few thousand subscribers but videos pulling millions of views, because the animation style is just that clean. I'm going to download one of their videos. Not to steal it. Not to copy it. I'm going to hand it to Claude and say: 'copy the animation style. The outlines, the lighting, the motion feel. Not the characters. Not the story. Just the style. Then make me a completely original video on a topic I'll give you.'
>
> And Claude's going to do it. The whole thing. It's going to analyse the reference. It's going to write the script. It's going to design every single shot. It's going to render the characters. It's going to generate the voice. It's going to mix the music. I'm literally just going to sit here, answer four or five questions, and watch it happen.
>
> At the end I'm going to drop the plugin in the description, totally free, so you can do the exact same thing on any reference you want. History channels. Business channels. True crime. Whatever niche you're in. Don't skip ahead — because if you skip ahead you're going to miss the one or two parts where you have to give Claude a nudge to get the output right. Stick with me and I'll show you the whole thing, start to finish."

**Tone notes:**
- Warm, not hyped. You're telling a friend about something cool, not pitching a course.
- Don't say "million dollar workflow" or "this will change your life" — people tune that out instantly.
- Do say specifically what the viewer gets and when (the free plugin in the description).

---

## SEGMENT 2 — FIND THE REFERENCE ON YOUTUBE (2:00-3:00)

**Screen-record this whole part.** This segment makes the tutorial feel real — you're not using some curated asset, you're grabbing a reference off YouTube like any viewer could.

**On camera, in order:**

**2a. Open YouTube in a fresh tab.** Search for the kind of animation style you want to clone. Examples:

- *"animated history explainer"* — pulls channels like Paper Billions, Kings and Generals, The Infographics Show
- *"animated money story"* — pulls business-storytelling channels
- *"animated true crime"* — pulls dark-aesthetic story channels
- *"2D explainer animation"* — more general

Pick whatever matches the aesthetic you want.

**2b. Scroll until you find a channel that caught your eye.** Something recent, clean animation, consistent style. Click into the channel.

**2c. Narrate what you're looking for on camera:**

> "OK so this channel — you can see here — [point out visible numbers on the channel page]:"
>
> - **If the channel has an asymmetry worth showing** (small subscriber count + huge view counts, e.g. 5K subs with videos pulling 500K+ views), hover your cursor over the subscribe count and over a few of the most-viewed thumbnails. Say: *"Look at that. Only a few thousand subscribers but this video right here — three million views. This video — a million and a half. That's a sign of a channel where the ANIMATION STYLE is doing the work, not the audience size. Which is exactly what I want to copy."*
>
> - **If the asymmetry isn't dramatic** or the channel is already huge, just describe the style on camera: *"This channel makes these clean flat-shaded 2D videos about [topic]. Thousands of videos in this format, millions of views, the style is really distinctive — you can see the thick outlines, the moody lighting, the snappy character movements. That's what I want."*
>
> - **Either way, be honest about what you're doing.** You're copying animation grammar (public technique), not copying their actual videos. The ethical line is: *"I'm going to copy how it looks and moves. I'm NOT going to copy any character they created or any story they wrote. Those will all be original."*

**2d. Click into a specific video.** Pick one that's **60-90 seconds** if possible — long enough to extract 8 varied style frames, short enough to download quickly. Avoid videos that are mostly text / UI / stock footage; pick one that's character- and scene-heavy because that's what extract-style measures.

**2e. Copy the video URL.** Address bar → Ctrl/Cmd+C.

**2f. Open a YouTube downloader in another tab.** Any free one you trust works — there are dozens, pick whichever is current and safe in your region. (Deliberately don't name a specific one on camera; they come and go, and some get flagged by browsers over time.)

> "I'm going to use a YouTube downloader — any free one works, pick one you trust. I'm not going to name a specific one because they come and go. Grab whatever's current."

**2g. Paste the URL. Download the MP4** at 720p or higher (NOT 1080p — that's unnecessarily large for an 8-frame style analysis, and larger files take longer to upload to OpenCode).

**2h. Rename the downloaded file** to `reference.mp4` and save it to your project folder on your desktop.

> "Alright. I've got my reference. This is what we're copying the style from. Let's go to Claude."

---

## SEGMENT 3 — SETUP (0:30)

**On camera:**

Open OpenCode in the browser. Blank chat.

Drag `storyforge.plugin.zip` into the chat.

> "First — I'm installing the plugin. One zip file, goes straight into OpenCode."

Type: `install this plugin`

Wait for "plugin installed" confirmation.

---

## SEGMENT 4 — UPLOAD REFERENCE + START THE SKILL (0:30)

**On camera:**

Drag your `reference.mp4` into the chat.

> "This is the video we downloaded a minute ago. I'm telling Claude to use the storyforge skill."

Type: `use the storyforge skill`

---

## SEGMENT 5 — WATCH THE SKILL DRIVE (2:00-3:00)

Claude's first message will be something like:

> *Yo. Drop the reference video you want me to copy the animation style from.*

Reference is already attached, so Claude starts analysing immediately.

**You narrate while Claude works (motion graphics fill the visual):**

> "Right now Claude is running extract-style. It's pulling 8 frames from the reference with ffmpeg — spaced evenly across the clip. Then it's analysing them — top colours, outline thickness, lighting mood, motion snap. Then Claude itself opens every frame and refines what the script measured — stuff a Python script can't figure out alone, like how big the character heads are or how quick the lip sync should feel."

Claude's next message:

> *Got the animation style locked in. Two options: (a) generate the EXACT same video, (b) use the animation style with your own content. Which?*

**Read it aloud, respond:**

> "I'm not going to clone the reference — that's plagiarism. I want option (b) — use the style, my own story."

Type: `b`

Claude asks:

> *Original story in this animation style. Do you have a script, or an idea?*

**You:**

> "I've got an idea. I want to make a video about [pick a specific topic — history / business / true crime / tech story]. Something with 2-3 characters and a counter-intuitive twist."

Type: `I have an idea — [YOUR TOPIC]`

Claude asks for the duration.

**You:**

> "Let's go two minutes. Long enough to tell a real story, short enough that the render finishes before this segment ends."

Type: `2 minutes`

Claude writes the script. Shows it formatted with speaker tags.

---

## SEGMENT 6 — SCRIPT REVIEW (0:30-1:00)

**Read the script aloud on camera.** Point out:

> "Look at this — hooks the viewer in the first sentence with a specific date and a specific person. Dialogue lines are short, 5-7 words. Characters have distinct voices. Chapter cards break the story into acts. And the last sentence is a thumbnail-quote — works pulled out of context."

If the script is 9-10/10 on your read:

> "That's shipping. Let me approve it."

Type: `go`

If you want to inject tutorial drama with a polish round:

> "This is at about eight. Let me push it to a ten off-camera."

Cut to motion graphics — editor can show the script floating with highlights or a quick "refining…" overlay. Then:

> "OK, polished. Pasting it back."

Paste the polished script. Say: `use this version instead`.

---

## SEGMENT 7 — VISUAL FLOW REVIEW (0:30)

Claude designs the shot plan. Shows it.

**Read a few lines aloud:**

> "Here's what I love about this — every shot has a camera move. Push, pan, rotate, zoom. No static shots. Chapter cards break up the acts. And nothing holds longer than 5 seconds, so the pacing never drags."

Type: `render`

---

## SEGMENT 8 — FIRST RENDER + NARRATED EXPLANATION (3:00)

Claude kicks off the render. Progress messages scroll in the terminal.

**This is the longest narration block — fill the dead air while the render runs. Motion graphics show the character puppet being drawn, light pools punching through darkness, mouths tracking the voice.**

Script for this block (pad or trim to match actual render time):

> "OK so right now Claude is doing something kind of wild. For every frame of this video — 30 frames per second, so 3,600 frames for a two-minute video — Claude is drawing everything from scratch using a library called skia-python. Every character outline, every lamp, every window, every red circle — code. Not AI video. Not stable diffusion. Code.
>
> This matters because AI video generators like Runway or Sora give you something that looks cinematic for three seconds then starts morphing. Hands warp. Faces shift. Logos melt. That's because they're generating pixels and guessing at consistency between frames. storyforge doesn't guess. Every frame is drawn deterministically from a scene description. A character in frame 100 and frame 101 is drawn by the same function with the same parameters — so the lip sync lands exactly, the arms don't swap shoulders, the outlines stay sharp.
>
> The night lighting — see that warm pool from the banker lamp, the window spill from the city skyline — that's also code. Claude multiplies a navy darkness over everything, then punches soft holes where light sources live. Then adds additive glow for the bulb itself. Then runs a bloom pass to soften the brights. Same approach a real compositor would use in After Effects, but automated.
>
> Right now it's running the linter — making sure no shot holds longer than 5 seconds, every shot has a camera move, caption numbers match the script. That one's prevented about a dozen embarrassing videos for me.
>
> Audio bed is being synthesized in numpy from first principles — A minor at 104 BPM, walking bass, accordion chords, soft vibes motif. And the mix is sidechain-ducking the music under the voice and loudnormalizing to minus 14 LUFS, which is YouTube's reference level — so the moment you upload, the volume is right."

As the render finishes, cut to the result.

---

## SEGMENT 9 — FIRST REVIEW + "INSULT CLAUDE" (1:00)

Play the first render end to end. Pause it.

**On camera, point out what's not quite right:** (pick a real critique — don't fake it; common ones: character expressions could be sharper, lamp pool is too narrow, chapter card typography is too small, polaroid tilt feels off)

> "That's… not bad. But it's not where I want it. The character faces feel flat on the dialogue shots. And the polaroid ending — the ring is too tight around the character. Let me tell Claude."

Type something like: `shot 5 and shot 11 — give LUSTIG half-lid eyes instead of dot. polaroid ending — widen the red ring by 20%.`

---

## SEGMENT 10 — SECOND RENDER + CONTINUED NARRATION (2:00)

Claude re-renders JUST the affected shots (not the whole video).

**Narrate while it runs:**

> "This is the part people miss about this workflow. I'm not re-rendering 3,600 frames. Claude is only re-rendering the shots I changed — maybe 150 frames. It takes 30 seconds, not 20 minutes. That's because every shot is its own MP4 file under the hood, and Claude is splicing the new versions back into the full video with the concat demuxer — lossless, no re-encode. So iteration is cheap. If a hundred things are wrong, I fix a hundred things in five minutes, not five hours."

---

## SEGMENT 11 — FINAL REVIEW (1:00)

Play the final version end to end on camera.

> "Here's the final. Not perfect — I could tweak this for another hour if I wanted. But it's at the level I'd ship. And honestly, it took me twenty minutes of actual attention. The rest was render time happening in the background. And the whole thing started with one YouTube video I downloaded ten minutes ago."

---

## SEGMENT 12 — WRAP + CTA (1:00)

Recap in one breath:

> "So — the whole stack: one plugin, one chat, one reference video off YouTube. I didn't write a line of code. I didn't open an editing app. I didn't touch a voice generator. Claude did every single step, from analysing the reference style to rendering the final audio-mastered MP4.
>
> And it's all free. The plugin is in the description. Totally free. Grab it, drop it into OpenCode, show it a reference video from any animation channel you like, and make your own.
>
> If you want to see me build another plugin for a completely different style, subscribe and comment the word **storyforge** — I'll see every one of those.
>
> See you in the next one."

---

## CONSTRAINTS WHILE RECORDING

- **Never mention ChatGPT.** The whole workflow stays inside OpenCode.
- **Never mention ElevenLabs or Kokoro by name.** If voices come up at all, say "Claude is generating the voiceover now."
- **Never name a specific YouTube downloader on tape.** They come and go; naming one dates the video fast.
- **Never mention paid subscriptions.** Everything shown should look free.
- **Fill dead air during render.** 2-3 minutes of narration about what Claude is doing under the hood. Motion graphics cover the visual.
- **Show the iteration.** The "it's not perfect, let me fix it" cycle is what proves this isn't a one-shot gimmick.
- **Don't fabricate view counts.** If the reference channel's numbers aren't impressive, skip that beat — just describe the style on camera. Making up stats is the fastest way to lose a viewer's trust.
- **End on a strong CTA.** Not polite. Direct.

---

## PREP CHECKLIST BEFORE RECORDING

- [ ] Reference channel picked (ideally one with a visible sub/view asymmetry — makes the "look at this" beat land).
- [ ] Reference video URL ready in a note so you don't fumble on tape finding it.
- [ ] A YouTube downloader you've tested and trust, open in a browser tab.
- [ ] `storyforge.plugin.zip` in your downloads folder.
- [ ] Topic idea picked (2-3 sentences, character-driven, counter-intuitive twist).
- [ ] If pre-generating voices: ElevenLabs session ready with the voices you'll use. (Won't show on camera.)
- [ ] OpenCode browser tab open with a blank chat.
- [ ] Narration script for the 3-minute render filler printed or on second monitor.
- [ ] Hook recorded separately (not covered in this doc).

---

## IF SOMETHING GOES WRONG MID-RECORDING

- **The YouTube downloader fails or is region-blocked:** have a backup downloader bookmarked. If BOTH fail, cut and restart with the reference already downloaded off-camera, pretend step 2g worked seamlessly.
- **OpenCode errors out:** stop the camera. Fix the issue off-screen. Resume with a smooth cut. Don't show the error.
- **Render takes much longer than expected:** your "what Claude is doing" narration is the safety net. Have 2-3 extra minutes of fallback content ready.
- **The first render is actually great (no visible flaws to critique):** manufacture a smaller critique anyway — "I want the chapter cards slightly bigger" — to keep the iteration pattern intact. Viewers expect to see the "oh it's not perfect, let me fix it" moment. If you skip it, the workflow looks too good to be true and they stop believing it.
- **The second render is still flawed:** this is fine. Do a third. The iteration IS the content.
- **You accidentally mention ChatGPT or ElevenLabs on tape:** cut it in post. Nothing fatal; just don't let it stay in the final cut.
