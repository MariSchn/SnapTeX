import io
import os
import re
import sys
import base64
import subprocess
import platform
import threading
import tomllib
from enum import StrEnum
from functools import partial
from pathlib import Path
import httpx
import pyperclip
from pynput import keyboard
import time
from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()

API_URL = os.getenv("API_URL", "http://localhost:11434/v1")
API_KEY = os.getenv("API_KEY", "ollama")
MODEL_NAME = os.getenv("MODEL_NAME", "glm-ocr:q8_0")
MAX_TOKENS = int(os.getenv("MAX_TOKENS", "256"))
# A conversion takes well under a second; this only stops a hung server from
# blocking the hotkeys for good.
TIMEOUT = 60
CLIENT = OpenAI(base_url=API_URL, api_key=API_KEY, timeout=TIMEOUT, max_retries=0)
IS_MACOS = platform.system() == "Darwin"
CONFIG_DIR = Path(__file__).parent
PROMPT = "Convert this equation to LaTeX. Output ONLY the raw LaTeX string. For multi-line equations, use the \\begin{align*} and \\end{align*} environment and make sure that the alignment matches the image."


class Capture(StrEnum):
    SNIP = "snip"
    CLIPBOARD = "clipboard"


# Page-OCR models transcribe an equation and then keep re-emitting it in
# fenced blocks until they hit the token cap - with glm-ocr that is the
# difference between 0.17s and 1.9s. Not "\n$$": glm-ocr writes each line of a
# multi-line equation as its own $$...$$.
STOP_SEQUENCES = ["\n```"]

# Ollama allocates the model's full advertised context unless told otherwise:
# gigabytes of KV cache for a screenshot that needs under 1300 tokens. 4096
# leaves room for longer replies.
NUM_CTX = 4096
# Ollama unloads a model after 5 idle minutes, and reloading it turns a 0.1s
# conversion into a 3s one. Conversions come in bursts, so hold it longer.
KEEP_ALIVE = "1h"
# Set in main() when API_URL points at Ollama. Its OpenAI endpoint ignores
# num_ctx, so SnapTeX talks to Ollama through the native API instead.
OLLAMA_URL = None
# Set in main() from config.toml. Snipping needs macOS; elsewhere SnapTeX
# always uses the clipboard.
CAPTURE = Capture.SNIP

BUSY = threading.Lock()
# The last image, for the retry hotkey.
LAST = None
# Set in main() from the [[rules]] in config.toml: (pattern, replacement).
RULES = []


def load_config() -> dict:
    path = CONFIG_DIR / "config.toml"
    if not path.exists():
        print("[SnapTeX] No config.toml, using config.example.toml")
        path = CONFIG_DIR / "config.example.toml"
    with path.open("rb") as f:
        return tomllib.load(f)


def get_clipboard_image():
    if IS_MACOS:
        from AppKit import NSPasteboard, NSPasteboardTypePNG, NSPasteboardTypeTIFF
        from PIL import Image

        pb = NSPasteboard.generalPasteboard()
        data = pb.dataForType_(NSPasteboardTypePNG) or pb.dataForType_(
            NSPasteboardTypeTIFF
        )
        if data is None:
            return None
        return Image.open(io.BytesIO(data.bytes().tobytes()))
    else:
        from PIL import Image, ImageGrab

        img = ImageGrab.grabclipboard()
        # On Windows this is a list of paths when files were copied.
        return img if isinstance(img, Image.Image) else None


def notify(text: str):
    """Print text, and on macOS also show it as a notification."""
    print(text)
    if IS_MACOS:
        script = 'display notification (item 1 of argv) with title "SnapTeX"'
        subprocess.Popen(
            [
                "osascript",
                "-e",
                "on run argv",
                "-e",
                script,
                "-e",
                "end run",
                "--",
                text,
            ]
        )


def snip():
    """Let the user select a region of the screen; None if they cancel."""
    from AppKit import NSPasteboard

    pb = NSPasteboard.generalPasteboard()
    before = pb.changeCount()
    # Into the clipboard rather than a file: the ctrl of the hotkey, if still
    # held when the selection ends, would divert it there anyway.
    done = subprocess.run(
        ["screencapture", "-i", "-c", "-x"], capture_output=True, text=True
    )
    if done.stderr:
        raise RuntimeError(f"screencapture: {done.stderr.strip()}")
    if pb.changeCount() == before:
        return None
    return get_clipboard_image()


def sanitize_latex(latex: str) -> str:
    lines = re.findall(r"\$\$(.+?)\$\$", latex, re.DOTALL)
    if len(lines) > 1:
        body = " \\\\\n".join(line.strip() for line in lines)
        latex = f"\\begin{{gather*}}\n{body}\n\\end{{gather*}}"
    latex = re.sub(r"```[a-zA-Z]*", "", latex).replace("$", "")
    # Some models put a space before every group: `\mathbf {B}`, `\mu_ {0}`.
    # It compiles, but it is not what you want to paste into a document.
    latex = re.sub(r"(\\[a-zA-Z]+|[_^])\s+\{", r"\1{", latex)
    return latex.strip()


def compile_rule(rule: dict):
    find = rule["find"]
    # A rule for \R must not turn \Rightarrow into \mathbb{R}ightarrow.
    boundary = "(?![a-zA-Z])" if find[-1].isalpha() else ""
    return re.compile(re.escape(find) + boundary), rule["replace"]


def apply_rules(text: str) -> str:
    for pattern, replacement in RULES:
        text = pattern.sub(lambda _: replacement, text)
    return text


def find_ollama() -> str | None:
    """The server's root URL if API_URL points at Ollama, else None."""
    root = API_URL.rstrip("/").removesuffix("/v1")
    try:
        r = httpx.get(f"{root}/api/version", timeout=5)
    except httpx.TransportError as e:
        sys.exit(f"[SnapTeX] Can't reach {API_URL}: {e}")
    return root if r.is_success else None


def ollama_chat(**body) -> dict:
    r = httpx.post(
        f"{OLLAMA_URL}/api/chat",
        json={
            "stream": False,
            "keep_alive": KEEP_ALIVE,
            **body,
            "options": {"num_ctx": NUM_CTX, **body.get("options", {})},
        },
        timeout=TIMEOUT,
    )
    if r.is_error:
        raise RuntimeError(f"Ollama: {r.text}")
    return r.json()


def ollama_pull(model: str):
    """Download the model unless Ollama has it already."""
    if httpx.post(f"{OLLAMA_URL}/api/show", json={"model": model}).is_success:
        return
    print(f"[SnapTeX] Downloading {model}...")
    r = httpx.post(
        f"{OLLAMA_URL}/api/pull",
        json={"model": model, "stream": False},
        # A download takes minutes.
        timeout=None,
    )
    if r.is_error:
        raise RuntimeError(f"Ollama: {r.text}")


def ask_model(img_str: str, model: str) -> str:
    if OLLAMA_URL:
        reply = ollama_chat(
            model=model,
            messages=[{"role": "user", "content": PROMPT, "images": [img_str]}],
            # qwen3.5 and gemma4 think by default and would spend the whole
            # token budget on it.
            think=False,
            options={
                "num_predict": MAX_TOKENS,
                "temperature": 0,
                "stop": STOP_SEQUENCES,
            },
        )
        return reply["message"]["content"]

    response = CLIENT.chat.completions.create(
        model=model,
        messages=[
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": PROMPT},
                    {
                        "type": "image_url",
                        "image_url": {"url": f"data:image/png;base64,{img_str}"},
                    },
                ],
            }
        ],
        temperature=0,
        max_tokens=MAX_TOKENS,
        stop=STOP_SEQUENCES,
    )
    return response.choices[0].message.content or ""


def convert():
    global LAST
    if CAPTURE is Capture.SNIP and IS_MACOS:
        img = snip()
        if img is None:
            return
    else:
        img = get_clipboard_image()
        if img is None:
            notify("Detected hotkey! No image in clipboard. Capture something first!")
            return

    buffered = io.BytesIO()
    img.convert("RGB").save(buffered, format="PNG")
    LAST = base64.b64encode(buffered.getvalue()).decode("utf-8")
    run_model(LAST, MODEL_NAME)


def retry(model: str):
    if LAST is None:
        notify("Nothing to retry yet.")
        return
    run_model(LAST, model)


def run_model(img_str: str, model: str):
    start_time = time.perf_counter()
    result = apply_rules(sanitize_latex(ask_model(img_str, model)))
    if not result:
        notify("The model returned nothing, leaving the clipboard as it was.")
        return
    pyperclip.copy(result)

    end_time = time.perf_counter()
    notify(f"Copied ({model}, {end_time - start_time:.2f}s): {result}")


def on_hotkey(job, *args):
    # pynput calls this on its listener thread, which on Windows holds up
    # keyboard input in every app until it returns.
    if not BUSY.acquire(blocking=False):
        notify("Still converting the last image, ignoring the hotkey.")
        return
    threading.Thread(target=run_in_background, args=(job, *args), daemon=True).start()


def run_in_background(job, *args):
    try:
        job(*args)
    except Exception as e:
        notify(f"Error: {e}")
    finally:
        BUSY.release()


def to_pynput_hotkey(shortcut: str) -> str:
    """Convert 'ctrl+alt+l' style to pynput '<ctrl>+<alt>+l' style."""
    aliases = {"option": "alt", "windows": "super"}
    modifiers = {"ctrl", "alt", "shift", "cmd", "super"}
    parts = shortcut.strip().split("+")
    result = []
    for p in parts:
        key = aliases.get(p.lower(), p.lower())
        result.append(f"<{key}>" if key in modifiers else key)
    return "+".join(result)


class GlobalHotKeys(keyboard.GlobalHotKeys):
    """Workaround for pynput 1.8.1 on macOS where the darwin handler passes an
    `injected` argument that GlobalHotKeys._on_press/_on_release don't accept."""

    def _on_press(self, key, injected=False):
        try:
            return super()._on_press(key, injected)
        except TypeError:
            return super()._on_press(key)

    def _on_release(self, key, injected=False):
        try:
            return super()._on_release(key, injected)
        except TypeError:
            return super()._on_release(key)


def main():
    global OLLAMA_URL, CAPTURE, RULES
    config = load_config()
    CAPTURE = Capture(config.get("capture", Capture.SNIP))
    RULES = [compile_rule(r) for r in config.get("rules", [])]
    OLLAMA_URL = find_ollama()
    if OLLAMA_URL:
        try:
            if "retry" in config:
                # The launcher scripts only download MODEL_NAME.
                ollama_pull(config["retry"]["model"])
            print(f"[SnapTeX] Loading {MODEL_NAME}...")
            # An empty chat only loads the model, so the first conversion is fast.
            ollama_chat(model=MODEL_NAME, messages=[])
        except RuntimeError as e:
            sys.exit(f"[SnapTeX] {e}")
    if IS_MACOS:
        import Quartz

        # Each shows macOS's prompt the first time, and a notification, not a
        # print, reaches you when SnapTeX runs as a login item. Without Input
        # Monitoring the hotkeys silently do nothing; without Screen Recording,
        # screencapture fails with "could not create image from rect".
        if not Quartz.CGRequestListenEventAccess():
            notify(
                "The hotkeys need Input Monitoring. Allow the app you run SnapTeX in (python3.12 for the login item) under System Settings > Privacy & Security > Input Monitoring, then restart SnapTeX."
            )
        if CAPTURE is Capture.SNIP and not Quartz.CGRequestScreenCaptureAccess():
            notify(
                "Snipping needs Screen Recording. Allow the app you run SnapTeX in (python3.12 for the login item) under System Settings > Privacy & Security > Screen & System Audio Recording, then restart SnapTeX."
            )
    hotkeys = {to_pynput_hotkey(config["keys"]): partial(on_hotkey, convert)}
    listening = [config["keys"]]
    if "retry" in config:
        keys, model = config["retry"]["keys"], config["retry"]["model"]
        hotkeys[to_pynput_hotkey(keys)] = partial(on_hotkey, retry, model)
        listening.append(f"{keys} (retry on {model})")
    print(f"[SnapTeX] Listening for: {', '.join(listening)}")
    with GlobalHotKeys(hotkeys) as listener:
        listener.join()


if __name__ == "__main__":
    main()
