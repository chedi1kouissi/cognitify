import os
import urllib.request
import sys

def report(block_num, block_size, total_size):
    downloaded = block_num * block_size
    percent = downloaded * 100 / total_size
    if downloaded % (block_size * 1000) == 0:
        sys.stdout.write(f"\rDownloaded {downloaded / 1024 / 1024:.2f} MB of {total_size / 1024 / 1024:.2f} MB ({percent:.2f}%)")
        sys.stdout.flush()

os.makedirs('models', exist_ok=True)
url = "https://huggingface.co/TheBloke/TinyLlama-1.1B-Chat-v1.0-GGUF/resolve/main/tinyllama-1.1b-chat-v1.0.Q4_K_M.gguf"
dest = "models/tinyllama-1.1b-chat-v1.0.Q4_K_M.gguf"

print(f"Downloading model directly to {dest}...")
urllib.request.urlretrieve(url, dest, reporthook=report)
print("\nDownload complete!")
