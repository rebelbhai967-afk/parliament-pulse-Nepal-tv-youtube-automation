# GitHub Actions secrets and source-access setup

Parliament video downloads are restricted to direct HTTPS media hosted on official `parliament.gov.np` domains. YouTube is not used as a source or fallback, and no YouTube source cookies are required.

## YouTube publishing credentials

The production workflow separately requires these repository Actions secrets:

- `YOUTUBE_CLIENT_SECRET_JSON`
- `YOUTUBE_TOKEN_JSON`

These are Google/YouTube OAuth credentials used only to publish finished videos to the channel. Add them only through the repository Actions secrets page. Never commit the JSON files.

## Production safeguards

- The production workflow is manual; it is not an unattended daily schedule.
- It requires `subtitles_reviewed=true` before spending runner time.
- Uploads are scheduled as private videos for the next Nepal-time publishing slots.
- The isolated upload dry-run uses dummy files and does not contact YouTube.
- A successful dry-run validates schedule arguments only. It does not prove that Parliament sources are downloadable, subtitles are accurate, or YouTube publishing credentials are valid.
- If an official Parliament page has no downloadable direct video file, that item is skipped. The pipeline does not fall back to YouTube or third-party hosts.

## Transcription reliability

- Batch transcription uses Whisper `large-v3-turbo` on CPU to reduce processing time.
- The transcription batch writes a summary and fails closed if any source video cannot be transcribed. Editorial selection and rendering must not continue with an incomplete source pool.
- Temporary WAV files from failed transcription attempts are removed before the workflow exits.
- The lightweight regression test covers partial-batch failure without requiring the Whisper model package to be installed in the unit-test job.
