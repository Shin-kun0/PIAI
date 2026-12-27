# Fine-Tuning (`Prompt Improver` / `PIAI`)

This directory contains the end-to-end **Qwen3.5-4B 16-bit LoRA** smoke test for Google Colab and Kaggle **Tesla T4** GPUs:

- [smoke_test.ipynb](smoke_test.ipynb) — End-to-end notebook: install → load `unsloth/Qwen3.5-4B` in 16-bit FP16 LoRA (`enable_thinking=False`) → train 20 steps on `dummy.jsonl` → save adapter → push to private Hugging Face repo → merge 16-bit weights → export GGUF via `llama.cpp` → print exact versions, step time, and peak VRAM.
- [dummy.jsonl](dummy.jsonl) — 20 synthetic `system`/`user`/`assistant` chat examples matching the `ImprovedPrompt` JSON contract (`D#`, `DB#`, `API#`, plus private-repo `limitations` and Arabic `lang="ar"` examples).

## How to Run

### Google Colab (T4)
1. Open `finetune/smoke_test.ipynb` in Colab and set `Runtime → Change runtime type → T4 GPU`.
2. Add a Hugging Face **Write** token named `HF_TOKEN` under **Secrets** (key icon in the left sidebar) and enable notebook access.
3. Run all cells top to bottom. If `PIAI` is not cloned in `/content`, Cell 4 prompts you to upload `finetune/dummy.jsonl`.
4. Copy the Markdown report printed by the final cell (Cell 12) into the **Smoke Test Run Record** section below.

### Kaggle (T4)
1. Upload `finetune/smoke_test.ipynb` (and `finetune/dummy.jsonl` as a dataset or cloned repo).
2. Enable `Accelerator → GPU T4 x1` and `Internet → On`; add `HF_TOKEN` under `Add-ons → Secrets`.
3. Run all cells top to bottom and paste Cell 12's output below.

## T4 & Qwen3.5-4B Workarounds Applied

- **16-bit LoRA (no 4-bit QLoRA):** `load_in_4bit=False` avoids Qwen3.5 hybrid-layer quantization degradation while fitting in ~10–11 GB VRAM on a 15 GB T4 via Unsloth.
- **No `bf16` on T4 (`sm_75`):** Forces `dtype=torch.float16`, `fp16=True`, `bf16=False`, sets `UNSLOTH_FP16_INIT_SCALE=8192` to prevent early FP16 GradScaler overflow/NaNs, and sets `PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True`.
- **Small context & batch size:** `max_seq_length=768` (fits all 20 dummy examples without truncation), `per_device_train_batch_size=1`, `gradient_accumulation_steps=2`, `optim="adamw_8bit"`, and `use_gradient_checkpointing="unsloth"`.
- **Unsloth import order:** Cell 2 verifies `transformers>=5.0.0` via `importlib.metadata` instead of importing `transformers`, keeping `import unsloth` strictly first in Cell 5.
- **Multimodal processor vs. text tokenizer:** Qwen3.5 can return a multimodal processor; Cell 5 isolates `.tokenizer` for `SFTTrainer` and copies `chat_template` from the processor if needed, then applies `enable_thinking=False`.
- **TRL version resilience:** Cell 7 inspects `SFTConfig` / `SFTTrainer` signatures to pass `processing_class` vs `tokenizer` and `max_length` vs `max_seq_length` cleanly across TRL versions.
- **Merge & GGUF memory/disk cleanup:** Frees `trainer` before 16-bit merge and frees `model` before `llama.cpp` GGUF export; clones `llama.cpp` and writes any intermediate `f16` GGUF under `/tmp` to stay within Kaggle's 20 GB `/kaggle/working` quota and Colab's 12.7 GB CPU RAM.

## Smoke Test Run Record

> **Status:** Pending live T4 execution (authored locally on Windows without a T4 GPU). After running `finetune/smoke_test.ipynb` top to bottom on Colab/Kaggle T4, replace the placeholders below with the exact Markdown block printed by Cell 12.

- **Date / Platform / GPU:** TODO (e.g., Google Colab / Kaggle — Tesla T4 15.0 GB, `bf16=False`, `fp16=True`)
- **Model & Config:** `unsloth/Qwen3.5-4B`, 16-bit LoRA (`load_in_4bit=False`), `r=16`, `max_seq_length=768`, `batch_size=1`, `grad_accum=2`, `enable_thinking=False`
- **Steps / Step Time:** TODO (`20` steps; total time `Xs`, avg `X.XX s/step`, step 1 w/ Triton compile `Xs`, steady-state median `X.XX s/step`, final loss `X.XXXX`)
- **Peak VRAM:** TODO (`X.XX GB` allocated / `X.XX GB` reserved out of `15.00 GB`)
- **Artifacts Verified:**
  - Local adapter (`adapter_config.json` + `adapter_model.safetensors`): TODO (`XX.X MB`)
  - Private Hugging Face repo: TODO (`<username>/piai-qwen35-4b-smoke-lora`, verified `private=True`)
  - Merged 16-bit weights: TODO (`X.XX GB`)
  - Exported GGUF: TODO (`qwen3.5-4b-smoke-q8_0.gguf`, `X.XX GB`, arch & tensor count)
- **Exact Versions:** TODO (`Python`, `CUDA`, `torch`, `transformers`, `trl`, `peft`, `unsloth`, `unsloth_zoo`, `accelerate`, `bitsandbytes`, `datasets`, `huggingface_hub`, `gguf`, `llama.cpp@<sha>`)
- **Additional Runtime Workarounds Observed:** TODO (record any extra Colab/Kaggle package pins or flags needed during the live run, or `None`)
