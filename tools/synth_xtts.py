"""Synthesize prepared Urdu text with the local Urdu fine-tuned XTTS-v2 model (CPU, free).

Usage: synth_xtts.py <in.txt> <out.mp3> --ref voice.wav [--temp 0.3] [--speed 1.0] [--max-words N]
"""
import argparse
import importlib.util
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import imageio_ffmpeg
import numpy as np
import soundfile as sf
import torch

sys.path.insert(0, str(Path(__file__).parent))
from urdu_prep import sentences, units  # noqa: E402

M = Path(__file__).parent / "models" / "xtts-urdu"
SR = 24000
PAUSE = {"title": 1.5, "heading": 1.0, "para": 0.7, "sentence": 0.25}


def load_model():
    # Use the Urdu-aware tokenizer shipped with the fine-tune instead of patching site-packages
    spec = importlib.util.spec_from_file_location("urdu_xtts_tokenizer", M / "tokenizer.py")
    tok = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(tok)
    import TTS.tts.models.xtts as xtts_mod
    xtts_mod.VoiceBpeTokenizer = tok.VoiceBpeTokenizer
    xtts_mod.split_sentence = tok.split_sentence
    from TTS.tts.configs.xtts_config import XttsConfig
    cfg = XttsConfig()
    cfg.load_json(str(M / "config.json"))
    model = xtts_mod.Xtts.init_from_config(cfg)
    model.load_checkpoint(cfg, checkpoint_path=str(M / "model.pth"), vocab_path=str(M / "vocab.json"),
                          use_deepspeed=False)
    model.eval()
    return model


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("inp"); ap.add_argument("out")
    ap.add_argument("--ref", required=True, help="clean 6-15 s recording of the voice to use")
    ap.add_argument("--temp", type=float, default=0.3)
    ap.add_argument("--speed", type=float, default=1.0)
    ap.add_argument("--max-words", type=int, default=0)
    a = ap.parse_args()

    torch.set_num_threads(max(1, torch.get_num_threads()))
    model = load_model()
    lat, emb = model.get_conditioning_latents(audio_path=[a.ref], gpt_cond_len=model.config.gpt_cond_len,
                                              max_ref_length=model.config.max_ref_len,
                                              sound_norm_refs=model.config.sound_norm_refs)
    chunks, words, t0 = [], 0, time.time()
    for kind, text in units(Path(a.inp).read_text(encoding="utf-8")):
        for s in sentences(text, max_chars=140):
            with torch.no_grad():
                out = model.inference(text=s, language="ur", gpt_cond_latent=lat, speaker_embedding=emb,
                                      temperature=a.temp, speed=a.speed, repetition_penalty=5.0,
                                      enable_text_splitting=False)
            chunks.append(np.asarray(out["wav"], dtype=np.float32))
            chunks.append(np.zeros(int(PAUSE["sentence"] * SR), dtype=np.float32))
        chunks.append(np.zeros(int(PAUSE[kind] * SR), dtype=np.float32))
        words += len(text.split())
        print(f"  {words} words, {time.time() - t0:.0f}s", flush=True)
        if a.max_words and words >= a.max_words:
            break
    audio = np.concatenate(chunks)
    audio = audio / max(1e-6, np.abs(audio).max()) * 0.9
    with tempfile.TemporaryDirectory() as td:
        wav = Path(td) / "o.wav"
        sf.write(wav, audio, SR)
        subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), "-y", "-loglevel", "error", "-i", str(wav),
                        "-ac", "1", "-b:a", "64k", a.out], check=True)
    print(f"{a.out}: {words} words, {len(audio) / SR:.0f}s audio in {time.time() - t0:.0f}s")


main()
