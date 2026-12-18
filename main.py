import io
import os
import re
import sys
import base64
import platform
import threading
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
SHORTCUTS = [s.strip() for s in os.getenv("SHORTCUTS", "ctrl+alt+l").split(",")]
MAX_TOKENS = int(os.getenv("MAX_TOKENS", "256"))
# A conversion takes well under a second; this only stops a hung server from
# blocking the hotkey for good.
TIMEOUT = 60
CLIENT = OpenAI(base_url=API_URL, api_key=API_KEY, timeout=TIMEOUT, max_retries=0)
IS_MACOS = platform.system() == "Darwin"
PROMPT = "Convert this equation to LaTeX. Output ONLY the raw LaTeX string. For multi-line equations, use the \\begin{align*} and \\end{align*} environment and make sure that the alignment matches the image."


# Page-OCR models transcribe the equation and then keep re-emitting it in
# fenced blocks until they hit the token cap - with glm-ocr that is the
# difference between 0.17s and 1.9s. Harmless for models that stop by
# themselves.
STOP_SEQUENCES = ["\n```", "\n$$"]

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

BUSY = threading.Lock()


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


def sanitize_latex(latex: str) -> str:
    latex = re.sub(r"```[a-zA-Z]*", "", latex).replace("$", "")
    # Some models put a space before every group: `\mathbf {B}`, `\mu_ {0}`.
    # It compiles, but it is not what you want to paste into a document.
    latex = re.sub(r"(\\[a-zA-Z]+|[_^])\s+\{", r"\1{", latex)
    return latex.strip()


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
            "model": MODEL_NAME,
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


def ask_model(img_str: str) -> str:
    if OLLAMA_URL:
        reply = ollama_chat(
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
        model=MODEL_NAME,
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


def convert_screenshot_to_latex():
    start_time = time.perf_counter()

    img = get_clipboard_image()
    if img is None:
        print("Detected hotkey! No image in clipboard. Capture something first!")
        return

    buffered = io.BytesIO()
    img.convert("RGB").save(buffered, format="PNG")
    img_str = base64.b64encode(buffered.getvalue()).decode("utf-8")

    latex_result = sanitize_latex(ask_model(img_str))
    if not latex_result:
        print("The model returned nothing, leaving the clipboard as it was.")
        return
    pyperclip.copy(latex_result)

    end_time = time.perf_counter()
    print(
        f"Converted in {end_time - start_time:.2f} seconds. Result (copied to clipboard): {latex_result}"
    )


def on_hotkey():
    # pynput calls this on its listener thread, which on Windows holds up
    # keyboard input in every app until it returns.
    if not BUSY.acquire(blocking=False):
        print("Still converting the last image, ignoring the hotkey.")
        return
    threading.Thread(target=convert_in_background, daemon=True).start()


def convert_in_background():
    try:
        convert_screenshot_to_latex()
    except Exception as e:
        print(f"Error: {e}")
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
    global OLLAMA_URL
    OLLAMA_URL = find_ollama()
    if OLLAMA_URL:
        print(f"[SnapTeX] Loading {MODEL_NAME}...")
        try:
            # An empty chat only loads the model, so the first conversion is fast.
            ollama_chat(messages=[])
        except RuntimeError as e:
            sys.exit(f"[SnapTeX] {e}")
    hotkeys = {to_pynput_hotkey(s): on_hotkey for s in SHORTCUTS}
    print(f"[SnapTeX] Listening for: {', '.join(SHORTCUTS)}")
    with GlobalHotKeys(hotkeys) as listener:
        listener.join()


if __name__ == "__main__":
    main()
