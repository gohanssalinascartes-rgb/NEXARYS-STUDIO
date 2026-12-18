"""Download open model weights on the GPU host, not the phone. No voice recordings bundled."""
from huggingface_hub import snapshot_download
if __name__ == '__main__':
    for model in ('Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign','Qwen/Qwen3-TTS-12Hz-1.7B-Base'):
        snapshot_download(repo_id=model)
