# GitHub Actions secrets and source-access setup

This repository never stores YouTube cookies or OAuth credentials in source control.

## Source downloads

The V2 source workflow prefers official Parliament archive pages and official media URLs. Some Digital Parliament meeting pages may point to YouTube. GitHub-hosted runners can receive YouTube bot-verification challenges for those links.

If a fresh source run reports that YouTube blocked the runner, add this repository Actions secret:

- Name: `YOUTUBE_COOKIES_B64`
- Value: base64-encoded contents of a valid Netscape-format `cookies.txt` file exported from a browser session you are authorized to use.

Create the base64 value locally:

- Linux: `base64 -w0 cookies.txt`
- macOS: `base64 < cookies.txt | tr -d '\n'`
- Windows PowerShell: `[Convert]::ToBase64String([IO.File]::ReadAllBytes('cookies.txt'))`

Then open **Repository → Settings → Secrets and variables → Actions → New repository secret** and save the value as `YOUTUBE_COOKIES_B64`.

Treat the file and encoded value like a password. Do not paste either into chat, issues, pull requests, workflow logs, or repository files. Cookies expire and may need to be re-exported. Do not use a cookie file unless you are authorized to access and download the source video.

This secret is only needed when a source video is served by YouTube and the runner is challenged. Direct official Parliament-hosted MP4 downloads do not require it.

## YouTube publishing credentials

The production workflow separately requires these repository Actions secrets:

- `YOUTUBE_CLIENT_SECRET_JSON`
- `YOUTUBE_TOKEN_JSON`

These are Google/YouTube OAuth credentials. Add them only through the repository Actions secrets page. Never commit the JSON files.

## Production safeguards

- The production workflow is manual; it is not an unattended daily schedule.
- It requires `subtitles_reviewed=true` before spending runner time.
- Uploads are scheduled as private videos for the next Nepal-time publishing slots.
- The isolated upload dry-run uses dummy files and does not contact YouTube.
- A successful dry-run validates schedule arguments only. It does not prove that Parliament sources are downloadable, subtitles are accurate, or YouTube credentials are valid.
