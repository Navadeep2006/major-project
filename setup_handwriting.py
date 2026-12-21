from pathlib import Path
from huggingface_hub import snapshot_download

if __name__=='__main__':
    snapshot_download('microsoft/trocr-small-handwritten',
        local_dir=Path(__file__).parent/'models'/'handwriting',
        allow_patterns=['*.json','*.model','pytorch_model.bin'],max_workers=2)
