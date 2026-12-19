"""Minimal multimodal LLM client (Anthropic Messages API or OpenAI Chat Completions).

* No SDK dependency: plain HTTPS via urllib.
* Every call is cached on disk by a hash of (provider, model, prompt, images), so a rerun with
  the same inputs is reproducible and free.
* Token usage per call is appended to the usage ledger used for evaluation/usage_report.md.
* Any failure returns None; the caller then keeps the deterministic, evidence-built field.
"""
from __future__ import annotations
import base64, hashlib, json, os, re, time, urllib.request, urllib.error
from pathlib import Path

CODE_DIR = Path(__file__).resolve().parents[1]
CACHE_DIR = Path(os.environ.get("LLM_CACHE_DIR", CODE_DIR / ".llm_cache"))

DEFAULT_MODELS = {"anthropic": "claude-sonnet-5-5", "openai": "gpt-5-mini"}


class LLM:
    def __init__(self, provider: str | None = None, model: str | None = None):
        self.provider = (provider or os.environ.get("LLM_PROVIDER") or
                         ("anthropic" if os.environ.get("ANTHROPIC_API_KEY") else
                          "openai" if os.environ.get("OPENAI_API_KEY") else "none")).lower()
        self.model = model or os.environ.get("LLM_MODEL") or DEFAULT_MODELS.get(self.provider, "")
        self.key = os.environ.get("ANTHROPIC_API_KEY" if self.provider == "anthropic" else "OPENAI_API_KEY", "")
        self.base = os.environ.get("LLM_BASE_URL") or ("https://api.anthropic.com" if self.provider == "anthropic"
                                                         else "https://api.openai.com")
        self.enabled = self.provider in ("anthropic", "openai") and bool(self.key)
        self.ledger: list[dict] = []
        self.failures = 0
        CACHE_DIR.mkdir(parents=True, exist_ok=True)

    # ---------------------------------------------------------------- public
    def json_call(self, purpose: str, system: str, user: str, images: list[Path] | None = None,
                  max_tokens: int = 1500) -> dict | None:
        if not self.enabled:
            return None
        imgs = [p for p in (images or []) if p and Path(p).exists()][:4]
        key = hashlib.sha256(json.dumps([self.provider, self.model, system, user,
                                         [hashlib.md5(Path(p).read_bytes()).hexdigest() for p in imgs]]).encode()).hexdigest()
        cp = CACHE_DIR / f"{key}.json"
        if cp.exists():
            rec = json.loads(cp.read_text())
            self.ledger.append({**rec["usage"], "purpose": purpose, "cached": True})
            return self._parse(rec["text"])
        for attempt in range(3):
            try:
                text, usage = self._call(system, user, imgs, max_tokens)
                cp.write_text(json.dumps({"text": text, "usage": usage}))
                self.ledger.append({**usage, "purpose": purpose, "cached": False})
                return self._parse(text)
            except urllib.error.HTTPError as e:
                body = e.read().decode(errors="ignore")[:300]
                if e.code == 400 and "temperature" in body and not getattr(self, "_no_temperature", False):
                    self._no_temperature = True; continue
                if e.code in (429, 500, 502, 503, 529) and attempt < 2:
                    time.sleep(4 * (attempt + 1)); continue
                self.failures += 1
                self.last_error = f"HTTP {e.code}: {body}"
                return None
            except Exception as e:  # network, parse, timeout
                if attempt < 2:
                    time.sleep(2); continue
                self.failures += 1
                self.last_error = repr(e)
                return None
        return None

    def health_check(self) -> tuple[bool, str]:
        if not self.enabled:
            return False, "no API key set (ANTHROPIC_API_KEY or OPENAI_API_KEY)"
        out = self.json_call("health_check", "Reply with JSON only.", 'Return {"ok": true}.', max_tokens=20)
        return (bool(out and out.get("ok")), getattr(self, "last_error", "") or "ok")

    # --------------------------------------------------------------- private
    @staticmethod
    def _b64(p: Path) -> tuple[str, str]:
        mt = "image/png" if str(p).lower().endswith(".png") else "image/jpeg"
        return mt, base64.b64encode(Path(p).read_bytes()).decode()

    def _call(self, system, user, imgs, max_tokens):
        if self.provider == "anthropic":
            content = []
            for p in imgs:
                mt, b = self._b64(p)
                content.append({"type": "image", "source": {"type": "base64", "media_type": mt, "data": b}})
            content.append({"type": "text", "text": user})
            body = {"model": self.model, "max_tokens": max_tokens,
                    "system": system, "messages": [{"role": "user", "content": content}]}
            if not getattr(self, "_no_temperature", False):
                body["temperature"] = 0
            req = urllib.request.Request(f"{self.base}/v1/messages", data=json.dumps(body).encode(),
                                         headers={"x-api-key": self.key, "anthropic-version": "2023-06-01",
                                                  "content-type": "application/json"})
            with urllib.request.urlopen(req, timeout=120) as r:
                out = json.loads(r.read())
            text = "".join(b.get("text", "") for b in out.get("content", []) if b.get("type") == "text")
            u = out.get("usage", {})
            return text, {"provider": "anthropic", "model": self.model,
                          "input_tokens": u.get("input_tokens", 0) + u.get("cache_read_input_tokens", 0)
                          + u.get("cache_creation_input_tokens", 0),
                          "output_tokens": u.get("output_tokens", 0)}
        content = [{"type": "text", "text": user}]
        for p in imgs:
            mt, b = self._b64(p)
            content.append({"type": "image_url", "image_url": {"url": f"data:{mt};base64,{b}"}})
        body = {"model": self.model, "max_completion_tokens": max(4 * max_tokens, 4000),
                "response_format": {"type": "json_object"},
                "messages": [{"role": "system", "content": system}, {"role": "user", "content": content}]}
        if re.match(r"(gpt-5|o\d)", self.model):
            body["reasoning_effort"] = os.environ.get("LLM_REASONING_EFFORT", "low")
        req = urllib.request.Request(f"{self.base}/v1/chat/completions", data=json.dumps(body).encode(),
                                     headers={"authorization": f"Bearer {self.key}", "content-type": "application/json"})
        with urllib.request.urlopen(req, timeout=120) as r:
            out = json.loads(r.read())
        u = out.get("usage", {})
        return out["choices"][0]["message"]["content"], {"provider": "openai", "model": self.model,
                                                         "input_tokens": u.get("prompt_tokens", 0),
                                                         "output_tokens": u.get("completion_tokens", 0)}

    @staticmethod
    def _parse(text: str) -> dict | None:
        if not text:
            return None
        m = re.search(r"\{.*\}", text, re.S)
        if not m:
            return None
        try:
            return json.loads(m.group(0))
        except json.JSONDecodeError:
            return None
