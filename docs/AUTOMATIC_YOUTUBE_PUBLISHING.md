# Automatic YouTube publishing setup

The daily original-content workflow builds and validates the Long and Short videos, then publishes both automatically when the following repository settings are present.

## One-time repository configuration

In GitHub repository Settings:

1. Under Secrets and variables -> Actions -> Secrets, add:
   - `YOUTUBE_CLIENT_SECRET_JSON`: the complete Google OAuth Desktop/Web client JSON.
   - `YOUTUBE_TOKEN_JSON`: the complete authorized-user token JSON.
2. Under Secrets and variables -> Actions -> Variables, add:
   - `EXPECTED_YOUTUBE_CHANNEL_ID`: the exact YouTube channel ID that is allowed to receive uploads (usually starts with `UC`).

Never commit either JSON file and never paste credential contents into chat or issues.

## OAuth scopes

The token must include both:
- `https://www.googleapis.com/auth/youtube.upload`
- `https://www.googleapis.com/auth/youtube.readonly`

The second scope is used to verify the identity of the authorized channel before any upload. If the existing token was authorized with upload-only scope, perform one-time OAuth consent again with both scopes and update the secret. The workflow does not launch an interactive browser-based OAuth flow.

## Publishing behavior

- Runs after the daily official-source research, story validation, and Long/Short render.
- Publishes both videos with public visibility.
- Applies the 16:9 thumbnail to the Long video.
- Checks the authorized channel against `EXPECTED_YOUTUBE_CHANNEL_ID` before uploading.
- Uses a stable content marker to detect a previous upload and avoid uploading the same story again on workflow retries.
- If credentials or the expected channel variable are missing, the build and review artifact still complete, but publishing is skipped.

## Important

A successful build is not proof of a successful YouTube upload. Check the Actions run log and the `youtube_upload_report.json` artifact for the two video URLs. YouTube API quota, account restrictions, copyright checks, or processing delays can still prevent publication.
