from __future__ import annotations

from pathlib import Path
from typing import Any

from .config import Settings


def publish_to_x(
    analysis: dict[str, Any],
    video_path: Path | None,
    settings: Settings,
) -> dict[str, Any]:
    """Upload MP4 video card (via v1.1 chunked upload) and post to X via API v2."""
    if not settings.enable_x_post:
        return {"posted": False, "reason": "ENABLE_X_POST is false"}
    if not settings.x_credentials_ready:
        return {"posted": False, "reason": "Missing X API credentials"}

    import tweepy

    auth = tweepy.OAuth1UserHandler(
        settings.x_api_key,
        settings.x_api_secret,
        settings.x_access_token,
        settings.x_access_token_secret,
    )
    api_v1 = tweepy.API(auth)
    client_v2 = tweepy.Client(
        consumer_key=settings.x_api_key,
        consumer_secret=settings.x_api_secret,
        access_token=settings.x_access_token,
        access_token_secret=settings.x_access_token_secret,
    )

    media_ids: list[str] | None = None
    if video_path and video_path.exists():
        # Chunked upload with tweet_video category handles H.264/AAC MP4 cleanly
        media = api_v1.media_upload(
            filename=str(video_path),
            chunked=True,
            media_category="tweet_video",
            wait_for_async_finalize=True,
        )
        media_ids = [media.media_id_string]

    # Keep URL out of main post to avoid 2026 X API URL-tweet surcharge
    tweet_text = analysis["tweet_text"]
    resp = client_v2.create_tweet(text=tweet_text, media_ids=media_ids)
    tweet_id = str(resp.data["id"])

    reply_id: str | None = None
    if settings.x_post_link_in_reply and settings.site_base_url:
        archive_url = f"{settings.site_base_url}/matches/{analysis['slug']}/"
        reply_text = f"Full KMI-style VAR audit, sources & precedent table: {archive_url}"
        reply_resp = client_v2.create_tweet(text=reply_text, in_reply_to_tweet_id=tweet_id)
        reply_id = str(reply_resp.data["id"])

    return {
        "posted": True,
        "tweet_id": tweet_id,
        "reply_id": reply_id,
        "url": f"https://x.com/i/web/status/{tweet_id}",
    }
