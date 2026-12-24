"""Indic Parler-TTS worker, run by tools/audio.py with venv-parler's Python (its own environment):

  <FORGE_DATA_DIR>/venv-parler/Scripts/python.exe tools/tts_parler.py <job.json>

job.json: {"description": "...", "lines": ["text", ...], "outs": ["wav path", ...]}. The model loads once for all lines.
Model: ai4bharat/indic-parler-tts (Apache 2.0; gated: HF_TOKEN in .env, terms accepted on Hugging Face).
"""
import json, sys

import soundfile as sf
import torch
from parler_tts import ParlerTTSForConditionalGeneration
from transformers import AutoTokenizer

MODEL = "ai4bharat/indic-parler-tts"


def load_tokenizer(name):
    """Fast tokenizer when the repo ships one; else the slow sentencepiece one (converting slow to fast on the fly
    needs a newer protobuf than venv-parler has)."""
    try:
        return AutoTokenizer.from_pretrained(name)
    except (ImportError, AttributeError, ValueError) as e:
        print(f"fast tokenizer for {name} failed ({type(e).__name__}); using the slow one", file=sys.stderr, flush=True)
        return AutoTokenizer.from_pretrained(name, use_fast=False)


def main(job_path):
    job = json.loads(open(job_path, encoding="utf-8").read())
    device = "cuda:0" if torch.cuda.is_available() else "cpu"
    model = ParlerTTSForConditionalGeneration.from_pretrained(MODEL).to(device)
    tokenizer = load_tokenizer(MODEL)
    desc_tokenizer = load_tokenizer(model.config.text_encoder._name_or_path)
    desc = desc_tokenizer(job["description"], return_tensors="pt").to(device)
    for text, out in zip(job["lines"], job["outs"]):
        prompt = tokenizer(text, return_tensors="pt").to(device)
        gen = model.generate(input_ids=desc.input_ids, attention_mask=desc.attention_mask,
                             prompt_input_ids=prompt.input_ids, prompt_attention_mask=prompt.attention_mask)
        sf.write(out, gen.cpu().numpy().squeeze(), model.config.sampling_rate)
        print("wrote", out, flush=True)


if __name__ == "__main__":
    main(sys.argv[1])
