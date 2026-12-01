# Script and speech notes

Use Markdown headings (`# Topic`) for chapters. PDF extraction keeps text and flags unreadable/image-containing pages; it does not perform OCR or reliably infer heading hierarchy. DOCX tables and list numbering may need correction.

Valid edited script lines:

```text
Host A: What is planning?
[Pause: 5]
Host B: Planning: Setting objectives and deciding how to achieve them.
```

Solo uses `Teacher:`. Pause markers become silent PCM audio and are not spoken. Definitions requested as exact `Term: definition` lines are checked after model generation; other facts still require human review. Recall questions must be followed by the configured pause and Host B answer. Pronunciation overrides are exact whole-word spoken substitutions, separate from the transcript.

Ollama is optional and never downloaded by this app. A small quantized 3B model can be around2GB of downloads and require several GB of working RAM; check the specific model/quantization before installing. Sharing mode must be explicitly enabled with `STUDY_ENABLE_OLLAMA=1`, and Ollama runs on the host's loopback interface. Models may hallucinate; selected duration is only a word-budget estimate.

The baseline does not translate. Bilingual explanations need a configured LLM or manual editing. Mandarin TTS uses a separate Python Kokoro/Misaki stack and cached Mandarin voice, potentially severalGB of dependencies/models. It is not installed or tested by this release; do not select bilingual speech expecting the English ONNX setup to provide it. Python Kokoro/Mandarin resources must be explicitly prefetched; runtime sets offline mode for that branch.

Kokoro English model/voice files are downloaded only by setup_kokoro.py with --download. It verifies pinned file checksums. Runtime supports installed Kokoro ONNX versions with/without the from_session convenience method; exact voice quality and platform installation should be judged by preview.

One-pass FFmpeg normalization targets -16 LUFS/-1.5dB true peak; long silence and codec behavior can change measured loudness. Output MP3/AAC uses mono44.1kHz/128kbps. Native iPhone players generally support these standard formats, but no real-device compatibility certification is claimed.
