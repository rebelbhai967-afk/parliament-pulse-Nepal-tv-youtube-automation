# Branding and Social Publishing Readiness

## Channel logo

The renderer and thumbnail generator accept an optional transparent PNG logo at `assets/channel_logo.png` or via `CHANNEL_LOGO_PATH`. When present, it is overlaid in the top-right safe area on both 16:9 Long and 9:16 Short outputs and on generated thumbnails. The original Parliament source footage and source attribution are not removed.

Before the channel brand can be rendered, add the approved channel/social logo as `assets/channel_logo.png` (transparent PNG preferred; square or landscape artwork, at least 512 px wide). Do not use a Parliament emblem as the channel logo.

## Social publishing status

Facebook, Instagram and TikTok publishing are not enabled in this repository yet. They must not be marked complete until each platform's own app authorization, account ownership and test upload are verified.

### Facebook Page Reels

Required setup: a Meta developer app, the Facebook Page ID, a Page access token, and the Page permissions `pages_show_list`, `pages_read_engagement`, and `pages_manage_posts`. Publishing is to a Page, not a personal profile. The adapter must upload a Reel and verify the returned video/post ID before reporting success.

### Instagram Reels

Required setup: an Instagram Professional account connected to the Facebook Page, the Instagram user ID, a Meta app with Instagram content-publishing permissions, and a public HTTPS media host reachable by Meta's servers. Instagram's publishing flow creates a Reel media container from a hosted video URL, checks processing status, then publishes it. No public media host is currently configured.

### TikTok

Required setup: a TikTok for Developers app with Content Posting API enabled, approval for `video.publish`, an authorized account access token and open ID, plus completion of TikTok's client audit for public visibility. Unaudited clients are restricted to private viewing. Direct Post requires creator-info lookup, user consent and upload/status handling.

## Safety

- Social publishing must use the same post-build human approval as YouTube.
- Never publish automatically from the build workflow.
- Keep tokens in GitHub Actions secrets; never commit tokens or OAuth files.
- Keep per-platform upload IDs and status in the publication ledger.
- Do not claim a platform is connected until an authenticated test upload is verified.

## Official API references

- Facebook Page video/Reels publishing: https://developers.facebook.com/docs/graph-api/reference/page/video_reels/
- Instagram Content Publishing: https://developers.facebook.com/docs/instagram-platform/instagram-graph-api/content-publishing/
- TikTok Content Posting API Direct Post: https://developers.tiktok.com/docs/en/content-posting-api-reference-direct-post/
- TikTok Content Posting API setup: https://developers.tiktok.com/docs/en/content-posting-api-get-started/
