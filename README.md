<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/assets/header-dark.png">
    <img src="docs/assets/header-light.png" width="800" alt="The Fourier transform, typeset on the left and turning into its LaTeX source past a diagonal line">
  </picture>
</p>

<h1 align="center">SnapTeX</h1>

<p align="center"><b>Screenshot in, LaTeX out.</b><br>
Press a hotkey, select an equation anywhere on your screen, and paste it as LaTeX a moment later.<br>
It runs on your own machine with <a href="https://ollama.com">Ollama</a>, in about a tenth of a second.</p>

<p align="center">
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-555" alt="MIT license"></a>
  <img src="https://img.shields.io/badge/python-3.12%2B-2563EB" alt="Python 3.12 or later">
  <img src="https://img.shields.io/badge/macOS%20·%20Windows%20·%20Linux-supported-2563EB" alt="macOS, Windows and Linux">
  <img src="https://img.shields.io/badge/runs-locally-3FB950" alt="Runs locally">
</p>

<p align="center"><b><a href="#install">Install</a></b> · <a href="#configuration">Configuration</a> · <a href="#choosing-a-model">Models</a> · <a href="bench">Benchmark</a> · <a href="#faq">FAQ</a></p>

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
  <img src="docs/assets/hero.gif" width="880" alt="An equation selected in a document, the hotkey Control-Option-L, and the LaTeX SnapTeX copied to the clipboard">
</p>

## Why

Equations in papers, slides and videos can't be copied. Retyping them is slow and error-prone, and the tools that convert screenshots are usually a cloud service with an account and a monthly limit.

SnapTeX is a small script that sits in the background. It turns what you select into text on your clipboard, nothing more: no window, no account, and with Ollama nothing leaves your machine.

## Features

- **One keystroke.** On macOS, press the hotkey and select the region. Elsewhere, take a screenshot first and press the hotkey.
- **Multi-line equations.** Lines come back together, in `align*` or `gather*`.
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

3. Start it. The script starts Ollama if it isn't running, downloads the models the first time, and launches SnapTeX:

   ```sh
   ./scripts/run_ollama.sh     # macOS and Linux
   .\scripts\run_ollama.bat    # Windows
   ```

On macOS, allow the app you run SnapTeX in (Terminal, iTerm, Cursor, ...) under **System Settings › Privacy & Security**: **Input Monitoring** for the hotkeys and **Screen & System Audio Recording** for selecting a region. Restart that app afterwards.

### Start at login

On macOS, SnapTeX can run in the background instead, starting whenever you log in, with no terminal open:

```sh
./scripts/login_item.sh install
```

macOS then asks for both permissions again, this time for `python3.12`. Allow it in both places, then run `./scripts/login_item.sh restart`, which also picks up changes to `.env` and `config.toml`. Ollama has to start at login too: the Ollama app does, and with Homebrew, run `brew services start ollama`. Don't also start SnapTeX in a terminal while it runs, or both copies react to the hotkey. Its output goes to `~/Library/Logs/SnapTeX.log`, and `./scripts/login_item.sh uninstall` removes it.

## Usage

| Hotkey | What it does |
| --- | --- |
| <kbd>Ctrl</kbd> <kbd>Alt</kbd> <kbd>L</kbd> | Equation to LaTeX |
| <kbd>Ctrl</kbd> <kbd>Alt</kbd> <kbd>R</kbd> | Run the last snip again on a second model |

On macOS, <kbd>Alt</kbd> is <kbd>Option</kbd>. After the hotkey, select the region with the mouse, or press <kbd>Esc</kbd> to cancel. On Windows and Linux, copy a screenshot to the clipboard first (for example with <kbd>Win</kbd> <kbd>Shift</kbd> <kbd>S</kbd>), then press the hotkey.

To use a different model for one run, pass it to the script: `./scripts/run_ollama.sh qwen3-vl:2b-instruct`.

## Configuration

`.env` sets the server and the default model:

| Variable | Description | Default |
| --- | --- | --- |
| `API_URL` | OpenAI-compatible API endpoint | `http://localhost:11434/v1` |
| `API_KEY` | API key for the endpoint | `ollama` |
| `MODEL_NAME` | Vision model to use | [`glm-ocr:q8_0`](https://ollama.com/library/glm-ocr) |
| `MAX_TOKENS` | Upper bound on the reply | `256` |

### Hotkeys

`config.toml` sets the hotkeys and your own notation. Until you create one, SnapTeX uses [`config.example.toml`](config.example.toml). To change it, copy it first:

```sh
cp config.example.toml config.toml
```

```toml
keys = "ctrl+alt+l"
capture = "snip"   # or "clipboard": convert the image you copied instead
retry = { keys = "ctrl+alt+r", model = "qwen3-vl:2b-instruct" }
```

Modifiers are `ctrl`, `alt` (`option`), `shift` and `cmd`. Selecting a region needs macOS; elsewhere SnapTeX always uses the clipboard. `retry` runs the last image again on `model`.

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

The default, `glm-ocr:q8_0`, is a small OCR model, and the fastest and most accurate of the models below.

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
On macOS, allow the app you run SnapTeX in, or `python3.12` for the login item, under **Input Monitoring** and restart it. The line "This process is not trusted!" at startup is about Accessibility, which SnapTeX doesn't need.

**Selecting a region fails with "could not create image from rect".**
The app you run SnapTeX in needs **Screen & System Audio Recording** permission. Allow it, then restart the app.

**I don't see notifications.**
macOS shows them under Script Editor. Allow notifications for Script Editor in **System Settings › Notifications**.

**The LaTeX looks odd, with spaces everywhere and `\begin{array}`.**
That's how models trained on OCR datasets write LaTeX. It compiles, but `glm-ocr` produces it least; if your `MODEL_NAME` is a general model, switch it back, or use the retry hotkey.

**Does it work on Windows and Linux?**
Yes, with the clipboard: take a screenshot, then press the hotkey. Selecting a region and notifications are macOS only.

## License

[MIT](LICENSE)
