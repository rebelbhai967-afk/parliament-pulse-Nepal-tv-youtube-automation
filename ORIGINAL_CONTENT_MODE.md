# Original-content mode

This branch adds a copyright-safer production path that creates original motion-graphics explainers from a fact-checked story brief and cited HTTPS sources. It does **not** download or reuse Parliament video/audio, third-party clips, or music.

## Build
Edit `data/original_story.json` with a title, at least three verified key points, and source URLs. Run the **Original Content Review Build** GitHub Actions workflow. It creates a 16:9 long-form graphics master, a 16:9 short preview (not a publishable vertical Short), plus a source manifest. The workflow only uploads a review artifact and never posts publicly.

## Important limitations
- Story research/fact-checking is not automated by this initial renderer; every point must be checked against the cited source.
- Voice narration, platform-specific vertical composition, thumbnail/metadata generation, and YouTube/Facebook/Instagram/TikTok posting adapters are not implemented in this mode yet.
- Public publishing remains disabled pending human review and platform authorization.
