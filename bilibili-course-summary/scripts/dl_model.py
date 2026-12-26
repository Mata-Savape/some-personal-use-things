# -*- coding: utf-8 -*-
"""从 ModelScope 下载 faster-whisper large-v3 模型文件到本地目录"""
import io, os, sys, json, time, urllib.request, urllib.parse

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

REPO = "pengzhendong/faster-whisper-large-v3"
DEST = os.path.join(os.environ.get("COURSE_ROOT", r"D:\inner class\_gaoshu"), "models", "faster-whisper-large-v3")
os.makedirs(DEST, exist_ok=True)

api = f"https://www.modelscope.cn/api/v1/models/{REPO}/repo/files?Revision=master&Root="
d = json.loads(urllib.request.urlopen(urllib.request.Request(api, headers={"User-Agent": "Mozilla/5.0"}), timeout=30).read())
files = [(f["Name"], f.get("Size")) for f in d["Data"]["Files"] if f["Name"] not in (".gitattributes", "README.md")]
print("files:", files, flush=True)

for name, size in files:
    out = os.path.join(DEST, name)
    if os.path.exists(out) and size and os.path.getsize(out) == size:
        print("skip", name, flush=True)
        continue
    url = f"https://www.modelscope.cn/models/{REPO}/resolve/master/{urllib.parse.quote(name)}"
    t0 = time.time()
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=60) as r, open(out + ".part", "wb") as f:
        total = 0
        while True:
            b = r.read(1 << 20)
            if not b:
                break
            f.write(b)
            total += len(b)
            if total % (100 << 20) < (1 << 20):
                print(f"  {name} {total/1e6:.0f}MB {time.time()-t0:.0f}s", flush=True)
    os.replace(out + ".part", out)
    print(f"done {name} {os.path.getsize(out)/1e6:.1f}MB in {time.time()-t0:.1f}s", flush=True)
