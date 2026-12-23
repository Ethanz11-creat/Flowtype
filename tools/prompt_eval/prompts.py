"""Single source of truth for prompt evaluation.

Prompts are extracted from the Swift sources that ship in the app, so the
evaluation can never silently drift from production. Variants live in
`variants/*.json` (same three style keys: ai_prompt / light / formal).
"""

from __future__ import annotations

import hashlib
import json
import re
import textwrap
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CONFIG_SWIFT = ROOT / "Sources/flowtype/Core/Configuration.swift"
STYLE_SWIFT = ROOT / "Sources/flowtype/Core/StylePack.swift"
LLM_SWIFT = ROOT / "Sources/flowtype/Services/LLMService.swift"

STYLES = ("ai_prompt", "light", "formal")


def _swift_multiline_after(src: str, anchor: str) -> str:
    """Return the Swift triple-quoted string that follows `anchor`."""
    idx = src.index(anchor)
    m = re.search(r'"""(.*?)"""', src[idx:], re.S)
    if not m:
        raise ValueError(f"no triple-quoted string after anchor: {anchor!r}")
    body = textwrap.dedent(m.group(1))
    return body.strip("\n").strip()


def extract_default_system_prompt() -> str:
    return _swift_multiline_after(CONFIG_SWIFT.read_text(encoding="utf-8"), "var systemPrompt: String")


def extract_style_prompt(anchor: str) -> str:
    return _swift_multiline_after(STYLE_SWIFT.read_text(encoding="utf-8"), anchor)


def extract_contract() -> str:
    """Invariant data contract appended by LLMService.refinementPrompt(_:)."""
    src = LLM_SWIFT.read_text(encoding="utf-8")
    idx = src.index("static func refinementPrompt")
    body = src[idx: idx + 1200]
    m = re.search(r'prompt \+ "\\n\\n([^"]+)"', body)
    if not m:
        raise ValueError("refinementPrompt contract not found in LLMService.swift")
    return m.group(1)


def baseline_style_prompts() -> dict[str, str]:
    default = extract_default_system_prompt()
    return {
        "ai_prompt": default,
        "light": extract_style_prompt("static let builtinLight"),
        "formal": extract_style_prompt("static let builtinFormal"),
    }


def load_variant(path: str | Path) -> dict[str, str]:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    unknown = set(data) - set(STYLES)
    if unknown:
        raise ValueError(f"unknown style keys in variant: {sorted(unknown)}")
    return {k: v for k, v in data.items() if isinstance(v, str) and v.strip()}


def compose_system_prompt(style: str, variant: dict[str, str] | None = None) -> str:
    """Mirror LLMService.refinementPrompt: style prompt + invariant contract."""
    base = baseline_style_prompts()
    prompt = base[style]
    if variant and style in variant:
        prompt = variant[style].strip()
    return prompt + "\n\n" + extract_contract()


def prompt_sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()
