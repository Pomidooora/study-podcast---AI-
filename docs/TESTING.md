# Publication validation — 2026-12-02 (Asia/Dubai)

This release starts from the user's uploaded github-upload.zip. The archive contained the earlier local app, not the sharing upgrade. Saved-audio retention and invite-only sharing were restored before publication.

## Passed in this environment

- Four online checks: login/session cookies, password change/revocation, login throttling, CSRF/host validation, project ownership, background-job ownership, private/range downloads, deletion and hiding unowned legacy projects.
- Two local checks: TXT and unreadable PDF handling; upload → script → edit/export → unchanged-note save → old audio retained → recovery of a cleared audio pointer → metadata/FFmpeg decoder/ZIP/range checks.
- Two sharing checks: URL validation and actual authenticated loopback child-server startup/shutdown. The launcher forces external API mode off even if inherited environment settings enable it.
- Headless Chromium: desktop +390px mobile emulation; login, script generation, refreshing while rendering/rejoining without a duplicate revision, MP3 playback, an actual native-loop boundary, navigating back/saving, refresh restoration, logout cleanup, second-user library/download denial and no uncaught page errors or horizontal mobile overflow.
- Python compilation and JavaScript syntax checks.

Raw output: test-results.txt, browser-results.json and browser-run.txt. Screenshots: login.png and mobile.png.

## Exact audio test boundary

The new tests substitute a generated PCM tone for TTS. They test the real FFmpeg pipeline, silent chunks, encoding, metadata, persistence, HTTP serving and player logic, **not natural speech quality**. No Kokoro model or new LLM was downloaded, and no paid API was called. The uploaded local speech adapter was retained with a compatibility fallback for Kokoro ONNX constructors.

Not validated in this publication: real Kokoro/eSpeak pronunciation, clean Windows/macOS installation, actual Cloudflare/Tailscale Internet connectivity, real iPhone/AirPods or Safari background playback, Ollama inference, external text APIs, or Mandarin TTS. Prior conversation claims about older test environments are not presented as new evidence for this revision.

## Reproduce

Install app dependencies and FFmpeg, then run:

```bash
python tests/run_checks.py
```

The profile-specific suites run in separate processes to isolate environment configuration and temporary SQLite files.

Browser QA additionally requires Playwright and its Chromium browser. In one terminal run `python tests/serve_browser.py`; in another run `python tests/checks_browser.py`. The fixture binds only loopback, creates test accounts in a temporary directory and uses a test tone. It is not the production startup script and should not be shared publicly.

## Operating limitations

Use one application process. The account/queue implementation is for a personal computer and a small invited group, not a public high-concurrency service. A restart marks unfinished jobs interrupted; completed audio remains stored. No security audit or public-hosting availability guarantee is claimed. Keep backups and download important episodes.
