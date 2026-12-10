# Original-content mode

This branch adds a copyright-safer graphics production path. It does **not** download or reuse Parliament video/audio, third-party clips, or music.

## Build outputs
Edit `data/original_story.json` with a factual title, at least three distinct verified key points (each at least 25 characters), and HTTPS source URLs. Placeholder text is rejected. Run the **Original Content Review Build** GitHub Actions workflow.

The renderer creates:
- `original_explainer_long_16x9.mp4`: 16:9 graphics-only long master (40 seconds per card).
- `original_explainer_short_9x16.mp4`: vertical 9:16 graphics-only short (9 seconds per card).
- `thumbnail_16x9.jpg`: initial title-card thumbnail.
- `publication_metadata.json`: draft title, description, tags, hashtags and source links.
- `source_manifest.json`: source URLs and an explicit fact-check status field.

## Automation boundaries
- A read-only daily extractor now fetches the official Parliament committee page and stores a structured snapshot in the review artifact. It fails closed unless it finds exactly 18 committee cards with the expected 10/4/2/2 category counts. The story brief is still editor-supplied; extraction does not automatically rewrite or certify story claims. Source URLs are required, but the renderer does not independently verify that every claim is supported by those sources.
- Voice narration, automated research/fact-checking, platform-specific publishing adapters, OAuth setup, upload verification, retries and analytics are not implemented in this mode.
- The workflow only uploads a review artifact. It never publishes or schedules public posts.
- A successful render is a technical build result, not editorial approval or evidence that the claims are true.
- Do not set footage reuse authorization unless valid written permission or a licence has actually been obtained.
