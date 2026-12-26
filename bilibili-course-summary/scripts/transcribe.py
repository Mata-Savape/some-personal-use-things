# -*- coding: utf-8 -*-
"""转写 _gaoshu/audio/lecNN.m4s -> out/lecNN.json + out/lecNN.txt
用法: python transcribe.py [起始集] [结束集]
"""
import io, os, sys, time, json, glob

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
os.environ["HF_HUB_OFFLINE"] = "1"
os.environ["HF_HUB_DISABLE_SYMLINKS_WARNING"] = "1"

ROOT = os.environ.get("COURSE_ROOT", r"D:\inner class\_gaoshu")
AUD = os.path.join(ROOT, "audio")
OUT = os.path.join(ROOT, "out")
MODEL_DIR = os.environ.get("WHISPER_MODEL_DIR") or os.path.join(ROOT, "models", "faster-whisper-large-v3")
os.makedirs(OUT, exist_ok=True)

# 让 ctranslate2 找到 pip 安装的 cublas/cudnn DLL
import glob as _glob, site as _site
_dll_dirs = []
for _sp in _site.getsitepackages():
    _dll_dirs += _glob.glob(os.path.join(_sp, "nvidia", "*", "bin")) + _glob.glob(os.path.join(_sp, "nvidia", "*", "lib"))
for _d in _dll_dirs:
    os.add_dll_directory(_d)
    os.environ["PATH"] = _d + os.pathsep + os.environ["PATH"]
print("DLL dirs:", _dll_dirs, flush=True)

from faster_whisper import WhisperModel


def decode_audio_16k(path):
    """用 PyAV 解码成 16k 单声道 float32 数组（绕开 faster-whisper 的 metadata_errors 兼容问题）。"""
    import av, numpy as np
    container = av.open(path)
    stream = container.streams.audio[0]
    stream.thread_type = "AUTO"
    resampler = av.audio.resampler.AudioResampler(format="flt", layout="mono", rate=16000)
    chunks = []
    for frame in container.decode(stream):
        for rf in resampler.resample(frame):
            chunks.append(rf.to_ndarray().reshape(-1))
    for rf in resampler.resample(None):
        chunks.append(rf.to_ndarray().reshape(-1))
    container.close()
    if not chunks:
        raise RuntimeError("no audio decoded: " + path)
    return np.concatenate(chunks).astype("float32")


start = int(sys.argv[1]) if len(sys.argv) > 1 else 1
end = int(sys.argv[2]) if len(sys.argv) > 2 else 28
model = WhisperModel(MODEL_DIR, device="cuda", compute_type="int8_float16")
print("model loaded", flush=True)

# 领域提示词，提升数学术语准确度
PROMPT = (
    "这是一节高等数学（同济八版）课程的视频讲解，讲解极限、导数、微分、中值定理、泰勒公式、不定积分、"
    "定积分、反常积分、微分方程等。用到术语：数列极限、函数极限、无穷小、等价无穷小、夹逼定理、连续与间断、"
    "导数定义、微分中值定理、罗尔定理、拉格朗日、柯西、泰勒、麦克劳林、洛必达、变限积分、牛顿莱布尼茨公式、"
    "换元积分、分部积分、有理函数、待定系数法。"
)

for i in range(start, end + 1):
    src = os.path.join(AUD, f"lec{i:02d}.m4s")
    if not os.path.exists(src):
        print(f"lec{i:02d} 无音频", flush=True)
        continue
    jpath = os.path.join(OUT, f"lec{i:02d}.json")
    tpath = os.path.join(OUT, f"lec{i:02d}.txt")
    if os.path.exists(jpath) and os.path.exists(tpath) and os.path.getsize(tpath) > 100:
        print(f"lec{i:02d} 已转写，跳过", flush=True)
        continue
    t0 = time.time()
    try:
        audio = decode_audio_16k(src)
        segments, info = model.transcribe(
            audio, language="zh", beam_size=5, vad_filter=True,
            condition_on_previous_text=False, initial_prompt=PROMPT,
            vad_parameters=dict(min_silence_duration_ms=500),
        )
        segs = []
        parts = []
        for s in segments:
            segs.append({"t0": round(s.start, 2), "t1": round(s.end, 2), "text": s.text.strip()})
            parts.append(s.text.strip())
        json.dump({"file": f"lec{i:02d}", "duration": info.duration, "segments": segs},
                  open(jpath, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        txt = ""
        cur = -1
        for s in segs:
            m = int(s["t0"] // 60)
            if m != cur:
                cur = m
                txt += f"\n[{cur:02d}:00] "
            txt += s["text"]
        open(tpath, "w", encoding="utf-8").write(txt.strip() + "\n")
        print(f"lec{i:02d} 完成 {len(segs)} 段 {info.duration/60:.1f}min 用时 {time.time()-t0:.0f}s "
              f"({info.duration/(time.time()-t0):.1f}x)", flush=True)
    except Exception as e:
        import traceback; traceback.print_exc()
        print(f"lec{i:02d} 失败: {e!r}", flush=True)
