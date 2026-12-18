# SnapTeX benchmark

A small, controlled harness for answering "which model and settings should
SnapTeX actually use?" It measures the two things that matter: how long a
conversion takes, and how much of the equation survives it.

## Running it

```bash
uv sync --group bench
uv run bench/render.py            # build the corpus, once
uv run bench/run.py --list        # what's configured
uv run bench/run.py qwen3vl-4b    # benchmark one config
uv run bench/run.py --all         # benchmark everything
uv run bench/report.py            # print the comparison table
```

`render.py` needs `latex` and `dvipng` on your PATH (MacTeX, TeX Live, MiKTeX).
The images it produces aren't checked in — they're derived from
`corpus/equations.txt` and regenerate in a few seconds.

## Adding your own model

Copy a block in [`configs.toml`](configs.toml):

```toml
[run.my-model]
model = "some-model:7b"
```

and run `uv run bench/run.py my-model`. Anything Ollama can serve works out of
the box, and it runs exactly as SnapTeX runs it: `main.py`'s request, the LaTeX
prompt from your `config.toml` and the same cleanup of the reply. To vary a
setting the app fixes, like the context size or the prompt, set
`engine = "ollama"` and pass the raw `options`. For a different server, set `engine = "openai"` and point `base_url`
at it — that path speaks plain `/v1/chat/completions`, so mlx-vlm, llama-server,
vLLM, SGLang and the hosted APIs all work.

Results land in `bench/results/<name>.json`, one file per config, including
every individual prediction so you can go read what the model actually got
wrong.

## The corpus

40 equations in [`corpus/equations.txt`](corpus/equations.txt), split into three
tiers:

- **simple** (10) — one-liners: `E = mc^2`, the quadratic formula, a limit
- **medium** (15) — integrals, sums, partial derivatives, script/blackboard
  letters, nested fractions
- **hard** (15) — matrices, `cases`, multi-line constructs, tensor indices,
  the Schrödinger and Einstein field equations

Each is rendered by real LaTeX through `dvipng`, cycling through five styles so
the benchmark isn't just one pristine render: a 200 DPI retina grab, a normal
140 DPI one, a small 100 DPI `\small` one, a large off-white one, and a
dark-mode one. That spread matters — the low-DPI and dark samples are where
the small models start falling over.

Because the images are generated *from* the LaTeX, the ground truth is exact by
construction. No hand-labelling, no scraped dataset of dubious quality.

## How accuracy is scored

LaTeX has no canonical form. `\frac{1}{2}`, `\dfrac{1}{2}` and `\frac 1 2` all
render identically, and `\left(` vs `(` is not a mistake. So
[`latexscore.py`](latexscore.py) normalises away the differences that don't
change what you see — math delimiters, markdown fences, `\left`/`\right`,
spacing macros, redundant braces around single tokens, `\mathrm` vs `\text` —
then compares what's left token by token:

```
score = 1 - (token edit distance / length of the longer sequence)
```

Differences that *do* change the rendered output are left alone and counted as
errors: `\cdot` vs `\times`, `\epsilon` vs `\varepsilon`, `pmatrix` vs
`bmatrix`.

Two numbers come out:

- **score** — the headline number, mean similarity in [0, 1]. Roughly "what
  fraction of the expression came back correct."
- **exact** — the share of outputs that matched perfectly after normalisation.
  Useful as a sanity check, but brittle; one stray brace on a long equation
  takes it to zero while `score` still reads 0.97.

This is not a research-grade metric and isn't trying to be. It's stable enough
to rank configurations, which is all it needs to do.

## Timing

Latency is measured client-side, end to end: the clock starts before the
request is built and stops when the response is parsed. That's what you
actually wait for after pressing the hotkey, including image encoding and HTTP
overhead.

Every config gets warmup calls first (2 by default) so the model is loaded and
the first-token penalty isn't counted, and `p50`/`p95` are reported alongside
the mean because the mean hides the tail — and the tail is what you notice.

**Every pass starts with a cold image cache**, which matters more than it
sounds. Ollama keeps the vision encoder's output per image for as long as the
model stays resident: re-sending the same screenshot costs 0.005s of prefill
instead of 0.44s. Left alone, whichever config happened to run second over the
corpus looked 2.5x faster than the one before it. Since every real conversion
is a screenshot the server has never seen, the runner unloads the model before
each pass, warms up on an image outside the corpus, and mlx-vlm is run with
`--vision-cache-size 0`. Set `reset = false` on a config if you specifically
want the warm-cache number.

Useful flags: `--repeats N` for more passes over the corpus (tighter numbers,
longer runs), `--limit N` and `--tier simple` for quick smoke tests.

## Findings, August 2026

These numbers come from the raw `ollama` and `openai` engines with the defaults
of the time: the `baseline` prompt, `num_ctx=8192`, 256 tokens and no cleanup of
the reply. They predate the `app` engine, so they don't match what SnapTeX does
today exactly; the main [README](../README.md#choosing-a-model) has current
numbers for the default models.

**Hardware:** Apple M5 Max, 128 GB unified memory, macOS 26.5. Ollama 0.32.6,
mlx-vlm 0.6.10. Latency is end-to-end, one request at a time, measured client
side with a cold image cache. RAM is what `ollama ps` reports resident at
`num_ctx=8192`.

### Models

| Model | Engine | RAM | p50 | p95 | Score | Exact |
| --- | --- | --- | --- | --- | --- | --- |
| [`GLM-OCR-4bit`](https://hf.co/mlx-community/GLM-OCR-4bit) | MLX | 1.5 GB | **0.09s** | 0.16s | 0.983 | 92% |
| [`glm-ocr:q8_0`](https://ollama.com/library/glm-ocr) | Ollama | 1.5 GB | **0.17s** | 0.30s | 0.976 | 88% |
| [`ministral-3:3b`](https://ollama.com/library/ministral-3) | Ollama | 2.9 GB | 0.38s | 0.62s | 0.944 | 68% |
| [`qwen3.5:2b`](https://ollama.com/library/qwen3.5) | Ollama | 2.4 GB | 0.47s | 0.75s | 0.937 | 70% |
| [`gemma4:e2b-it-qat`](https://ollama.com/library/gemma4) | Ollama | 3.7 GB | 0.51s | 0.69s | 0.961 | 68% |
| [`gemma4:e4b-it-qat`](https://ollama.com/library/gemma4) | Ollama | 5.5 GB | 0.66s | 1.05s | 0.984 | 85% |
| [`qwen3-vl:2b-instruct`](https://ollama.com/library/qwen3-vl) | Ollama | 2.1 GB | 0.68s | 0.87s | **0.989** | 90% |
| [`qwen3-vl:4b-instruct`](https://ollama.com/library/qwen3-vl) | Ollama | 3.7 GB | 1.07s | 1.47s | 0.978 | 85% |
| [`qwen3-vl:8b-instruct`](https://ollama.com/library/qwen3-vl) | Ollama | 6.0 GB | 1.58s | 2.07s | 0.987 | 88% |
| [`qwen3.5:9b`](https://ollama.com/library/qwen3.5) | Ollama | 5.6 GB | 0.92s | 1.58s | 0.929 | 55% |
| [`deepseek-ocr:3b`](https://ollama.com/library/deepseek-ocr) | Ollama | 7.2 GB | 0.59s | 1.66s | 0.793 | 48% |

Scaling a family up doesn't help: Qwen3-VL 2B beats both its 4B and 8B siblings
while being 2.3x faster than the 8B, and the same holds for Qwen3.5 and
Ministral. Whatever these models are missing on hard equations, it isn't
parameters.

`deepseek-ocr:3b` is included for completeness — it's built for whole-page
documents and answers a crop of a single equation with a full `\documentclass`
preamble, prose, or occasionally a description of what it sees.

### What actually moved the needle

| Change | Effect |
| --- | --- |
| Stop sequences | **1.9s → 0.17s** on glm-ocr |
| `num_ctx=2048` instead of the default | **18 GB → 1.7 GB** resident, no latency change |
| MLX instead of Ollama, same model | **0.17s → 0.09s** |
| Quantization (Q4_K_M vs Q8_0 vs BF16) | ~15% latency, ≤0.4 points of accuracy |
| Prompt wording | nothing (0.976–0.989, all within noise of each other) |
| `OLLAMA_FLASH_ATTENTION`, `OLLAMA_KV_CACHE_TYPE=q8_0` | nothing measurable at this context size |
| Client-side image downscaling | nothing on Ollama — see below |

Two of these are worth explaining.

**Stop sequences.** Page-OCR models transcribe the equation correctly on the
first line and then keep re-emitting it in fenced blocks until they hit the
token cap. `glm-ocr` scored 0.23 before this and 0.98 after, and got 11x
faster. `MAX_TOKENS` alone doesn't fix it — it just caps the waste.

**Context length.** Ollama allocates the model's full advertised context unless
you tell it not to. For Qwen3-VL that's 262144 tokens, or **24 GB of KV cache
for a 3.3 GB model**. A screenshot needs under 2048. SnapTeX asks Ollama for a
4096-token context, which leaves room for longer replies and holds however
Ollama was started. It also keeps the model loaded for an hour after each
conversion instead of Ollama's 5 minutes, because reloading it made the next
conversion take up to 3s instead of 0.1s.

### Ollama vs MLX

MLX is roughly twice as fast on the same weights, and the reason is image
handling rather than raw compute. Ollama resizes every image to a fixed grid —
a 300x60 screenshot and a 1024x400 one both cost ~1080 visual tokens, and
downscaling before sending changes nothing. mlx-vlm honours the model's real
dynamic-resolution config, so that same screenshot costs 95–170 tokens.

There is no way to control this from Ollama: no request parameter, no
environment variable, and although the GGUF carries the right `shortest_edge` /
`longest_edge` metadata, Ollama doesn't apply it. The equivalent request for
Gemma 4 is [ollama/ollama#15626](https://github.com/ollama/ollama/issues/15626),
still open.

The practical consequence is that on Ollama, **image cost is a property of the
model you pick**, and it varies by more than 10x:

| Model | Visual tokens | Prefill |
| --- | --- | --- |
| `gemma4:e2b-it-qat` | 87 | 0.12s |
| `qwen3.5:2b` | 122 | 0.07s |
| `glm-ocr:q8_0` | 149 | 0.04s |
| `ministral-3:3b` | 698 | 0.11s |
| `qwen3-vl:2b-instruct` | 1091 | 0.44s |

Note this is prefill only — `gemma4:e4b` spends 12x fewer tokens on the image
than `qwen3-vl:2b` and still ends up at the same total latency, because it
gives the time back on decode.

If you want the MLX numbers, serve the model yourself and point `API_URL` at
it — SnapTeX only needs an OpenAI-compatible endpoint:

```bash
pip install mlx-vlm
python -m mlx_vlm.server --model mlx-community/GLM-OCR-4bit --port 8081
```

```env
API_URL="http://127.0.0.1:8081/v1"
MODEL_NAME="mlx-community/GLM-OCR-4bit"
```
