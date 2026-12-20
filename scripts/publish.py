"""Upload one episode to the Night Rain YouTube channel.

Environment (GitHub Actions secrets):
  YT_CLIENT_ID, YT_CLIENT_SECRET, YT_REFRESH_TOKEN
"""
import argparse, os, sys
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload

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
    p.add_argument("--file", required=True)
    p.add_argument("--title", required=True)
    p.add_argument("--description-file", required=True)
    p.add_argument("--tags", default="rain,rain sounds,sleep,study,relax,ambience")
    p.add_argument("--thumbnail")
    p.add_argument("--privacy", default="private", choices=["private", "unlisted", "public"])
    p.add_argument("--publish-at", help="RFC3339 time; sets a scheduled public release")
    a = p.parse_args()

    desc = open(a.description_file, encoding="utf-8").read()
    body = {
        "snippet": {
            "title": a.title[:100],
            "description": desc[:4900],
            "tags": [t.strip() for t in a.tags.split(",") if t.strip()],
            "categoryId": "10",  # Music
            "defaultLanguage": "en",
            "defaultAudioLanguage": "en",
        },
        "status": {
            "privacyStatus": a.privacy,
            "selfDeclaredMadeForKids": False,
            "embeddable": True,
        },
    }
    if a.publish_at:
        body["status"]["privacyStatus"] = "private"
        body["status"]["publishAt"] = a.publish_at

    yt = client()
    media = MediaFileUpload(a.file, chunksize=8 * 1024 * 1024, resumable=True,
                            mimetype="video/mp4")
    req = yt.videos().insert(part="snippet,status", body=body, media_body=media)
    resp = None
    while resp is None:
        status, resp = req.next_chunk()
        if status:
            print(f"upload {int(status.progress() * 100)}%", flush=True)
    vid = resp["id"]
    print("video id:", vid)
    if a.thumbnail and os.path.exists(a.thumbnail):
        # Custom thumbnails need the channel's phone verification. Until then
        # YouTube answers 403 and the upload itself is fine, so never fail the
        # run over the thumbnail.
        try:
            yt.thumbnails().set(videoId=vid, media_body=MediaFileUpload(a.thumbnail)).execute()
            print("thumbnail set")
        except Exception as exc:
            print("thumbnail skipped:", exc)
    print("https://youtu.be/" + vid)


if __name__ == "__main__":
    sys.exit(main())
