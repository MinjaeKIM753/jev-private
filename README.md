# jev-private

<p align="center">
  <img src="header.png" alt="jev-private: decides before any LLM call whether a prompt goes to the cloud as is, goes with personal data masked, or stays on your own model." width="820">
</p>

<p align="center">
  <img src="https://img.shields.io/badge/python-3.9%2B-3776ab" alt="python 3.9+">
  <img src="https://img.shields.io/badge/decides%20in-%3C1%20ms-brightgreen" alt="decides in under 1 ms">
  <img src="https://img.shields.io/badge/built%20on-kor--pseudo%20%2B%20Jev-blue" alt="built on kor-pseudo and Jev">
  <img src="https://img.shields.io/badge/license-MIT-lightgrey" alt="MIT">
</p>

<p align="center">Decides, before any call, whether a prompt may go to a cloud model, go with personal data swapped for tags, or stay on your own model.</p>

![Three lanes, decided before any call](lanes.png)

| Lane | When | What goes out |
|---|---|---|
| `cloud` | nothing found | the prompt as is |
| `masked` | names, phone numbers, emails, addresses, business numbers, IPs | the prompt with `[NAME_1]`-style tags; the answer comes back with real values |
| `local` | resident registration, card, bank account or passport numbers, API keys, "confidential" or "대외비", or 8+ personal values | nothing |

## Quick start

```bash
pip install "jev-private[jev] @ git+https://github.com/MinjaeKIM753/jev-private"
```

```python
from jev_private import PrivateRouter
from jev_llmcall import Router

router = PrivateRouter(
    local_model="qwen3-32b-local",
    cloud_models=["claude-sonnet-5-6", "gpt-6.3-astra"],
    jev=Router(),          # optional: picks among the cloud models
)

r = router.route("김민재 고객님(010-1234-5678) 문의 요약해 줘")
r.lane      # 'masked'
r.prompt    # '[NAME_1] 고객님([PHONE_1]) 문의 요약해 줘'
answer = r.restore(call_cloud(r.model_id, r.prompt))
```

Or in one step: `router.complete(prompt, call_local=..., call_cloud=...)`, where both callables take `(model_id, prompt)` and return text.

Detection comes from [kor-pseudo](https://github.com/MinjaeKIM753/kor-pseudo), so it is built for Korean personal data. Model choice comes from [jev-llmcall](https://github.com/MinjaeKIM753/jev-llmcall), or the first cloud id you list.

<details>
<summary>Policy and limits</summary>

- Every list above is a field on `Policy`. Move `전화` (phone) to `local_kinds` to keep phone numbers in-house, or add your own words. `english_tags=False` keeps kor-pseudo's `[이름_1]` tags.
- Jev only ever sees the tagged text. If Jev fails, the first cloud id is used.
- Whatever kor-pseudo misses goes to the cloud untagged. A name without a title is the common case today.
- It checks one prompt at a time. Files, images and tool results added later aren't scanned. It isn't a DLP system.
</details>

## Next

- [ ] scan `messages` lists and tool results, not only one prompt
- [ ] daily log of lane decisions for the security team
- [ ] answer quality on masked vs unmasked prompts

MIT
