# Night Rain

Faceless rain-ambience channel. Everything is generated: no stock footage, no music library, no third-party audio.

Channel: https://www.youtube.com/channel/UCP7nYgZN2cX6O03TPS6iWew (@nightraindaily)

## How an episode is made

`scripts/make_episode.py` builds one episode from a seed:

1. **Background** - night skyline drawn with Pillow: gradient sky, building silhouettes, lit windows, bokeh street lights, vignette.
2. **Visual loop** - 240 frames (10 s at 24 fps) of rain streaks on three depth layers. Positions wrap modulo a fixed period, so frame 240 is frame 0: a seamless loop.
3. **Audio** - synthesised stereo rain: pink-tilted noise bed, low body, dense patter impulses through short resonant kernels, occasional drips, 95 Hz rumble, Schroeder reverb, slow intensity swells. Normalised to -18 LUFS.
4. **Mux** - `ffmpeg -stream_loop N -i loop.mp4 -i rain.wav -c:v copy`. The video is stream-copied, so a 1-hour episode costs minutes of CPU, and the audio is unique for the whole length with no loop seam.
5. **Thumbnail, title, description** written next to the video.

## Upload

`scripts/upload.py` uses the YouTube Data API v3 resumable upload with three secrets:

- `YT_CLIENT_ID`
- `YT_CLIENT_SECRET`
- `YT_REFRESH_TOKEN` (issued for the Night Rain channel)

Default privacy is `private`. Pass `--publish-at` to schedule a public release instead.

## Running it

    pip install -r requirements.txt
    sudo apt-get install -y ffmpeg
    python scripts/make_episode.py --minutes 60 --out out
    python scripts/upload.py --file out/episode.mp4 --title "$(cat out/title.txt)" \
        --description-file out/description.txt --thumbnail out/thumbnail.png --privacy private

## Automation

`.github/workflows/daily.yml` runs on a schedule and on demand. The same pattern as the other channel: a Supabase pg_cron job calls `workflow_dispatch`, because GitHub's own cron drifts by hours.

The OAuth app behind the upload token must stay in **Production**. In Testing, Google expires the refresh token every 7 days.
