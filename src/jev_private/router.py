from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any, Callable, Iterable, Literal

from kor_pseudo import Pseudonymizer, find

Lane = Literal["cloud", "masked", "local"]


@dataclass
class Policy:
    """What sends a prompt where. Every field can be changed."""

    local_kinds: frozenset[str] = frozenset({"주민번호", "카드", "계좌", "여권", "운전면허"})
    """Personal data that should never leave the building, even as a tag."""
    mask_kinds: frozenset[str] = frozenset({"이름", "전화", "이메일", "주소", "사업자번호", "IP"})
    """Personal data that may go to the cloud once swapped for tags."""
    local_words: tuple[str, ...] = ("대외비", "기밀", "사내 한정", "내부용", "confidential", "internal only", "do not share")
    bulk: int = 8
    """This many personal values in one prompt means a record dump. Keep it local."""
    english_tags: bool = True
    """Tag as [NAME_1], [PHONE_1] for the cloud model instead of kor-pseudo's [이름_1], [전화_1]."""
    secret_patterns: tuple[str, ...] = (
        r"sk-[A-Za-z0-9_\-]{20,}",            # OpenAI / Anthropic style keys
        r"AKIA[0-9A-Z]{16}",                  # AWS access key id
        r"-----BEGIN [A-Z ]*PRIVATE KEY-----",
        r"ghp_[A-Za-z0-9]{36}",               # GitHub token
        r"xox[baprs]-[A-Za-z0-9\-]{10,}",     # Slack token
        r"AIza[0-9A-Za-z_\-]{35}",            # Google API key
        r"github_pat_[A-Za-z0-9_]{60,}",      # GitHub fine-grained token
    )


@dataclass
class Route:
    lane: Lane
    model_id: str
    reason: str
    found: dict[str, int] = field(default_factory=dict)
    prompt: str = ""
    """What to send: the original for local and cloud, the tagged text for masked."""
    pseudonymizer: Pseudonymizer | None = None
    cloud_decision: Any = None
    """The jev-llmcall Decision when Jev picked the cloud model, or the exception if Jev failed."""

    def restore(self, answer: str) -> str:
        return self.pseudonymizer.unmask(answer) if self.pseudonymizer else answer


_EN = {"이름": "NAME", "전화": "PHONE", "이메일": "EMAIL", "주소": "ADDRESS", "사업자번호": "BIZNO",
       "주민번호": "RRN", "카드": "CARD", "계좌": "ACCOUNT", "여권": "PASSPORT", "운전면허": "LICENSE"}


def _english_tag(kind: str, n: int) -> str:
    return f"[{_EN.get(kind, kind)}_{n}]"


class PrivateRouter:
    """Send each prompt to a local model, to the cloud with tags, or to the cloud as is.

    local_model    the id of your on-prem model (vLLM, Ollama, ...)
    cloud_models   ids you allow in the cloud
    jev            an optional jev_llmcall.Router, to pick among cloud_models
    """

    def __init__(
        self,
        local_model: str,
        cloud_models: Iterable[str],
        policy: Policy | None = None,
        jev: Any = None,
        known_names: Iterable[str] = (),
    ) -> None:
        self.local_model = local_model
        self.cloud_models = list(cloud_models)
        if not self.cloud_models:
            raise ValueError("cloud_models is empty")
        self.policy = policy or Policy()
        self.jev = jev
        self.known_names = list(known_names)
        self._secrets = [re.compile(p) for p in self.policy.secret_patterns]

    # ------------------------------------------------------------------
    def route(self, prompt: str, **jev_kwargs: Any) -> Route:
        p = self.policy
        kinds = p.local_kinds | p.mask_kinds
        hits = find(prompt, kinds=kinds, known_names=self.known_names)
        found: dict[str, int] = {}
        for h in hits:
            found[h.kind] = found.get(h.kind, 0) + 1

        local_reason = self._local_reason(prompt, found)
        if local_reason:
            return Route("local", self.local_model, local_reason, found, prompt)

        if any(k in p.mask_kinds for k in found):
            kw = {"tag": _english_tag} if p.english_tags else {}
            ps = Pseudonymizer(kinds=p.mask_kinds, known_names=self.known_names, **kw)
            masked = ps.mask(prompt)
            model, decision = self._pick_cloud(masked, jev_kwargs)
            tags = ", ".join(f"{k} {n}" for k, n in found.items())
            return Route("masked", model, f"tagged {tags}", found, masked, ps, decision)

        model, decision = self._pick_cloud(prompt, jev_kwargs)
        return Route("cloud", model, "nothing sensitive found", found, prompt, None, decision)

    def _local_reason(self, prompt: str, found: dict[str, int]) -> str | None:
        p = self.policy
        hard = [k for k in found if k in p.local_kinds]
        if hard:
            return "contains " + ", ".join(hard)
        for rx in self._secrets:
            if rx.search(prompt):
                return "contains a credential"
        low = prompt.lower()
        for w in p.local_words:
            if w.lower() in low:
                return f"marked '{w}'"
        total = sum(found.values())
        if total >= p.bulk:
            return f"{total} personal values, looks like a record dump"
        return None

    def _pick_cloud(self, prompt: str, jev_kwargs: dict) -> tuple[str, Any]:
        if self.jev is None:
            return self.cloud_models[0], None
        try:
            d = self.jev.select(prompt, self.cloud_models, **jev_kwargs)
            return d.model_id, d
        except Exception as e:  # Jev down or no card: fall back, never block the request
            # Keep the error on the route so a bad key doesn't fail silently forever.
            return self.cloud_models[0], e

    # ------------------------------------------------------------------
    def complete(
        self,
        prompt: str,
        call_local: Callable[[str, str], str],
        call_cloud: Callable[[str, str], str],
        **jev_kwargs: Any,
    ) -> tuple[str, Route]:
        """Route, call the right client with (model_id, prompt), and restore tags in the answer."""
        r = self.route(prompt, **jev_kwargs)
        fn = call_local if r.lane == "local" else call_cloud
        return r.restore(fn(r.model_id, r.prompt)), r
