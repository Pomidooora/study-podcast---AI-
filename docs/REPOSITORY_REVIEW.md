# Original architecture references

The original project request evaluated these projects:

- https://github.com/ianpilon/open-podcast — broader multi-service podcast/document workflow.
- https://github.com/jessedc/text-to-podcast — agent/CLI oriented workflow.
- https://github.com/MattiaAlessi/Narrator — desktop TTS feature reference; see attribution in THIRD_PARTY.md.
- https://github.com/sanberks/paper-to-podcast — paper-oriented two-host architecture.

The chosen application is an independent lightweight FastAPI/SQLite implementation, preserving local document/audio processing and adding a small static browser UI. This publication starts from the user's uploaded local source archive, restores saved-audio recovery, and adds invite-only self-hosted sharing. No upstream application code is imported.

The upstream repositories' present licenses, maintenance status or full functionality were not re-evaluated during this publication. This document is a reference list, not a new upstream compatibility test or license certification.
