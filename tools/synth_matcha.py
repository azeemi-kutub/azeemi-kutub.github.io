"""Synthesize prepared Urdu text with the local Matcha Urdu model (CPU, free).

Usage: synth_matcha.py <in.txt> <out.mp3> [--speed 1.0] [--temp 0.667] [--max-words N]
"""
import argparse
import json
import subprocess
import sys
import tempfile
from pathlib import Path

import imageio_ffmpeg
import numpy as np
import onnxruntime as ort
import soundfile as sf
import torch
from vocos import Vocos

sys.path.insert(0, str(Path(__file__).parent))
from urdu_prep import sentences, units  # noqa: E402

M = Path(__file__).parent / "models" / "matcha"
SR = 22050
PAUSE = {"title": 1.5, "heading": 1.0, "para": 0.7, "sentence": 0.28}


def load_vocoder():
    """BSC-LT/vocos-mel-22khz with stock vocos: only decoding is used, so drop the
    mel-extractor options the stock library does not know (f_min, f_max, norm, mel_scale)."""
    import yaml
    from huggingface_hub import hf_hub_download
    repo = "BSC-LT/vocos-mel-22khz"
    cfg = yaml.safe_load(open(hf_hub_download(repo, "config.yaml")))
    for k in ("f_min", "f_max", "norm", "mel_scale"):
        cfg["feature_extractor"]["init_args"].pop(k, None)
    with tempfile.NamedTemporaryFile("w", suffix=".yaml", delete=False) as f:
        yaml.safe_dump(cfg, f)
    model = Vocos.from_hparams(f.name)
    model.load_state_dict(torch.load(hf_hub_download(repo, "pytorch_model.bin"), map_location="cpu"), strict=False)
    return model.eval()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("inp"); ap.add_argument("out")
    ap.add_argument("--speed", type=float, default=1.0, help=">1 slower")
    ap.add_argument("--temp", type=float, default=0.667)
    ap.add_argument("--max-words", type=int, default=0)
    a = ap.parse_args()

    stoi = json.load(open(M / "vocab.json", encoding="utf-8"))
    space = stoi[" "]
    missing = set()
    sess = ort.InferenceSession(str(M / "matcha_tts.onnx"), providers=["CPUExecutionProvider"])
    vocos = load_vocoder()

    def tts(text):
        ids = []
        for ch in text:
            if ch not in stoi:
                missing.add(ch)
            ids.append(stoi.get(ch, space))
        inter = [0] * (len(ids) * 2 + 1)
        inter[1::2] = ids
        mel, _ = sess.run(None, {"x": np.array([inter], dtype=np.int64),
                                 "x_lengths": np.array([len(inter)], dtype=np.int64),
                                 "scales": np.array([a.temp, a.speed], dtype=np.float32)})
        with torch.no_grad():
            return vocos.decode(torch.from_numpy(mel)).squeeze().numpy()

    chunks, words = [], 0
    for kind, text in units(Path(a.inp).read_text(encoding="utf-8")):
        for s in sentences(text):
            chunks.append(tts(s))
            chunks.append(np.zeros(int(PAUSE["sentence"] * SR), dtype=np.float32))
        chunks.append(np.zeros(int(PAUSE[kind] * SR), dtype=np.float32))
        words += len(text.split())
        if a.max_words and words >= a.max_words:
            break
    audio = np.concatenate(chunks)
    audio = audio / max(1e-6, np.abs(audio).max()) * 0.9
    with tempfile.TemporaryDirectory() as td:
        wav = Path(td) / "o.wav"
        sf.write(wav, audio, SR)
        subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), "-y", "-loglevel", "error", "-i", str(wav),
                        "-ac", "1", "-b:a", "64k", a.out], check=True)
    if missing:
        print("chars not in model vocab (read as space):", "".join(sorted(missing)), file=sys.stderr)
    print(f"{a.out}: {words} words, {len(audio) / SR:.0f}s audio")


main()
