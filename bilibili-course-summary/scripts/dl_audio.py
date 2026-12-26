# -*- coding: utf-8 -*-
"""下载高等数学（上）合集 28 集音频到 _gaoshu/audio/lecNN.m4s"""
import io, os, sys, time, json, urllib.request, urllib.parse

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

# 可配置：COURSE_ROOT=工作目录（默认 D:\inner class\_gaoshu），COURSE_BVID=合集的首个 BV（默认高数上）
BVID = os.environ.get("COURSE_BVID", "BV1TptPeQEsW")
HDR = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36",
    "Referer": f"https://www.bilibili.com/video/{BVID}",
}

ROOT = os.environ.get("COURSE_ROOT", r"D:\inner class\_gaoshu")
AUD = os.path.join(ROOT, "audio")
os.makedirs(AUD, exist_ok=True)


def get(url, binary=False):
    req = urllib.request.Request(url, headers=HDR)
    with urllib.request.urlopen(req, timeout=60) as r:
        data = r.read()
    return data if binary else json.loads(data.decode("utf-8"))


meta_path = os.path.join(ROOT, "collection.json")
if os.path.exists(meta_path):
    meta = json.load(open(meta_path, encoding="utf-8"))
else:
    v = get(f"https://api.bilibili.com/x/web-interface/view?bvid={BVID}")
    eps = []
    for sec in v["data"]["ugc_season"]["sections"]:
        for ep in sec["episodes"]:
            eps.append({"bvid": ep["bvid"], "aid": ep["aid"], "cid": ep["cid"],
                        "title": ep["title"], "section": sec["title"], "duration": ep.get("duration")})
    meta = {"season": v["data"]["ugc_season"]["title"], "episodes": eps}
    json.dump(meta, open(meta_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

for i, ep in enumerate(meta["episodes"], 1):
    out = os.path.join(AUD, f"lec{i:02d}.m4s")
    if os.path.exists(out) and os.path.getsize(out) > 100_000:
        print(f"lec{i:02d} 已存在，跳过", flush=True)
        continue
    try:
        p = get(f"https://api.bilibili.com/x/player/playurl?avid={ep['aid']}&cid={ep['cid']}&qn=16&fnval=16&fourk=1")
        audios = p["data"]["dash"]["audio"]
        url = sorted(audios, key=lambda a: a["bandwidth"])[-1]["baseUrl"]
        t0 = time.time()
        data = get(url, binary=True)
        open(out, "wb").write(data)
        print(f"lec{i:02d} {len(data)/1e6:.1f}MB {time.time()-t0:.1f}s  {ep['title'][:30]}", flush=True)
        time.sleep(1.5)
    except Exception as e:
        print(f"lec{i:02d} 失败: {e!r}", flush=True)
