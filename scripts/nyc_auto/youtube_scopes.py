"""OAuth scopes for StateVerge YouTube CLI tools."""

SCOPES = [
    "https://www.googleapis.com/auth/youtube.upload",
    "https://www.googleapis.com/auth/youtube.readonly",
]

# Music channel rebrand + delete legacy uploads (token_music.json only).
MUSIC_SCOPES = [
    "https://www.googleapis.com/auth/youtube.upload",
    "https://www.googleapis.com/auth/youtube.readonly",
    "https://www.googleapis.com/auth/youtube.force-ssl",
]

# Full read/write (channels.update, videos.update status changes, bulk privacy
# edits, etc.) — youtube.force-ssl alone does NOT unlock videos.update status
# changes; only the bare "youtube" scope does. Re-auth a channel with this
# scope set (via youtube_auth_init.py --token <path>) when you need to do
# admin work beyond upload, e.g. bulk-publish or channel branding edits.
FULL_SCOPES = [
    "https://www.googleapis.com/auth/youtube.upload",
    "https://www.googleapis.com/auth/youtube.readonly",
    "https://www.googleapis.com/auth/youtube",
]

# FULL_SCOPES plus read-only YouTube Analytics. Needed to pull impressions,
# CTR and traffic sources - the numbers that separate "we lost distribution"
# from "our titles stopped working", which the Data API alone cannot tell apart.
ADMIN_SCOPES = FULL_SCOPES + [
    "https://www.googleapis.com/auth/yt-analytics.readonly",
]
