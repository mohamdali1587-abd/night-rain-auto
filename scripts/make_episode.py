"""Render one Night Rain episode: seamless visual loop + unique rain audio.

Outputs in --out:
  episode.mp4, thumbnail.png, title.txt, description.txt
"""
import argparse, os, subprocess, random, json, datetime
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy.signal import butter, lfilter, fftconvolve
from scipy.io import wavfile

W, H, FPS, NF = 1920, 1080, 24, 240          # 10 s loop at 24 fps
PERIOD = 1200.0
SR = 48000


def background(rng, path):
    hz = 0.72
    arr = np.zeros((H, W, 3), np.float32)
    for y in range(H):
        t = y / (H - 1)
        if t < hz:
            k = (t / hz) ** 1.6
            c = np.array([5, 8, 14], np.float32) * (1 - k) + np.array([26, 42, 50], np.float32) * k
        else:
            k = (t - hz) / (1 - hz)
            c = np.array([26, 42, 50], np.float32) * (1 - k) + np.array([7, 12, 16], np.float32) * k
        arr[y, :, :] = c
    hy = int(H * hz)
    for y in range(hy - 160, hy):
        w = np.exp(-((hy - y) / 90.0) ** 2) * 0.55
        arr[y, :, 0] += w * 60; arr[y, :, 1] += w * 38; arr[y, :, 2] += w * 14
    sky = Image.new("L", (W, H), 0)
    d = ImageDraw.Draw(sky)
    x = 0
    while x < W:
        bw = int(rng.uniform(45, 170)); bh = int(rng.uniform(55, 230))
        d.rectangle([x, hy - bh, x + bw, H], fill=255)
        if rng.random() < 0.25:
            d.rectangle([x + bw // 3, hy - bh - 30, x + bw // 3 + 12, hy - bh], fill=255)
        x += bw + int(rng.uniform(2, 14))
    mask = np.array(sky.filter(__import__("PIL.ImageFilter", fromlist=["x"]).GaussianBlur(1.2))).astype(np.float32) / 255.0
    arr = arr * (1 - mask[:, :, None]) + np.array([3, 5, 8], np.float32) * mask[:, :, None]
    win = Image.new("RGB", (W, H), (0, 0, 0)); dw = ImageDraw.Draw(win)
    for _ in range(420):
        wx = int(rng.integers(0, W)); wy = int(rng.integers(hy - 190, hy - 6))
        if mask[wy, wx] < 0.5:
            continue
        dw.rectangle([wx, wy, wx + 2, wy + 3],
                     fill=(int(rng.uniform(180, 255)), int(rng.uniform(140, 200)), int(rng.uniform(70, 130))))
    from PIL import ImageFilter
    win = win.filter(ImageFilter.GaussianBlur(1.6))
    arr = arr + np.array(win, np.float32) * 0.85
    bokeh = np.zeros((H, W, 3), np.float32)

    def blob(cx, cy, r, col, amp):
        y0, y1 = max(0, int(cy - 2.2 * r)), min(H, int(cy + 2.2 * r))
        x0, x1 = max(0, int(cx - 2.2 * r)), min(W, int(cx + 2.2 * r))
        if y0 >= y1 or x0 >= x1:
            return
        gy, gx = np.mgrid[y0:y1, x0:x1]
        dd = np.sqrt((gx - cx) ** 2 + (gy - cy) ** 2)
        m = np.clip(1 - (dd / (r * 1.35)) ** 2, 0, 1) ** 2.2 * amp
        for i in range(3):
            bokeh[y0:y1, x0:x1, i] += m * col[i]

    for _ in range(22):
        blob(rng.uniform(-60, W + 60), rng.uniform(hy - 150, hy + 40), rng.uniform(10, 44),
             np.array([255, 175, 85], np.float32) * rng.uniform(0.6, 1.0), rng.uniform(0.35, 0.8))
    for _ in range(10):
        blob(rng.uniform(0, W), rng.uniform(hy - 120, hy + 20), rng.uniform(8, 26),
             np.array([150, 195, 255], np.float32), rng.uniform(0.25, 0.55))
    arr = arr + bokeh * 0.9
    gy, gx = np.mgrid[0:H, 0:W]
    v = np.sqrt(((gx - W / 2) / (W * 0.60)) ** 2 + ((gy - H / 2) / (H * 0.62)) ** 2)
    arr = np.clip(arr * np.clip(1.02 - 0.50 * v ** 2, 0.20, 1.0)[:, :, None], 0, 255).astype(np.uint8)
    Image.fromarray(arr, "RGB").save(path)
    return path


def loop_video(bg_path, out_path, rng):
    bg = Image.open(bg_path).convert("RGBA")
    layers = [dict(n=150, k=2, ln=(14, 34), al=(28, 60), wd=1),
              dict(n=95, k=3, ln=(30, 66), al=(45, 90), wd=1),
              dict(n=55, k=4, ln=(60, 130), al=(60, 120), wd=2)]
    streaks = []
    for L in layers:
        for _ in range(L["n"]):
            streaks.append((rng.uniform(-80, W + 60), rng.uniform(0, PERIOD), L["k"],
                            rng.uniform(*L["ln"]), int(rng.uniform(*L["al"])), L["wd"]))
    ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
                           "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-c:v", "libx264",
                           "-preset", "medium", "-crf", "19", "-pix_fmt", "yuv420p", "-an", out_path],
                          stdin=subprocess.PIPE)
    step = PERIOD / NF
    for f in range(NF):
        ov = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(ov)
        for x0, y0, k, ln, al, wd in streaks:
            y = ((y0 + k * step * f) % PERIOD) - 170.0
            d.line([(x0, y), (x0 + ln * 0.13, y + ln)], fill=(210, 228, 238, al), width=wd)
        ff.stdin.write(Image.alpha_composite(bg, ov).convert("RGB").tobytes())
    ff.stdin.close(); ff.wait()


def rain_audio(path, minutes, seed):
    n = SR * 60 * minutes
    rng = np.random.default_rng(seed)
    def band(x, lo, hi, o=2):
        b, a = butter(o, [lo / (SR / 2), hi / (SR / 2)], btype="band"); return lfilter(b, a, x).astype(np.float32)
    def lp(x, c, o=2):
        b, a = butter(o, c / (SR / 2), btype="low"); return lfilter(b, a, x).astype(np.float32)
    def norm(x):
        return x / (np.std(x) + 1e-9)
    t = np.arange(n, dtype=np.float32) / SR
    chans = []
    for c in range(2):
        hiss = norm(0.75 * band(rng.standard_normal(n).astype(np.float32), 280, 9500)
                    + 0.45 * norm(lp(band(rng.standard_normal(n).astype(np.float32), 280, 9500), 700, 1)))
        body = norm(band(rng.standard_normal(n).astype(np.float32), 240, 1300))
        rumble = norm(lp(rng.standard_normal(n).astype(np.float32), 95))
        imp = np.zeros(n, np.float32)
        idx = rng.integers(0, n, int(minutes * 60 * 70)); imp[idx] = rng.uniform(0.2, 1.0, len(idx))
        kl = int(SR * 0.035)
        kern = band((rng.standard_normal(kl) * np.exp(-np.linspace(0, 1, kl) * 9)).astype(np.float32), 1800, 6500)
        patter = norm(fftconvolve(imp, kern, mode="full")[:n])
        imp2 = np.zeros(n, np.float32)
        idx2 = rng.integers(0, n, int(minutes * 60 * 5)); imp2[idx2] = rng.uniform(0.4, 1.0, len(idx2))
        kl2 = int(SR * 0.09)
        kern2 = band((rng.standard_normal(kl2) * np.exp(-np.linspace(0, 1, kl2) * 6)).astype(np.float32), 450, 1400)
        drips = norm(fftconvolve(imp2, kern2, mode="full")[:n])
        env = lp(rng.standard_normal(n).astype(np.float32), 9); env = 0.82 + 0.18 * np.tanh(norm(env) * 0.8)
        swell = (1 + 0.10 * np.sin(2 * np.pi * (0.013 + 0.005 * c) * t + rng.uniform(0, 6.28))
                 + 0.06 * np.sin(2 * np.pi * (0.031 + 0.007 * c) * t + rng.uniform(0, 6.28))
                 + 0.04 * np.sin(2 * np.pi * 0.071 * t + rng.uniform(0, 6.28)))
        mix = 0.55 * hiss * env + 0.30 * body * env + 0.26 * rumble + 0.55 * patter + 0.30 * drips
        out = np.zeros_like(mix)
        for dly, g in [(1557, 0.72), (1617, 0.70), (1491, 0.73), (1422, 0.71), (1277, 0.69)]:
            b = np.zeros(dly + 1); b[0] = 1; a = np.zeros(dly + 1); a[0] = 1; a[dly] = -g
            out += lfilter(b, a, mix)
        out /= 5.0
        for dly, g in [(225, 0.5), (556, 0.5)]:
            b = np.zeros(dly + 1); b[0] = -g; b[dly] = 1
            a = np.zeros(dly + 1); a[0] = 1; a[dly] = -g
            out = lfilter(b, a, out)
        chans.append(((mix * swell) * 0.82 + out * 0.18).astype(np.float32))
    st = np.stack(chans, 1)
    st /= np.max(np.abs(st)); st *= 0.85
    wavfile.write(path, SR, st)


def length_label(minutes):
    """Human length for the title/description, from the real episode minutes."""
    if minutes < 60:
        return f"{minutes} Minutes"
    h, m = divmod(minutes, 60)
    head = "1 Hour" if h == 1 else f"{h} Hours"
    return head if m == 0 else f"{head} {m} Minutes"


def probe_duration(path):
    try:
        out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                              "-of", "default=nw=1:nk=1", path],
                             capture_output=True, text=True, check=True).stdout.strip()
        return float(out)
    except Exception:
        return None


TITLE_PATTERNS = [
    ("RAIN SOUNDS FOR SLEEPING", "{len} OF HEAVY RAIN ON A WINDOW"),
    ("HEAVY RAIN FOR DEEP SLEEP", "{len} RAIN SOUNDS - NO MUSIC"),
    ("RAIN ON A WINDOW FOR SLEEP", "{len} OF RELAXING RAIN SOUNDS"),
    ("{len} OF RAIN SOUNDS", "FOR SLEEP, STUDY AND RELAXATION"),
    ("RAIN SOUNDS FOR DEEP SLEEP", "{len} OF HEAVY RAIN AT NIGHT"),
    ("{len} HEAVY RAIN SOUNDS", "FOR SLEEPING AND RELAXATION"),
    ("NIGHT RAIN FOR SLEEP", "{len} OF RAIN ON A WINDOW"),
]


def title_parts(label, night):
    """Headline + subtitle for the title, description and the on-image text.

    Titles lead with the terms people search in this niche; the pair rotates
    with the episode number so the channel does not look like one repeated video.
    """
    head, sub = TITLE_PATTERNS[(night - 1) % len(TITLE_PATTERNS)]
    return head.format(len=label.upper()), sub.format(len=label.upper())


SMALL_WORDS = {"For", "On", "Of", "And", "A", "An", "At", "The", "In", "To"}


def sentence_case(text):
    """Mixed case for the YouTube title; the picture keeps the capitals."""
    words = [w.capitalize() if w.isupper() else w for w in text.split()]
    out = []
    for i, w in enumerate(words):
        core = w.strip(".,")
        out.append(w.lower() if i and core in SMALL_WORDS else w)
    return " ".join(out)


def draw_overlay(bg_path, head, sub, out_path):
    """Bake the title onto the background so it is in every frame.

    Custom thumbnails need channel verification, so the frame YouTube picks is
    the only thumbnail we control; the text has to live in the picture.
    """
    from PIL import ImageFilter
    im = Image.open(bg_path).convert("RGB")
    w, h = im.size
    band = Image.new("L", (w, h), 0)
    d = ImageDraw.Draw(band)
    for y in range(int(h * 0.62), h):
        d.line([(0, y), (w, y)], fill=int(150 * max(0.0, (y - h * 0.62) / (h * 0.38)) ** 1.2))
    im = Image.composite(Image.new("RGB", (w, h), (0, 0, 0)), im, band)
    dr = ImageDraw.Draw(im)
    try:
        F = lambda n, s: ImageFont.truetype(f"/usr/share/fonts/truetype/quicksand/Quicksand-{n}.ttf", s)
    except Exception:
        F = lambda n, s: ImageFont.load_default()
    dr.text((96, int(h * 0.70)), head, font=F("Bold", 84), fill=(244, 247, 250))
    dr.text((100, int(h * 0.70) + 104), sub, font=F("Medium", 44), fill=(206, 219, 230))
    dr.rectangle([96, int(h * 0.70) + 176, 236, int(h * 0.70) + 182], fill=(214, 170, 90))
    im.save(out_path)
    return out_path


def thumbnail(frame_png, out_png, title="Night Rain", sub=""):
    """1280x720 thumbnail from a video frame.

    The frame already carries the title baked into the picture, so nothing is
    drawn here: the old version drew the text a second time and clipped it.
    """
    from PIL import ImageEnhance
    im = Image.open(frame_png).convert("RGB").resize((1280, 720), Image.LANCZOS)
    im = ImageEnhance.Contrast(im).enhance(1.08)
    im = ImageEnhance.Brightness(im).enhance(1.05)
    im.save(out_png, quality=92)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--minutes", type=int, default=60)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--out", default="out")
    ap.add_argument("--title", default="Night Rain")
    ap.add_argument("--night", type=int, default=0,
                    help="episode number in the nightly series; 0 = derive from the date")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    rng = np.random.default_rng(a.seed or random.randint(1, 10 ** 6))
    bg = background(rng, os.path.join(a.out, "background.png"))
    label_now = length_label(a.minutes)
    night_now = a.night or (datetime.date.today() - datetime.date(2026, 12, 20)).days + 1
    head_now, sub_now = title_parts(label_now, night_now)
    bg = draw_overlay(bg, head_now, sub_now, os.path.join(a.out, "background_titled.png"))
    loop = os.path.join(a.out, "loop.mp4")
    loop_video(bg, loop, rng)
    wav = os.path.join(a.out, "rain.wav")
    rain_audio(wav, a.minutes, int(rng.integers(1, 10 ** 6)))
    ep = os.path.join(a.out, "episode.mp4")
    target = a.minutes * 60
    loops = max(1, int(round(target / (NF / FPS))))
    # Cut just under the nominal length: AAC frame padding pushes a plain
    # "-t 900" container to 900.06 s, which YouTube rounds up to 15:01 and that
    # tips the episode over the 15-minute upload limit. Retry shorter until the
    # container duration fits.
    cut = target - 0.1
    dur = None
    for _ in range(3):
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-stream_loop", str(loops), "-i", loop,
                        "-i", wav, "-t", f"{cut:.2f}",
                        "-af", "loudnorm=I=-18:TP=-2:LRA=11,afade=t=in:st=0:d=2",
                        "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart",
                        "-shortest", ep], check=True)
        dur = probe_duration(ep)
        if dur is None or dur <= target:
            break
        cut -= 0.5
    thumb = os.path.join(a.out, "thumbnail.png")
    frame = os.path.join(a.out, "frame.png")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", "5", "-i", loop,
                    "-frames:v", "1", frame], check=True)
    label = length_label(a.minutes)
    night = a.night or (datetime.date.today() - datetime.date(2026, 12, 20)).days + 1
    head, sub = title_parts(label, night)
    thumbnail(frame, thumb, title=head, sub=sub)
    open(os.path.join(a.out, "title.txt"), "w").write(
        f"{sentence_case(head)} - {sentence_case(sub)} (Night {night})")
    open(os.path.join(a.out, "description.txt"), "w").write(
        f"{label} of rain sounds for sleeping, studying and relaxing. Heavy rain on a window at night, "
        "no music and no talking, so nothing here will wake you up.\n\n"
        "The audio and the picture are generated from scratch for this episode, so nothing here is "
        "reused from another creator.\n\n"
        "Good for:\n"
        "- falling asleep and staying asleep\n"
        "- blocking out noise while you study or work\n"
        "- winding down at the end of the day\n\n"
        f"Length: {label.lower()}. Headphones or speakers both work. Loop it and let the night pass.\n\n"
        "New rain episodes land on this channel every day. If this one helps you sleep, subscribe.\n\n"
        "#rainsounds #rainsoundsforsleeping #heavyrain #rainonwindow #sleepsounds #whitenoise "
        "#deepsleep #studysounds")
    print(json.dumps({"episode": ep, "minutes": a.minutes, "duration_s": dur, "night": night,
                      "title": open(os.path.join(a.out, "title.txt")).read()}))


if __name__ == "__main__":
    main()
