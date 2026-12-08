# Pollinations API & Agent Skills Verification Notes

Verified on **2026-12-08** against live public documentation and catalog endpoints (no authenticated generation requests were made and no Pollen was spent).

## Verification Sources

- **Agent Skills specification:** `https://agentskills.io` (`https://agentskills.io/specification.md`, `https://agentskills.io/skill-creation/best-practices.md`, `https://agentskills.io/skill-creation/using-scripts.md`)
- **Pollinations live model catalog:** `https://gen.pollinations.ai/models` (507 models across text, image, audio, video, 3d, realtime, decision, embedding)
- **Pollinations API documentation:** `https://gen.pollinations.ai/docs`, `https://gen.pollinations.ai/docs/llm.txt`
- **Pollinations OpenAPI schema:** `https://gen.pollinations.ai/docs/open-api/generate-schema` (OpenAPI `Pollinations API 0.3.0`, server `https://gen.pollinations.ai`)

## Base URL & Authentication

- **Base URL:** `https://gen.pollinations.ai`
- **Authentication:** `Authorization: Bearer $POLLINATIONS_API_KEY` header using a secret key (`sk_...`).
- **Getting a key:** Create a secret key at `https://enter.pollinations.ai/keys` (or `https://enter.pollinations.ai`), or authenticate via the `polli` CLI. Note that Publishable App Keys (`pk_`) are OAuth client IDs and return `401` if sent directly as a request credential.

## Chosen Default Models & Endpoints

All three defaults were chosen from `/models` using the following criteria:
1. `paid_only: false` (accessible on standard accounts without paid-only tier gating)
2. `health.status == "healthy"` with high observed request volume and near-100% success rate
3. Low Pollen cost per postcard
4. Canonical `publisher/model` IDs (per Pollinations' catalog migration guidance in `/docs/llm.txt`)
5. Clean OpenAI-compatible `POST /v1/...` JSON endpoints (avoids URL length and encoding limits on creative prompts)

### 1. Text (Poem / Micro-Story + Illustration Prompt)

- **Default model:** `openai/gpt-5.4-nano` (aliases: `gpt-5.4-nano`, `openai`)
- **Endpoint:** `POST https://gen.pollinations.ai/v1/chat/completions`
- **Catalog verification (`/models`):**
  - `category`: `text`, `output_modalities`: `["text"]`, `paid_only`: `false`
  - `health`: `healthy` (`99.97%` success rate over `45,162` requests)
  - `pricing`: `0.00000015` pollen/prompt token, `0.0000009375` pollen/completion token
  - `supported_endpoints`: `["/v1/chat/completions", "/text", "/text/{prompt}", "/v1/responses", "/v1/messages"]`
  - `supported_parameters`: `["max_tokens", "max_completion_tokens", "stream", "tools", "tool_choice", "response_format", "reasoning_effort", "parallel_tool_calls", "verbosity"]`
  - **Important schema detail:** `openai/gpt-5.4-nano` does **not** list `temperature` in `supported_parameters`, and it has `reasoning: true` (where tight `max_completion_tokens` can trigger `400 output_token_limit_exceeded`). Therefore `make_postcard.py` omits `temperature` and `max_completion_tokens` by default and uses `response_format: {"type": "json_object"}`.
- **Verified alternatives (`paid_only: false`, healthy):**
  - `deepseek/deepseek-v4.1-flash`
  - `openai/gpt-5.4-mini`
  - `openai/gpt-6-luna`

### 2. Image (Postcard Illustration)

- **Default model:** `black-forest-labs/flux.1-schnell` (alias: `flux`)
- **Endpoint:** `POST https://gen.pollinations.ai/v1/images/generations`
- **Catalog & OpenAPI verification (`/models` & `/docs/open-api/generate-schema`):**
  - `category`: `image`, `output_modalities`: `["image"]`, `paid_only`: `false`, `flat_rate`: `true`
  - `health`: `healthy` (`99.96%` success rate over `20,825` requests)
  - `pricing`: `0.002` pollen per image (`completionImageTokens: "0.002"`)
  - `supported_endpoints`: `["/v1/images/generations", "/image/{prompt}", "/v1/responses", "/v1/chat/completions"]`
  - Request fields verified in OpenAPI: `prompt` (required), `model` (default `black-forest-labs/flux.1-schnell`), `size` (e.g. `"1024x768"` — 4:3 postcard landscape, `786,432` px which is under the `810,000` px cap, divisible by 8 on both sides, and an exact multiple of `65,536` px per OpenAPI docs), `output_format` (`"png"`, `"webp"`, or `"gif"`), `response_format` (`"b64_json"` default or `"url"`).
  - Response JSON: `{"created": ..., "data": [{"b64_json": "...", "media_type": "image/png", "url": "..."}]}`.
- **Verified alternatives (`paid_only: false`, healthy):**
  - `tongyi-mai/z-image-turbo` (aliases: `z-image`, `z-image-turbo`, `zimage`; `0.004` pollen/image)
  - `black-forest-labs/flux.2-klein-4b` (aliases: `flux-klein`, `klein`; `0.005` pollen/image)
  - `black-forest-labs/flux.1.1-pro` (`0.03` pollen/image)

### 3. Audio (Spoken Narration / TTS)

- **Default model:** `openai/tts-1` (aliases: `tts-1`, `tts`)
- **Endpoint:** `POST https://gen.pollinations.ai/v1/audio/speech`
- **Catalog & OpenAPI verification (`/models` & `/docs/open-api/generate-schema`):**
  - `category`: `audio`, `output_modalities`: `["audio"]`, `paid_only`: `false`
  - `health`: `healthy` (`100%` success rate over `238` requests)
  - `pricing`: `0.000015` pollen per completion audio token
  - `supported_endpoints`: `["/audio/{text}", "/v1/audio/speech", "/v1/responses", "/v1/chat/completions"]`
  - `voices`: `["alloy", "echo", "fable", "onyx", "nova", "shimmer"]` (default in `make_postcard.py`: `nova`, matching Pollinations' Quick Start example and well suited for warm narration)
  - Request fields verified in OpenAPI: `input` (required), `model`, `voice`, `response_format` (`"mp3"`, `"opus"`, `"aac"`, `"flac"`, `"wav"`, `"pcm"`).
  - Response: HTTP `200` with binary audio payload (`audio/mpeg` for `mp3`).
- **Verified alternatives:**
  - `openai/tts-1-hd` (`paid_only: false`, healthy, same 6 voices, higher fidelity)
  - `microsoft/mai-voice-2.1` (`paid_only: false`, healthy, locale-specific voices)
  - `elevenlabs/eleven-v3` (`paid_only: true`, healthy, expanded voice set)

## Error Shape Verified in `/docs/llm.txt`

Pollinations HTTP errors return JSON in the form:

```json
{
  "status": 400,
  "success": false,
  "error": {
    "code": "BAD_REQUEST",
    "message": "Description of what went wrong"
  }
}
```

Key status codes documented: `400` (bad params / unknown model / `output_token_limit_exceeded`), `401` (missing or invalid API key), `402` (insufficient key budget or balance, with optional `error.fixUrl`), `403` (missing key permission), `422` (content policy violation), `429` (rate limited, check `Retry-After`), `500`/`502`/`503` (upstream/server error, safe to retry).
