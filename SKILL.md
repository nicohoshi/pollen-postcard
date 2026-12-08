---
name: pollen-postcard
description: Turn a one-line theme or creative prompt into a shareable multimedia story postcard using Pollinations models—generating an original warm, playful poem or micro-story, a matching illustration, and spoken audio narration saved as a local bundle (postcard.md + image + audio). Use when the user asks to make a story postcard, illustrated poem, narrated micro-story, creative keepsake, or multimedia card from a theme in any language.
license: MIT
compatibility: Requires Python 3 (standard library only), network access to gen.pollinations.ai, and a POLLINATIONS_API_KEY secret key.
metadata:
  author: pollen-postcard
  version: "1.0.0"
---

# Pollen Postcard

Turn any one-line theme into a shareable multimedia **story postcard** powered by Pollinations:

1. **Text** — an original short poem or micro-story (`openai/gpt-5.4-nano` via `POST /v1/chat/completions`)
2. **Illustration** — custom 4:3 postcard artwork (`black-forest-labs/flux.1-schnell` via `POST /v1/images/generations`)
3. **Narration** — spoken audio reading (`openai/tts-1` via `POST /v1/audio/speech`)
4. **Bundle** — saved together in one folder as `postcard.md`, `illustration.png`, and `narration.mp3`

## When to use this skill

Use this skill when the user wants to turn a short idea, memory, mood, place, or prompt into a creative keepsake containing text, artwork, and voice narration—for example:

- *"Make me a story postcard about a lighthouse keeper's last night."*
- *"Turn 'rain on a Tokyo bookstore roof' into an illustrated poem with audio."*
- *"Fais-moi une carte postale poétique sur un chat astronaute."*
- *"Preview the Pollinations API calls for a postcard about a midnight bakery."*

## Inputs

Extract these from the user's message (only `theme` is required; use defaults for anything omitted):

| Input | CLI flag | Default | Notes |
| --- | --- | --- | --- |
| **Theme** | positional `theme` | *(required)* | One-line idea, scene, or prompt |
| **Format** | `--format` | `auto` | `poem`, `story`, or `auto` (lets the model pick whichever fits best) |
| **Art style** | `--style` | `warm gouache postcard illustration` | Any visual style (e.g., `vintage risograph`, `cozy watercolor`, `woodblock print`) |
| **Language** | `--language` | *(auto-detect from theme)* | Always set this to the user's language when they ask in a language other than English |
| **Voice** | `--voice` | `nova` | For `openai/tts-1`: `alloy`, `echo`, `fable`, `onyx`, `nova`, `shimmer` |
| **Output dir** | `--output-dir` | `./postcards/<slug>` | Folder where `postcard.md`, image, and audio are written |
| **Text model** | `--text-model` | `openai/gpt-5.4-nano` | Any text model from `https://gen.pollinations.ai/models` |
| **Image model** | `--image-model` | `black-forest-labs/flux.1-schnell` | Any image model supporting `/v1/images/generations` |
| **Audio model** | `--audio-model` | `openai/tts-1` | Any TTS model supporting `/v1/audio/speech` |
| **Dry run** | `--dry-run` | `false` | Prints the 3 planned requests without making API calls or spending Pollen |

## Creative tone & language rules

- **Warm and playful tone:** Keep the writing vivid, tender, and gently whimsical—like a real handwritten postcard sent by a thoughtful friend. Avoid stiff, generic, or overly melodramatic prose.
- **Match the user's language:** If the user asks in another language (for example French, Spanish, Japanese, German, or Portuguese), pass `--language "<Language>"` (e.g., `--language "French"` or `--language "Japanese"`) so the title, poem/micro-story, alt text, and spoken narration are all crafted naturally in that language. Keep the internal image-generation prompt in English for the sharpest visual fidelity (the script handles this automatically).
- **Clean artwork:** Ask for pure visual storytelling in the illustration—no overlaid text, watermarks, or postcard typography in the image itself.

## Available script

- **`scripts/make_postcard.py`** — Self-contained Python 3 script (standard library only, zero `pip` installs) that runs all three Pollinations API calls and writes the postcard bundle.

## Workflow

Follow these steps in order:

1. **Clarify only if the theme is missing.** If the user gave a theme (even a few words), proceed right away with sensible defaults instead of asking a questionnaire.
2. **Detect language and style cues.** If the user wrote in a non-English language or asked for a specific language, set `--language`. If they mentioned a visual medium or mood (e.g., *"watercolor"*, *"retro travel poster"*, *"pixel art"*), pass it to `--style`. If they asked specifically for a poem or a story, pass `--format poem` or `--format story`.
3. **Respect dry-run or missing credentials:**
   - If the user wants to preview the calls without spending Pollen, add `--dry-run`.
   - For a live run, `POLLINATIONS_API_KEY` must be set in the environment. If the script exits non-zero because `POLLINATIONS_API_KEY` is unset, surface its setup instructions clearly (get a secret `sk_` key at `https://enter.pollinations.ai` or via the `polli` CLI) and stop—never search the machine for keys or invent one.
4. **Run the generator script** from the skill root (or using its resolved path):
   ```bash
   python3 scripts/make_postcard.py "<theme>" \
     --format auto \
     --style "<style>" \
     --language "<language>" \
     --voice nova \
     --output-dir "<output-dir>"
   ```
   Omit `--language` if the user wrote in English and didn't request another language.
5. **Verify the output bundle.** Confirm that the output directory contains:
   - `postcard.md`
   - `illustration.png` (or matching image extension)
   - `narration.mp3` (or matching audio extension)
6. **Present the result warmly.** Reply in the user's language with:
   - The postcard title and full poem or micro-story read from `postcard.md`
   - The file paths to `postcard.md`, the illustration, and the audio narration
   - A brief friendly note that they can regenerate with a different `--style`, `--voice`, `--format`, or model if they want a remix

## Gotchas

- **Secret keys only:** Pollinations generation endpoints require a secret key (`sk_...`) via `POLLINATIONS_API_KEY`. Publishable App Keys (`pk_...`) return `401 Unauthorized`.
- **Voice compatibility:** The default voices (`alloy`, `echo`, `fable`, `onyx`, `nova`, `shimmer`) work with `openai/tts-1` and `openai/tts-1-hd`. If overriding `--audio-model` (for example to `microsoft/mai-voice-2.1` or `google/gemini-3.8-flash-tts`), pass a voice supported by that model from `https://gen.pollinations.ai/models`.
- **Preview safely:** Running `scripts/make_postcard.py --dry-run "<theme>"` makes zero network calls and works even without `POLLINATIONS_API_KEY`.
- **Model catalog details:** See `NOTES.md` for verified model IDs, pricing, and endpoint schemas.
