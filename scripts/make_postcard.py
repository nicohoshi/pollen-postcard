#!/usr/bin/env python3
"""Generate a multimedia story postcard using Pollinations models.

Creates a shareable local bundle containing:
  - postcard.md       (title, poem or micro-story, embedded artwork & audio)
  - illustration.png  (4:3 postcard artwork via /v1/images/generations)
  - narration.mp3     (spoken narration via /v1/audio/speech)

Uses Python 3 standard library ONLY (no external packages required).
"""

from __future__ import annotations

import argparse
import base64
import datetime as dt
import json
import os
import re
import sys
import unicodedata
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

API_BASE = "https://gen.pollinations.ai"
TEXT_ENDPOINT = f"{API_BASE}/v1/chat/completions"
IMAGE_ENDPOINT = f"{API_BASE}/v1/images/generations"
AUDIO_ENDPOINT = f"{API_BASE}/v1/audio/speech"

DEFAULT_TEXT_MODEL = "openai/gpt-5.4-nano"
DEFAULT_IMAGE_MODEL = "black-forest-labs/flux.1-schnell"
DEFAULT_AUDIO_MODEL = "openai/tts-1"
DEFAULT_VOICE = "nova"
DEFAULT_STYLE = "warm gouache postcard illustration"
DEFAULT_SIZE = "1024x768"
DEFAULT_IMAGE_FORMAT = "png"
DEFAULT_AUDIO_FORMAT = "mp3"
DEFAULT_TIMEOUT = 120

USER_AGENT = "pollen-postcard/1.0.0 (+https://agentskills.io)"

POLLI_CREDENTIALS_REL_PATH = Path(".pollinations") / "credentials.json"
AUTH_SOURCE_POLLI = "polli CLI sign-in"
AUTH_SOURCE_ENV = "POLLINATIONS_API_KEY env var"
AUTH_SOURCE_NONE = "none"

MEDIA_TYPE_TO_EXT = {
    "image/png": "png",
    "image/jpeg": "jpg",
    "image/jpg": "jpg",
    "image/webp": "webp",
    "image/gif": "gif",
    "image/svg+xml": "svg",
}


class PostcardError(Exception):
    """Readable error raised when configuration or API calls fail."""


def slugify(text: str, max_len: int = 48) -> str:
    """Create a filesystem-safe directory slug from a theme."""
    normalized = unicodedata.normalize("NFKD", text)
    cleaned = normalized.replace("'", "").replace("\u2019", "")
    ascii_text = cleaned.encode("ascii", "ignore").decode("ascii").lower()
    slug = re.sub(r"[^a-z0-9]+", "-", ascii_text).strip("-")
    if len(slug) > max_len:
        slug = slug[:max_len].rstrip("-")
    if not slug:
        stamp = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%d-%H%M%S")
        slug = f"postcard-{stamp}"
    return slug


def validate_size(size: str) -> str:
    """Validate WxH image dimension strings such as 1024x768."""
    match = re.fullmatch(r"(\d+)x(\d+)", size.strip().lower())
    if not match:
        raise argparse.ArgumentTypeError(
            f"Invalid --size {size!r}. Expected WIDTHxHEIGHT (for example, 1024x768)."
        )
    width, height = int(match.group(1)), int(match.group(2))
    if width < 64 or height < 64 or width > 8192 or height > 8192:
        raise argparse.ArgumentTypeError(
            f"Invalid --size {size!r}. Width and height must each be between 64 and 8192."
        )
    return f"{width}x{height}"


def load_polli_cli_token() -> str | None:
    """Read the Bearer token stored by `polli auth login`, if present."""
    try:
        creds_path = Path.home() / POLLI_CREDENTIALS_REL_PATH
        if not creds_path.is_file():
            return None
        data = json.loads(creds_path.read_text(encoding="utf-8"))
    except (OSError, RuntimeError, UnicodeDecodeError, json.JSONDecodeError):
        return None
    if not isinstance(data, dict):
        return None
    token = data.get("apiKey")
    if isinstance(token, str) and token.strip():
        return token.strip()
    return None


def resolve_auth() -> tuple[str | None, str]:
    """Resolve the Pollinations Bearer credential and its source name.

    Resolution order:
      1. polli CLI sign-in (~/.pollinations/credentials.json -> "apiKey")
      2. POLLINATIONS_API_KEY environment variable (fallback)
    """
    polli_token = load_polli_cli_token()
    if polli_token:
        return polli_token, AUTH_SOURCE_POLLI

    env_key = os.environ.get("POLLINATIONS_API_KEY", "").strip()
    if env_key:
        return env_key, AUTH_SOURCE_ENV

    return None, AUTH_SOURCE_NONE


def print_auth_instructions() -> None:
    """Print clear instructions when neither polli CLI auth nor POLLINATIONS_API_KEY is available."""
    message = (
        "Error: No Pollinations authentication found.\n"
        "\n"
        "Recommended — sign in with the Pollinations CLI (spends from your own\n"
        "Pollinations balance via Pollinations Pay, no manual API key needed):\n"
        "  1. Install the CLI (requires Node.js 20+):\n"
        "       npm install -g @pollinations/cli\n"
        "  2. Sign in via browser device authorization:\n"
        "       polli auth login\n"
        "  3. Re-run this command.\n"
        "\n"
        "Alternative — use a secret API key ('sk_') via environment variable:\n"
        "  1. Create a secret key at https://enter.pollinations.ai/keys\n"
        "  2. Export it in your shell:\n"
        '       export POLLINATIONS_API_KEY="sk_your_secret_key_here"\n'
        "  3. Re-run this command.\n"
        "\n"
        "Tip: Pass --dry-run to preview the exact API requests without signing in or spending Pollen."
    )
    print(message, file=sys.stderr)


def build_text_payload(
    theme: str,
    piece_format: str,
    style: str,
    language: str | None,
    text_model: str,
) -> dict[str, Any]:
    """Build the POST /v1/chat/completions request body."""
    if piece_format == "poem":
        format_rule = "Write an original short poem (8 to 14 lines) with natural rhythm."
    elif piece_format == "story":
        format_rule = "Write an original micro-story (80 to 140 words) with a charming arc."
    else:
        format_rule = (
            "Choose whichever fits the theme best: either an original short poem "
            "(8 to 14 lines) or an original micro-story (80 to 140 words)."
        )

    if language:
        language_rule = (
            f"Write the title, piece, and alt_text naturally in {language}. "
            "Write image_prompt in English for optimal image generation."
        )
    else:
        language_rule = (
            "Write the title, piece, and alt_text in the same language as the user's theme. "
            "Write image_prompt in English for optimal image generation."
        )

    system_prompt = (
        "You are a warm, playful postcard storyteller and poet. "
        "Create a heartfelt, vivid, gently whimsical keepsake that feels like a "
        "handwritten postcard from a thoughtful friend. "
        f"{format_rule} "
        f"{language_rule} "
        "Return ONLY a valid JSON object with these exact string keys:\n"
        '  - "title": short evocative title\n'
        '  - "kind": "poem" or "micro-story"\n'
        '  - "piece": the poem or micro-story text (clean prose/verse ready to be read aloud, no markdown headings)\n'
        '  - "image_prompt": a concrete, richly visual English illustration prompt reflecting the piece '
        f'in the style of "{style}", composed as landscape 4:3 postcard artwork with NO text, letters, borders, or watermarks\n'
        '  - "alt_text": concise one-sentence visual description of the illustration'
    )

    user_prompt = (
        f"Theme: {theme}\n"
        f"Requested format: {piece_format}\n"
        f"Visual style: {style}"
    )
    if language:
        user_prompt += f"\nLanguage: {language}"

    return {
        "model": text_model,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        "response_format": {"type": "json_object"},
    }


def build_image_payload(
    image_prompt: str,
    image_model: str,
    size: str,
    image_format: str,
) -> dict[str, Any]:
    """Build the POST /v1/images/generations request body."""
    return {
        "model": image_model,
        "prompt": image_prompt,
        "size": size,
        "output_format": image_format,
        "response_format": "b64_json",
    }


def build_audio_payload(
    narration_text: str,
    audio_model: str,
    voice: str,
    audio_format: str,
) -> dict[str, Any]:
    """Build the POST /v1/audio/speech request body."""
    return {
        "model": audio_model,
        "input": narration_text,
        "voice": voice,
        "response_format": audio_format,
    }


def format_http_error(step_label: str, err: urllib.error.HTTPError) -> str:
    """Format a Pollinations HTTP error into a concise, actionable message."""
    raw_body = ""
    try:
        raw_body = err.read().decode("utf-8", errors="replace").strip()
    except Exception:
        pass

    code_str = ""
    detail = raw_body
    fix_url = ""

    if raw_body:
        try:
            parsed = json.loads(raw_body)
            error_obj = parsed.get("error") if isinstance(parsed, dict) else None
            if isinstance(error_obj, dict):
                code_str = str(error_obj.get("code") or "")
                detail = str(error_obj.get("message") or raw_body)
                fix_url = str(error_obj.get("fixUrl") or "")
            elif isinstance(parsed, dict) and parsed.get("message"):
                detail = str(parsed["message"])
        except json.JSONDecodeError:
            if len(detail) > 300:
                detail = detail[:300] + "..."

    hints = {
        400: "Check model IDs, voice name, or parameters against https://gen.pollinations.ai/models.",
        401: "Your Pollinations credential was rejected or expired. Re-run 'polli auth login', or verify POLLINATIONS_API_KEY is a valid secret key (sk_...) from https://enter.pollinations.ai/keys (pk_ app keys cannot authenticate direct requests).",
        402: "Your key budget or Pollen balance is insufficient for this request.",
        403: "Your API key lacks permission for this endpoint or model.",
        422: "The request was rejected by content policy. Try rephrasing the theme.",
        429: "Rate limit exceeded. Wait briefly and retry.",
        500: "Pollinations server error. Retry in a moment.",
        502: "Upstream model provider failed. Retry or try an alternate model.",
        503: "Upstream model provider is temporarily unavailable. Retry or try an alternate model.",
    }

    parts = [f"{step_label} failed with HTTP {err.code}"]
    if code_str:
        parts[0] += f" ({code_str})"
    if detail:
        parts.append(f"  Message: {detail}")
    retry_after = err.headers.get("Retry-After") if err.headers else None
    if retry_after:
        parts.append(f"  Retry-After: {retry_after}s")
    if fix_url:
        parts.append(f"  Resolve at: {fix_url}")
    if err.code in hints:
        parts.append(f"  Hint: {hints[err.code]}")
    return "\n".join(parts)


def http_post(
    url: str,
    payload: dict[str, Any],
    api_key: str,
    timeout: int,
    step_label: str,
) -> tuple[bytes, str]:
    """Send an authenticated JSON POST request and return (body_bytes, content_type)."""
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=data,
        method="POST",
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
            "User-Agent": USER_AGENT,
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            content_type = (resp.headers.get("Content-Type") or "").split(";")[0].strip().lower()
            return resp.read(), content_type
    except urllib.error.HTTPError as err:
        raise PostcardError(format_http_error(step_label, err)) from err
    except urllib.error.URLError as err:
        raise PostcardError(
            f"{step_label} failed due to a network error: {err.reason}"
        ) from err
    except TimeoutError as err:
        raise PostcardError(
            f"{step_label} timed out after {timeout}s. Retry or increase --timeout."
        ) from err


def http_get_bytes(url: str, timeout: int, step_label: str) -> tuple[bytes, str]:
    """Download binary content from a returned media URL."""
    req = urllib.request.Request(url, method="GET", headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            content_type = (resp.headers.get("Content-Type") or "").split(";")[0].strip().lower()
            return resp.read(), content_type
    except urllib.error.HTTPError as err:
        raise PostcardError(format_http_error(step_label, err)) from err
    except urllib.error.URLError as err:
        raise PostcardError(
            f"{step_label} failed while downloading media: {err.reason}"
        ) from err


def parse_text_result(raw_bytes: bytes, theme: str, style: str, piece_format: str) -> dict[str, str]:
    """Extract title, kind, piece, image_prompt, and alt_text from Chat Completions JSON."""
    try:
        response = json.loads(raw_bytes.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as err:
        raise PostcardError(f"Text model returned non-JSON response: {err}") from err

    choices = response.get("choices")
    if not isinstance(choices, list) or not choices:
        raise PostcardError("Text model response contained no choices.")

    message = choices[0].get("message") or {}
    content = message.get("content")
    if isinstance(content, list):
        content = "".join(
            part.get("text", "") for part in content if isinstance(part, dict)
        )
    if not isinstance(content, str) or not content.strip():
        raise PostcardError("Text model returned an empty message.")

    cleaned = content.strip()
    fence_match = re.match(r"^```(?:json)?\s*(.*?)\s*```$", cleaned, flags=re.DOTALL)
    if fence_match:
        cleaned = fence_match.group(1).strip()

    parsed: dict[str, Any] | None = None
    try:
        candidate = json.loads(cleaned)
        if isinstance(candidate, dict):
            parsed = candidate
    except json.JSONDecodeError:
        parsed = None

    fallback_kind = "micro-story" if piece_format == "story" else "poem"
    if parsed and isinstance(parsed.get("piece"), str) and parsed["piece"].strip():
        title = str(parsed.get("title") or theme).strip()
        kind = str(parsed.get("kind") or fallback_kind).strip()
        piece = parsed["piece"].strip()
        image_prompt = str(
            parsed.get("image_prompt")
            or f"A {style} depicting {theme}, rich atmospheric lighting, no text or watermarks"
        ).strip()
        alt_text = str(parsed.get("alt_text") or f"Illustration of {title}").strip()
        return {
            "title": title,
            "kind": kind,
            "piece": piece,
            "image_prompt": image_prompt,
            "alt_text": alt_text,
        }

    # Graceful fallback if an overridden model ignores JSON formatting
    return {
        "title": theme.strip().capitalize(),
        "kind": fallback_kind,
        "piece": cleaned,
        "image_prompt": (
            f"A {style} depicting {theme}, rich atmospheric lighting, "
            "landscape 4:3 postcard composition, no text or watermarks"
        ),
        "alt_text": f"Illustration inspired by {theme}",
    }


def extract_image_bytes(
    raw_bytes: bytes,
    default_ext: str,
    timeout: int,
) -> tuple[bytes, str]:
    """Decode base64 image data (or fetch returned URL) from /v1/images/generations."""
    try:
        response = json.loads(raw_bytes.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as err:
        raise PostcardError(f"Image endpoint returned non-JSON response: {err}") from err

    items = response.get("data")
    if not isinstance(items, list) or not items or not isinstance(items[0], dict):
        raise PostcardError("Image endpoint response contained no image data.")

    item = items[0]
    media_type = str(item.get("media_type") or "").split(";")[0].strip().lower()
    ext = MEDIA_TYPE_TO_EXT.get(media_type, default_ext)

    if item.get("b64_json"):
        try:
            return base64.b64decode(item["b64_json"]), ext
        except Exception as err:
            raise PostcardError(f"Failed to decode base64 image data: {err}") from err

    if item.get("url"):
        downloaded, dl_content_type = http_get_bytes(
            str(item["url"]), timeout, "Image download"
        )
        ext = MEDIA_TYPE_TO_EXT.get(dl_content_type, ext)
        return downloaded, ext

    raise PostcardError("Image endpoint returned neither 'b64_json' nor 'url'.")


def render_postcard_markdown(
    *,
    title: str,
    kind: str,
    piece: str,
    alt_text: str,
    image_filename: str,
    audio_filename: str,
    theme: str,
    style: str,
    voice: str,
    text_model: str,
    image_model: str,
    audio_model: str,
) -> str:
    """Format the shareable postcard.md document."""
    today = dt.date.today().isoformat()
    quoted_piece = "\n".join(
        f"> {line}" if line.strip() else ">" for line in piece.splitlines()
    )
    safe_alt = alt_text.replace("]", r"\]")
    return (
        f"# {title}\n"
        "\n"
        f"![{safe_alt}](./{image_filename})\n"
        "\n"
        f'<audio controls src="./{audio_filename}">\n'
        f'  <a href="./{audio_filename}">Listen to the spoken narration ({audio_filename})</a>\n'
        "</audio>\n"
        "\n"
        f"{quoted_piece}\n"
        "\n"
        "---\n"
        "\n"
        f'*Postmarked {today} · Theme: "{theme}" · Format: {kind} · Style: {style} · Voice: `{voice}`*\n'
        f"*Created with Pollinations (`{text_model}`, `{image_model}`, `{audio_model}`)*\n"
    )


def print_dry_run(args: argparse.Namespace, output_dir: Path) -> None:
    """Print the exact HTTP requests and output bundle paths without making API calls."""
    _, auth_source = resolve_auth()
    if auth_source == AUTH_SOURCE_POLLI:
        auth_display = f"{AUTH_SOURCE_POLLI} (value redacted)"
        auth_header = "Bearer <polli CLI sign-in credential>"
    elif auth_source == AUTH_SOURCE_ENV:
        auth_display = f"{AUTH_SOURCE_ENV} (value redacted)"
        auth_header = "Bearer <POLLINATIONS_API_KEY>"
    else:
        auth_display = f"{AUTH_SOURCE_NONE} (required for live runs; not needed for --dry-run)"
        auth_header = "Bearer <polli CLI sign-in or POLLINATIONS_API_KEY>"

    text_payload = build_text_payload(
        theme=args.theme,
        piece_format=args.format,
        style=args.style,
        language=args.language,
        text_model=args.text_model,
    )
    image_payload = build_image_payload(
        image_prompt=(
            f"<image_prompt generated by Request 1 in style '{args.style}' "
            f"for theme: {args.theme}>"
        ),
        image_model=args.image_model,
        size=args.size,
        image_format=args.image_format,
    )
    audio_payload = build_audio_payload(
        narration_text="<title + poem/micro-story generated by Request 1>",
        audio_model=args.audio_model,
        voice=args.voice,
        audio_format=args.audio_format,
    )

    headers = {
        "Authorization": auth_header,
        "Content-Type": "application/json",
    }

    print("=== POLLEN POSTCARD — DRY RUN (no API calls made, no Pollen spent) ===")
    print(f"Theme:                {args.theme}")
    print(f"Format:               {args.format}")
    print(f"Style:                {args.style}")
    print(f"Language:             {args.language or 'auto-detect from theme'}")
    print(f"Voice:                {args.voice}")
    print(f"Auth source:          {auth_display}")
    print(f"Planned output dir:   {output_dir}")
    print()

    requests_plan = [
        ("Request 1/3 — Text (poem or micro-story + illustration prompt)", TEXT_ENDPOINT, text_payload),
        ("Request 2/3 — Image (postcard illustration)", IMAGE_ENDPOINT, image_payload),
        ("Request 3/3 — Audio (spoken narration)", AUDIO_ENDPOINT, audio_payload),
    ]

    for label, endpoint, body in requests_plan:
        print(f"--- {label} ---")
        print(f"POST {endpoint}")
        print(f"Headers: {json.dumps(headers)}")
        print("Body:")
        print(json.dumps(body, indent=2, ensure_ascii=False))
        print()

    print("--- Planned Output Bundle (not created in --dry-run) ---")
    print(f"  - {output_dir / 'postcard.md'}")
    print(f"  - {output_dir / f'illustration.{args.image_format}'}")
    print(f"  - {output_dir / f'narration.{args.audio_format}'}")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="make_postcard.py",
        description=(
            "Turn a one-line theme into a multimedia story postcard "
            "(poem/micro-story + illustration + spoken audio) using Pollinations."
        ),
    )
    parser.add_argument(
        "theme",
        help="One-line theme or creative prompt for the postcard.",
    )
    parser.add_argument(
        "--format",
        choices=["auto", "poem", "story"],
        default="auto",
        help="Writing format: poem, story (micro-story), or auto (default: auto).",
    )
    parser.add_argument(
        "--style",
        default=DEFAULT_STYLE,
        help=f'Visual style for the illustration (default: "{DEFAULT_STYLE}").',
    )
    parser.add_argument(
        "--language",
        default=None,
        help="Language for the poem/story and narration (default: auto-detect from theme).",
    )
    parser.add_argument(
        "--voice",
        default=DEFAULT_VOICE,
        help=f"TTS voice preset (default: {DEFAULT_VOICE}; openai/tts-1 supports alloy, echo, fable, onyx, nova, shimmer).",
    )
    parser.add_argument(
        "--size",
        type=validate_size,
        default=DEFAULT_SIZE,
        help=f"Illustration dimensions WIDTHxHEIGHT (default: {DEFAULT_SIZE}).",
    )
    parser.add_argument(
        "--image-format",
        choices=["png", "webp", "gif"],
        default=DEFAULT_IMAGE_FORMAT,
        help=f"Image output format (default: {DEFAULT_IMAGE_FORMAT}).",
    )
    parser.add_argument(
        "--audio-format",
        choices=["mp3", "opus", "aac", "flac", "wav"],
        default=DEFAULT_AUDIO_FORMAT,
        help=f"Audio output format (default: {DEFAULT_AUDIO_FORMAT}).",
    )
    parser.add_argument(
        "--text-model",
        default=DEFAULT_TEXT_MODEL,
        help=f"Pollinations text model ID (default: {DEFAULT_TEXT_MODEL}).",
    )
    parser.add_argument(
        "--image-model",
        default=DEFAULT_IMAGE_MODEL,
        help=f"Pollinations image model ID (default: {DEFAULT_IMAGE_MODEL}).",
    )
    parser.add_argument(
        "--audio-model",
        default=DEFAULT_AUDIO_MODEL,
        help=f"Pollinations audio/TTS model ID (default: {DEFAULT_AUDIO_MODEL}).",
    )
    parser.add_argument(
        "-o",
        "--output-dir",
        default=None,
        help="Directory to write the postcard bundle (default: ./postcards/<slug>).",
    )
    parser.add_argument(
        "--timeout",
        type=int,
        default=DEFAULT_TIMEOUT,
        help=f"HTTP timeout in seconds per request (default: {DEFAULT_TIMEOUT}).",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Print the requests that would be made without calling the API or writing files.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    args.theme = args.theme.strip()
    if not args.theme:
        print("Error: theme must not be empty.", file=sys.stderr)
        return 2

    output_dir = (
        Path(args.output_dir)
        if args.output_dir
        else Path("postcards") / slugify(args.theme)
    )

    if args.dry_run:
        print_dry_run(args, output_dir)
        return 0

    api_key, auth_source = resolve_auth()
    if not api_key:
        print_auth_instructions()
        return 1

    if api_key.startswith("pk_"):
        if auth_source == AUTH_SOURCE_ENV:
            print(
                "Warning: POLLINATIONS_API_KEY starts with 'pk_' (Publishable App Key). "
                "Direct generation requests require a secret key ('sk_') — sign in with "
                "'polli auth login' or use a secret key from https://enter.pollinations.ai/keys.",
                file=sys.stderr,
            )
        else:
            print(
                f"Warning: Credential from {auth_source} starts with 'pk_' (Publishable App Key). "
                "Direct generation requests require a secret key ('sk_'). "
                "Run 'polli auth login' to re-authenticate.",
                file=sys.stderr,
            )

    try:
        # 1. Generate poem or micro-story + illustration prompt
        print(f"[1/3] Writing postcard text with {args.text_model}...")
        text_payload = build_text_payload(
            theme=args.theme,
            piece_format=args.format,
            style=args.style,
            language=args.language,
            text_model=args.text_model,
        )
        text_raw, _ = http_post(
            TEXT_ENDPOINT, text_payload, api_key, args.timeout, "Text generation"
        )
        story = parse_text_result(text_raw, args.theme, args.style, args.format)

        # 2. Generate postcard illustration
        print(f"[2/3] Painting illustration with {args.image_model}...")
        image_payload = build_image_payload(
            image_prompt=story["image_prompt"],
            image_model=args.image_model,
            size=args.size,
            image_format=args.image_format,
        )
        image_raw, _ = http_post(
            IMAGE_ENDPOINT, image_payload, api_key, args.timeout, "Image generation"
        )
        image_bytes, image_ext = extract_image_bytes(
            image_raw, args.image_format, args.timeout
        )

        # 3. Generate spoken narration
        print(f"[3/3] Recording narration with {args.audio_model} (voice: {args.voice})...")
        narration_input = f"{story['title']}.\n\n{story['piece']}"
        audio_payload = build_audio_payload(
            narration_text=narration_input,
            audio_model=args.audio_model,
            voice=args.voice,
            audio_format=args.audio_format,
        )
        audio_bytes, _ = http_post(
            AUDIO_ENDPOINT, audio_payload, api_key, args.timeout, "Audio narration"
        )
        if not audio_bytes:
            raise PostcardError("Audio endpoint returned empty audio data.")

        # 4. Write the shareable postcard bundle
        output_dir.mkdir(parents=True, exist_ok=True)
        image_filename = f"illustration.{image_ext}"
        audio_filename = f"narration.{args.audio_format}"
        postcard_path = output_dir / "postcard.md"
        image_path = output_dir / image_filename
        audio_path = output_dir / audio_filename

        image_path.write_bytes(image_bytes)
        audio_path.write_bytes(audio_bytes)
        postcard_md = render_postcard_markdown(
            title=story["title"],
            kind=story["kind"],
            piece=story["piece"],
            alt_text=story["alt_text"],
            image_filename=image_filename,
            audio_filename=audio_filename,
            theme=args.theme,
            style=args.style,
            voice=args.voice,
            text_model=args.text_model,
            image_model=args.image_model,
            audio_model=args.audio_model,
        )
        postcard_path.write_text(postcard_md, encoding="utf-8")

        print()
        print(f"Postcard ready: {story['title']}")
        print(f"  Markdown:     {postcard_path}")
        print(f"  Illustration: {image_path}")
        print(f"  Narration:    {audio_path}")
        return 0

    except PostcardError as err:
        print(f"Error: {err}", file=sys.stderr)
        return 1
    except OSError as err:
        print(f"Error writing output bundle to {output_dir}: {err}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
