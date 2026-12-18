import shutil, urllib.request, sys
failed=False
for cmd in ("git","ffmpeg","ollama","nvidia-smi","npm"):
    ok=bool(shutil.which(cmd))
    print(cmd, "OK" if ok else "MISSING")
    failed |= not ok
for url in ("http://127.0.0.1:11434/api/tags","http://127.0.0.1:8188/system_stats"):
    try:
        with urllib.request.urlopen(url,timeout=5) as response: print(url,response.status)
    except Exception as e:
        print(url,e); failed=True
sys.exit(int(failed))
