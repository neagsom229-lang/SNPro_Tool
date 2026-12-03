import os
import sys
import time
import statistics
import psutil

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

def benchmark_whisper(pinned=False):
    import whisper
    wav = "tests/fixtures/sample_speech.wav"
    if not os.path.exists(wav):
        print(f"Error: {wav} does not exist.")
        return

    proc = psutil.Process(os.getpid())
    if pinned:
        try:
            proc.cpu_affinity([0, 1])
            print("CPU affinity pinned to [0, 1]")
        except Exception as e:
            print(f"Could not pin CPU affinity: {e}")

    results = {}
    models = ["tiny", "base", "small"]
    clip_duration = 15.0

    for model_name in models:
        load_times = []
        trans_times = []
        full_times = []
        peak_rss_list = []

        for run in range(3):
            import app.tools.ai_helpers as ai
            ai._WHISPER_MODEL_CACHE.clear()

            base_rss = proc.memory_info().rss / (1024 * 1024)
            peak_rss = base_rss

            t0 = time.time()
            m = whisper.load_model(model_name)
            load_time = time.time() - t0
            
            t1 = time.time()
            _ = m.transcribe(wav)
            trans_time = time.time() - t1
            full_time = time.time() - t0

            current_rss = proc.memory_info().rss / (1024 * 1024)
            if current_rss > peak_rss:
                peak_rss = current_rss

            load_times.append(load_time)
            trans_times.append(trans_time)
            full_times.append(full_time)
            peak_rss_list.append(peak_rss)

        median_load = statistics.median(load_times)
        median_trans = statistics.median(trans_times)
        median_full = statistics.median(full_times)
        median_rtf = median_trans / clip_duration
        median_rss = statistics.median(peak_rss_list)

        results[model_name] = {
            "load": median_load,
            "transcribe": median_trans,
            "full": median_full,
            "rtf": median_rtf,
            "rss": median_rss,
        }
        print(f"Model: {model_name:6s} | Load: {median_load:5.2f}s | Transcribe: {median_trans:5.2f}s | Full: {median_full:5.2f}s | RTF: {median_rtf:5.2f} | Peak RSS: {median_rss:6.1f} MB")

    return results

if __name__ == "__main__":
    print("=== Unpinned Whisper Benchmark ===")
    res_unpinned = benchmark_whisper(pinned=False)
    print("\n=== Pinned (2 Cores) Whisper Benchmark ===")
    res_pinned = benchmark_whisper(pinned=True)
    
    soft_limit = 600.0
    print("\n=== Derived Max Audio Duration ((600 / 2) / RTF at 2 cores) ===")
    for model_name, data in res_pinned.items():
        rtf = data["rtf"]
        max_dur = (soft_limit / 2.0) / rtf if rtf > 0 else float('inf')
        print(f"Model: {model_name:6s} | RTF: {rtf:5.2f} | Max Audio Duration: {max_dur:.1f}s ({max_dur/60:.1f} min)")
