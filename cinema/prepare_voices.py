"""Download only the original voice design model, without cloning weights."""
from huggingface_hub import snapshot_download
if __name__ == '__main__':
    snapshot_download(repo_id='Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign')
