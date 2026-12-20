# Lesson 04 — APIs & Keys (Gemini + Ollama)

## 1. The problem that invented all of this

An app wants an LLM, but the model runs on a server the app does not own.
The app must prove who it is on every request.

- Hardcoding the password in source code leaks it the moment the code is shared.
- Unix solved config secrecy with **environment variables** (1978): values passed to a process, not stored in the code.
- The `.env` convention puts those `NAME=value` pairs in one local file and `.gitignore` keeps that file out of Git.
- The call itself is plain HTTP: key in a header, prompt as JSON in the body, reply as JSON back.
- SDKs came later and only wrap this raw HTTP call with typed errors and retries.

## 2. How the endpoint call flows

```mermaid
sequenceDiagram
    autonumber
    participant App as warmup.py client
    participant Env as .env file
    participant API as Google API gateway
    participant Model as Gemini model

    App->>Env: get_key() reads GEMINI_API_KEY
    Env-->>App: AQ.x... (53 chars, stays local)
    App->>App: build HTTPS request
    Note over App: POST /v1beta/models/{model}:generateContent<br/>header x-goog-api-key: key<br/>header Content-Type: application/json<br/>body contents - parts - text
    App->>API: HTTPS request over TLS
    API->>API: validate key, project, enabled API
    alt key accepted
        API->>Model: prompt tokens
        Model-->>API: generated tokens
        API-->>App: 200 OK JSON candidates
        App->>App: read candidates[0].content.parts[0].text
        App-->>App: print reply
    else key rejected
        API-->>App: 401 UNAUTHENTICATED error JSON
        App-->>App: print HTTP 401, exit 1
    end
```

### Headers: the two ways to send a credential

| Style | Header | Who uses it |
|---|---|---|
| API key | `x-goog-api-key: <key>` | Gemini native REST, Google APIs |
| OAuth token | `Authorization: Bearer <token>` | OAuth-protected endpoints |

Rules:
- Send the key in **one** header only. Sending an API key as `Bearer` (or both headers together) returns `401 API_KEY_SERVICE_BLOCKED`.
- Key in `.env` only, never in `warmup.py`, chat, screenshots or commits.

## 3. Getting a Gemini API key

1. Open https://aistudio.google.com/apikey
2. Click **Create API key**, choose a Google Cloud project
3. Copy the key. Since 2026 new AI Studio keys start with `AQ.` (Auth keys); older keys start `AIza`.
4. Put it in `.env` at repo root (`ai-engineering-from-scratch\.env`):

   ```
   GEMINI_API_KEY=your-key-here
   ```

   No quotes, no spaces around `=`, one line, save the file.
5. New auth keys can take up to 1 minute to activate.

## 4. Checking the key is applied

Safe check (prints only prefix/suffix/length):

```powershell
python -c "from warmup import get_key; k=get_key(); print(k[:4], '...', k[-4:], len(k))"
```

Call the API:

```powershell
python warmup.py --provider gemini --prompt "In one sentence, what is an API key?"
```

Success looks like:

```
key: AQ.x... (53 chars)
provider: gemini  model: gemini-...
reply: ...
```

If it fails, read `HTTP <code>` and `details[].reason`:
- `401 UNAUTHENTICATED` + `ACCESS_TOKEN_TYPE_UNSUPPORTED` — key not accepted: truncated key, old/other credential, or key not active yet.
- `401` + `API_KEY_SERVICE_BLOCKED` — key sent as `Authorization: Bearer`.
- `403` — authenticated but not permitted.
- `400` — request malformed (e.g. empty contents), key itself fine.
- `429` — rate limit / quota.
- `5xx` — provider's fault, retry.

## 5. Ollama (no key needed, local)

```
POST http://localhost:11434/api/chat
body: {"model":"qwen3.5:9b","messages":[{"role":"user","content":prompt}],"stream":false,"think":false}
reply: message.content
```

- `qwen3.5:9b` is a thinking model. Without `"think": false` it spends minutes on hidden reasoning (we hit 90s and 240s timeouts). With it: ~11s.
- `deepseek-v4.1-flash:1214-cloud` is cloud-only and asks for credits.
- List models: `GET http://localhost:11434/api/tags`
- Loaded models: `GET http://localhost:11434/api/ps` (size_vram 0 = CPU inference).

## 6. Errors we hit for real

| Symptom | Meaning | Fix |
|---|---|---|
| 401 `ACCESS_TOKEN_TYPE_UNSUPPORTED` with wrong credential type | Googles server treated credential as unsupported token | get/verify the right key |
| 401 `ACCESS_TOKEN_TYPE_UNSUPPORTED` with an `AQ.` key | key truncated, inactive or project-bound wrong | re-copy, wait 1 min, recreate in a fresh project |
| Ollama timeout at 90s / 240s | thinking model generating hidden reasoning on CPU | add `"think": false` |
| Ollama cloud model error | no usage credits | use a local model |
| `.env` edit not working | file saved elsewhere or not saved | check full path + save |

## 7. Files

- `warmup.py` (repo root): `load_env` -> `get_key` -> `http_json` -> `gemini_chat` / `ollama_chat`
- Lesson: `phases/00-setup-and-tooling/04-apis-and-keys/`
- Next lesson: `06-python-environments`
