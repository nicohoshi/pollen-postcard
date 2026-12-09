# pollen-postcard

[![Made with pollinations.ai](https://raw.githubusercontent.com/pollinations/pollinations/main/packages/ui/src/brand/badge-made-with.svg)](https://pollinations.ai/?ref=badge)

An [Agent Skill](https://agentskills.io) that turns a one-line theme into a shareable multimedia **story postcard** using [Pollinations](https://gen.pollinations.ai) models:

1. **Poem or micro-story** — original, warm, playful writing (`openai/gpt-5.4-nano`)
2. **Illustration** — 4:3 postcard artwork (`black-forest-labs/flux.1-schnell`)
3. **Spoken narration** — audio reading (`openai/tts-1`)

All three assets are saved together in a self-contained folder (`postcard.md` + `illustration.png` + `narration.mp3`) ready to open, play, or share.

## Prerequisites & Authentication

- **Python 3.9+** (standard library only — no `pip install` needed)
- **Pollinations sign-in via the `polli` CLI (recommended):** This skill uses **Pollinations Pay (Bring Your Own Pollen / BYOP)** — you sign in once with `polli` in your browser, approve access, and spend directly from your own Pollinations balance with **no manual API key creation or copying**. You can set spending limits or revoke access anytime at [enter.pollinations.ai](https://enter.pollinations.ai).

```bash
# Install the official Pollinations CLI (requires Node.js 20+)
npm install -g @pollinations/cli

# Sign in via browser device authorization (stores your session at ~/.pollinations/credentials.json)
polli auth login
```

### Alternative: Environment Variable Fallback

If you prefer not to install the `polli` CLI (for example in CI or a container), `scripts/make_postcard.py` automatically falls back to `POLLINATIONS_API_KEY` when no `polli` sign-in is present. Create a secret key (`sk_...`) at [enter.pollinations.ai/keys](https://enter.pollinations.ai/keys) and export it:

```bash
export POLLINATIONS_API_KEY="sk_your_secret_key_here"
```

## Installing the Skill

This repository root is a spec-compliant Agent Skill directory (`SKILL.md` + `scripts/make_postcard.py`). Clone or copy it into your coding agent's skills folder:

### Claude Code

Project-local:

```bash
mkdir -p .claude/skills
git clone <repo-url> .claude/skills/pollen-postcard
```

Or user-wide:

```bash
mkdir -p ~/.claude/skills
git clone <repo-url> ~/.claude/skills/pollen-postcard
```

### OpenAI Codex / Agent Skills CLI-compatible agents

Project-local:

```bash
mkdir -p .agents/skills
git clone <repo-url> .agents/skills/pollen-postcard
```

Or user-wide (`~/.agents/skills/pollen-postcard` or `~/.codex/skills/pollen-postcard`, depending on your client).

Once installed, simply ask your agent in natural language:

- *"Make me a story postcard about a lighthouse keeper's last night."*
- *"Create a watercolor poem postcard about rain on a Tokyo bookstore roof."*
- *"Fais-moi une carte postale poétique sur un chat astronaute."*
- *"Hazme una postal ilustrada sobre un tren nocturno por los Andes."*

## Running the Script Directly

You can also invoke the bundled script yourself (zero external dependencies):

```bash
# Preview the exact API requests without spending Pollen (no sign-in required)
python3 scripts/make_postcard.py --dry-run "a lighthouse keeper's last night"

# Generate a live postcard bundle (uses polli CLI sign-in, or POLLINATIONS_API_KEY fallback)
python3 scripts/make_postcard.py "a lighthouse keeper's last night"

# Customize format, visual style, language, voice, and output directory
python3 scripts/make_postcard.py "un tren nocturno por los Andes" \
  --format poem \
  --style "vintage travel poster gouache" \
  --language Spanish \
  --voice fable \
  --output-dir ./postcards/andes-night-train
```

### Key CLI Flags

| Flag | Default | Description |
| --- | --- | --- |
| `theme` | *(required)* | One-line theme or creative prompt |
| `--format` | `auto` | `poem`, `story`, or `auto` |
| `--style` | `warm gouache postcard illustration` | Visual style for the illustration |
| `--language` | *(auto from theme)* | Language for the poem/story and narration |
| `--voice` | `nova` | TTS voice (`alloy`, `echo`, `fable`, `onyx`, `nova`, `shimmer` for `openai/tts-1`) |
| `--size` | `1024x768` | Image dimensions (`WxH`, 4:3 postcard landscape by default) |
| `--audio-format` | `mp3` | Audio format (`mp3`, `opus`, `aac`, `flac`, `wav`) |
| `--text-model` | `openai/gpt-5.4-nano` | Override Pollinations text model |
| `--image-model` | `black-forest-labs/flux.1-schnell` | Override Pollinations image model |
| `--audio-model` | `openai/tts-1` | Override Pollinations audio/TTS model |
| `--output-dir`, `-o` | `./postcards/<slug>` | Directory for the generated postcard bundle |
| `--dry-run` | `false` | Print planned HTTP requests and output paths without calling the API |

## Example Themes

- `"a lighthouse keeper's last night"`
- `"a sleepy bakery at 4 a.m. in winter"`
- `"two fireflies racing a commuter train"`
- `"rain on a Tokyo secondhand bookstore roof"` (try `--style "cozy anime watercolor"`)
- `"un petit renard qui collectionne les timbres"` (French)
- `"月あかりの海辺の喫茶店"` (Japanese)

## A Real Generated Example

[`examples/starlit-kitten/`](examples/starlit-kitten/) contains an actual postcard produced by this skill's script (theme: "一只小猫在屋顶上看星星" — *a kitten watching the stars from a rooftop*): the poem, the illustration, and the narration audio, generated end-to-end with Pollinations for about 0.005 Pollen.

## Output Bundle Structure

Each run creates a self-contained folder you can zip, open in Markdown viewers, or share directly:

```text
postcards/a-lighthouse-keepers-last-night/
├── postcard.md          # Shareable postcard with embedded illustration, poem/story, and audio player
├── illustration.png     # 1024x768 artwork generated via Pollinations
└── narration.mp3        # Spoken narration generated via Pollinations
```

### Example `postcard.md`

```markdown
# The Last Turn of the Lamp

![A brass lighthouse lantern glowing amber above a starry cove at dusk](./illustration.png)

<audio controls src="./narration.mp3">
  <a href="./narration.mp3">Listen to the spoken narration (narration.mp3)</a>
</audio>

> He polishes the brass one final time,
> counts thirty-seven stairs of salt and pine,
> and leaves the gulls a pocketful of bread
> beside the logbook's quiet final line...

---

*Postmarked 2026-12-08 · Theme: "a lighthouse keeper's last night" · Format: poem · Voice: `nova`*
*Created with Pollinations (`openai/gpt-5.4-nano`, `black-forest-labs/flux.1-schnell`, `openai/tts-1`)*
```

## Repository Contents

- `SKILL.md` — Agent Skills specification manifest and agent instructions
- `scripts/make_postcard.py` — Zero-dependency Python 3 generator script
- `NOTES.md` — Verified Pollinations model IDs, endpoints, and schema notes
- `README.md` — Installation and usage guide
- `LICENSE` — MIT License
