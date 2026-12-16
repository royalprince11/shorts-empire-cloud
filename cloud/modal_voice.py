import base64
import io
import tempfile
from pathlib import Path
import modal

app = modal.App("empire-voice-clone")
hf_cache = modal.Volume.from_name("empire-hf-cache", create_if_missing=True)

image = (
    modal.Image.debian_slim(python_version="3.11")
    .apt_install("git", "ffmpeg", "libsndfile1")
    .pip_install(
        "torch",
        "torchaudio",
        "transformers>=4.46.0",
        "soundfile",
        "scipy",
        "numpy",
        "fastapi[standard]",
        "pydantic",
        "git+https://github.com/ai4bharat/IndicF5.git",
    )
)


@app.cls(
    image=image,
    cpu=4.0,
    memory=8192,
    timeout=600,
    volumes={"/root/.cache/huggingface": hf_cache},
)
class VoiceCloner:
    @modal.enter()
    def load_model(self):
        import torch
        from transformers import AutoModel

        torch.set_num_threads(4)
        self.model = AutoModel.from_pretrained("ai4bharat/IndicF5", trust_remote_code=True)

    @modal.fastapi_endpoint(method="POST")
    def speak(self, payload: dict):
        import numpy as np
        import soundfile as sf

        text = str(payload.get("text") or "").strip()
        ref_b64 = str(payload.get("ref_audio_b64") or "").strip()
        ref_text = str(payload.get("ref_text") or "").strip()
        if not text or not ref_b64:
            return {"error": "Missing text or ref_audio_b64"}

        with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tf:
            tf.write(base64.b64decode(ref_b64))
            ref_path = tf.name

        try:
            audio = self.model(text, ref_audio_path=ref_path, ref_text=ref_text)
            arr = np.asarray(audio)
            if arr.dtype == np.int16:
                arr = arr.astype(np.float32) / 32768.0
            buf = io.BytesIO()
            sf.write(buf, arr, 24000, format="WAV", subtype="PCM_16")
            return {"audio_b64": base64.b64encode(buf.getvalue()).decode("ascii"), "sample_rate": 24000}
        finally:
            Path(ref_path).unlink(missing_ok=True)
