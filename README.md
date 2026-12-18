# SignBridge Desk

Two-way ASL communication for campus service counters, powered by the
Sign-Speak IRIS 5 API. A Deaf visitor signs to the camera; IRIS 5 returns
timed English captions with confidence. Front-desk staff reply by typing,
tapping a scene phrase, or speaking — the reply is shown large, as an ASL
gloss sequence, and as a generated sign-avatar video. The visitor confirms
the caption before staff act; low-confidence results prompt a re-sign.
Five scenes (library, cafeteria, registrar, clinic, emergency), one-tap
qualified-interpreter booking, and explicit privacy/consent controls:
nothing records or is sent until the visitor presses Record / Translate,
and transcripts stay in the browser.

## Run locally

```bash
SIGN_SPEAK_API_KEY=<your-key> python3 proxy.py
# open http://localhost:8000
```

The key stays on the server. The browser only talks to `/api/*` on this
origin, and the page detects `/healthz` and connects live automatically.
Without a key the page still runs in a clearly labelled demo mode showing
the verified sample caption. With a key, the sample signer clip is
generated live through the generations API on first click (then cached
in-page) and translated back by IRIS 5 — no bundled video file needed.

## Sign-Speak API used

- `POST /v1/files` — upload a recorded/uploaded signer clip
- `POST /v1/sign/translations` — IRIS 5 (`iris.5.glance` default), 202 + poll
- `POST /v1/sign/generations` — `slg.3.md` sign-avatar replies, 202 + poll
- `GET /v1/models` — live status check

Verified live 2026-12-18: a generated signing clip saying "Hello, where is
the library? I need help finding a book." translated back word-for-word at
0.978 confidence with two timed segments.
