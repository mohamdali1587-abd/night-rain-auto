"""Regenerate the episode artwork and set it as an existing video's thumbnail.

Used when the thumbnail has to be replaced without re-rendering the episode:
  python scripts/set_thumbnail.py --video-id <id> --minutes 60 --night 1
"""
import argparse, os, sys
import numpy as np
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload

import make_episode as m

SCOPES = ["https://www.googleapis.com/auth/youtube.upload",
          "https://www.googleapis.com/auth/youtube.readonly"]


def client():
    creds = Credentials(
        None,
        refresh_token=os.environ["YT_REFRESH_TOKEN"],
        client_id=os.environ["YT_CLIENT_ID"],
        client_secret=os.environ["YT_CLIENT_SECRET"],
        token_uri="https://oauth2.googleapis.com/token",
        scopes=SCOPES,
    )
    return build("youtube", "v3", credentials=creds, cache_discovery=False)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--video-id", required=True)
    p.add_argument("--minutes", type=int, default=60)
    p.add_argument("--night", type=int, default=1)
    p.add_argument("--seed", type=int, default=41)
    a = p.parse_args()

    out = "out"
    os.makedirs(out, exist_ok=True)
    rng = np.random.default_rng(a.seed)
    bg = m.background(rng, os.path.join(out, "bg.png"))
    label = m.length_label(a.minutes)
    head, sub = m.title_parts(label, a.night)
    titled = m.draw_overlay(bg, head, sub, os.path.join(out, "bg_titled.png"))
    thumb = os.path.join(out, "thumb.jpg")
    m.thumbnail(titled, thumb)

    yt = client()
    yt.thumbnails().set(videoId=a.video_id, media_body=MediaFileUpload(thumb)).execute()
    print("thumbnail set for", a.video_id, os.path.getsize(thumb), "bytes")
    return 0


if __name__ == "__main__":
    sys.exit(main())
