<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/assets/logo-dark.png">
    <img src="docs/assets/logo-light.png" width="420" alt="SnapTeX: the TeX of the name selected like a screenshot">
  </picture>
</p>

<p align="center"><b>Screenshot in, LaTeX out.</b><br>
Press a hotkey, select an equation anywhere on your screen, and paste it as LaTeX a moment later.<br>
It runs on your own machine with <a href="https://ollama.com">Ollama</a>, in about a tenth of a second.</p>

<p align="center">
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-555" alt="MIT license"></a>
  <img src="https://img.shields.io/badge/python-3.12%2B-2563EB" alt="Python 3.12 or later">
  <img src="https://img.shields.io/badge/macOS%20·%20Windows%20·%20Linux-supported-2563EB" alt="macOS, Windows and Linux">
  <img src="https://img.shields.io/badge/runs-locally-3FB950" alt="Runs locally">
</p>

<p align="center"><b><a href="#install">Install</a></b> · <a href="#prompts-and-hotkeys">Prompts</a> · <a href="#choosing-a-model">Models</a> · <a href="bench">Benchmark</a> · <a href="#faq">FAQ</a></p>

<table>
  <tr>
    <td width="25%" valign="top">
      <b>Snip</b><br>
      Press the hotkey and select the equation, in a PDF, a slide, a lecture video or a website.
    </td>
    <td width="25%" valign="top">
      <b>Convert</b><br>
      A small vision model on your machine reads it. <code>glm-ocr</code> needs 1.2 GB of memory and about 0.13s.
    </td>
    <td width="25%" valign="top">
      <b>Paste</b><br>
      The LaTeX is on your clipboard, and a notification shows what was copied.
    </td>
    <td width="25%" valign="top">
      <b>Retry</b><br>
      Wrong result? One more hotkey runs the same snip again on a second model.
    </td>
  </tr>
</table>

<p align="center">
  <img src="docs/assets/hero.png" width="880" alt="An equation selected in a document, the hotkey Control-Option-L, and the LaTeX SnapTeX copied to the clipboard">
</p>

## Why

Equations in papers, slides and videos can't be copied. Retyping them is slow and error-prone, and the tools that convert screenshots are usually a cloud service with an account and a monthly limit.

SnapTeX is a small script that sits in the background. It turns what you select into text on your clipboard, nothing more: no window, no account, and with Ollama nothing leaves your machine. And because every prompt is yours to write, the same keystroke can give you Markdown notes, a translation or anything else a vision model can do with a screenshot.

## Features

- **One keystroke.** On macOS, press the hotkey and select the region. Elsewhere, take a screenshot first and press the hotkey.
- **Your own prompts.** Each prompt gets its own hotkey and, if it needs one, its own model: equations to LaTeX, notes to Markdown, translations and more.
- **A picker.** One hotkey lists all prompts, including the ones you don't use often enough to give a hotkey.
- **Try harder.** Run the last snip again on a second model when the first answer is wrong.
- **Your notation.** Find-and-replace rules apply to every result, so `\mathbb{R}` comes out as your `\R`.
- **Notifications.** On macOS, see what was copied, or what went wrong, without looking at a terminal.
- **Any server.** Ollama by default, or any OpenAI-compatible API: OpenAI, OpenRouter, mlx-vlm, llama-server and more.

## Install

You need [Python 3.12](https://www.python.org/downloads/) or later, [uv](https://docs.astral.sh/uv/) and [Ollama](https://ollama.com/download).

1. Clone the repository and create your settings:

   ```sh
   git clone https://github.com/MariSchn/SnapTeX
   cd SnapTeX
   cp .env.example .env
   ```

2. In `.env`, set the server and the model:

   ```env
   API_URL="http://127.0.0.1:11434/v1"
   API_KEY="ollama"
   MODEL_NAME="glm-ocr:q8_0"
   ```

3. Start it. The script starts Ollama if it isn't running, downloads the model the first time, and launches SnapTeX:

   ```sh
   ./scripts/run_ollama.sh     # macOS and Linux
   .\scripts\run_ollama.bat    # Windows
   ```

On macOS, allow the app you run SnapTeX in (Terminal, iTerm, Cursor, ...) under **System Settings › Privacy & Security**: **Input Monitoring** for the hotkeys and **Screen & System Audio Recording** for selecting a region. Restart that app afterwards.

## Usage

| Hotkey | What it does |
| --- | --- |
| <kbd>Ctrl</kbd> <kbd>Alt</kbd> <kbd>L</kbd> | Equation to LaTeX |
| <kbd>Ctrl</kbd> <kbd>Alt</kbd> <kbd>M</kbd> | Text with math to Markdown |
| <kbd>Ctrl</kbd> <kbd>Alt</kbd> <kbd>P</kbd> | Pick a prompt from a list (macOS) |
| <kbd>Ctrl</kbd> <kbd>Alt</kbd> <kbd>R</kbd> | Run the last snip again on a second model |

On macOS, <kbd>Alt</kbd> is <kbd>Option</kbd>. After the hotkey, select the region with the mouse, or press <kbd>Esc</kbd> to cancel. On Windows and Linux, copy a screenshot to the clipboard first (for example with <kbd>Win</kbd> <kbd>Shift</kbd> <kbd>S</kbd>), then press the hotkey.

To use a different model for one run, pass it to the script: `./scripts/run_ollama.sh qwen3-vl:2b-instruct`.

## Configuration

`.env` sets the server and the default model:

| Variable | Description | Default |
| --- | --- | --- |
| `API_URL` | OpenAI-compatible API endpoint | `http://localhost:11434/v1` |
| `API_KEY` | API key for the endpoint | `ollama` |
| `MODEL_NAME` | Model for prompts that don't name one | [`glm-ocr:q8_0`](https://ollama.com/library/glm-ocr) |
| `MAX_TOKENS` | Upper bound on the reply | `1024` |

### Prompts and hotkeys

`config.toml` lists what SnapTeX can do with an image, one `[[prompts]]` entry each. Until you create one, SnapTeX uses [`config.example.toml`](config.example.toml). To change it, copy it first:

```sh
cp config.example.toml config.toml
```

```toml
[[prompts]]
name = "Markdown"
keys = "ctrl+alt+m"
prompt = "Transcribe this text to Markdown. Output ONLY the Markdown. Write inline math as $...$ and displayed equations as $$...$$."
```

| Field | Description |
| --- | --- |
| `name` | Shown in the picker, notifications and the terminal |
| `keys` | Optional hotkey that runs the prompt. Modifiers are `ctrl`, `alt` (`option`), `shift` and `cmd` |
| `prompt` | What the model is asked to do with the image |
| `model` | Optional, overrides `MODEL_NAME`. `glm-ocr` only reads text, so a prompt that asks for anything else, like translating, needs a general model such as `qwen3.5:4b` |
| `output` | `equation` if the reply is a bare LaTeX equation: SnapTeX drops `$` delimiters and stray spaces, and puts lines that came back separately into one `gather*`. `text`, the default, copies the reply as it is, minus a code fence around it |

The top of the file has three more settings:

```toml
capture = "snip"   # or "clipboard": convert the image you copied instead
picker = "ctrl+alt+p"
retry = { keys = "ctrl+alt+r", model = "qwen3-vl:2b-instruct" }
```

Selecting a region needs macOS; elsewhere SnapTeX always uses the clipboard, and the picker is macOS only. `retry` runs the last image and prompt again on `model`.

Your own notation goes in `[[rules]]`, which SnapTeX applies to every result:

```toml
[[rules]]
find = '\mathbb{R}'
replace = '\R'
```

`find` is matched literally. When it ends in a letter, it doesn't match the start of a longer command, so this rule leaves `\Rightarrow` alone.

### Other servers

Any OpenAI-compatible API works. For OpenAI:

```env
API_URL="https://api.openai.com/v1"
API_KEY="sk-..."
MODEL_NAME="gpt-5"
```

On Apple Silicon, `./scripts/run_mlx.sh` serves GLM-OCR with [mlx-vlm](https://github.com/Blaizzy/mlx-vlm) instead of Ollama, roughly twice as fast. It needs `pip install mlx-vlm`.

## Choosing a model

The default, `glm-ocr:q8_0`, is a small OCR model, and the fastest and most accurate of the models below on equations. It only reads, though, so prompts that ask for something else need a general model.

| Model | Memory | p50 | p95 | Score | Exact |
| --- | --- | --- | --- | --- | --- |
| [`glm-ocr:q8_0`](https://ollama.com/library/glm-ocr) | 1.2 GB | **0.13s** | 0.24s | **0.985** | 95% |
| [`qwen3-vl:2b-instruct`](https://ollama.com/library/qwen3-vl) | 1.9 GB | 0.54s | 0.76s | 0.971 | 82% |
| [`qwen3.5:4b`](https://ollama.com/library/qwen3.5) | 4.1 GB | 0.40s | 0.78s | 0.940 | 70% |

Measured with the [benchmark](bench) exactly as SnapTeX runs each model: 40 equations in three difficulty tiers, rendered by real LaTeX in five styles, scored by token edit distance against the source. Apple M5 Max, Ollama 0.40.16, December 2026. [`bench/README.md`](bench/README.md) explains the score, has more models and settings, and shows how to test your own.

## Privacy

With Ollama or mlx-vlm, screenshots never leave your machine, and SnapTeX keeps none of them: the last one stays in memory for the retry hotkey until the next. With a cloud API, each screenshot is sent to that provider. SnapTeX has no telemetry.

## FAQ

**The hotkey does nothing.**
On macOS, allow the app you run SnapTeX in under **Input Monitoring** and restart it. The line "This process is not trusted!" at startup is about Accessibility, which SnapTeX doesn't need.

**Selecting a region fails with "could not create image from rect".**
The app you run SnapTeX in needs **Screen & System Audio Recording** permission. Allow it, then restart the app.

**I don't see notifications.**
macOS shows them under Script Editor. Allow notifications for Script Editor in **System Settings › Notifications**.

**The LaTeX looks odd, with spaces everywhere and `\begin{array}`.**
That's how models trained on OCR datasets write LaTeX. It compiles, but `glm-ocr` produces it least; if your `MODEL_NAME` is a general model, switch it back, or use the retry hotkey.

**Does it work on Windows and Linux?**
Yes, with the clipboard: take a screenshot, then press the hotkey. Selecting a region, notifications and the picker are macOS only.

## License

[MIT](LICENSE)
