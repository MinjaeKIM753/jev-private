# jev-private

<p align="center">
  <img src="header.png" alt="jev-private" width="640">
</p>

<p align="center">You hand it a prompt, your local model and the cloud models you allow. It says where the prompt may go, and gets it ready to send.</p>

## What it is

| You bring | You get back |
|---|---|
| The prompt | `lane`: `local`, `masked` or `cloud` |
| Your on-prem model id (vLLM, Ollama ...) | `model_id` to call |
| Cloud model ids you allow | `prompt` to send, tagged when needed |
| A [jev-llmcall](https://github.com/MinjaeKIM753/jev-llmcall) Router, if you have one | `restore()` for the answer |

Detection comes from [kor-pseudo](https://github.com/MinjaeKIM753/kor-pseudo), so it is built for Korean personal data: resident registration numbers, Korean phone, bank and business number formats, Korean names. Cloud model choice comes from Jev, or the first id you list.

## Why it matters

Teams that run a local model next to a cloud API usually pick one by hand, or send everything to the local one and lose quality. Most prompts carry nothing sensitive. Some carry a name that can be swapped for a tag. A few must not leave at all.

![Three lanes, decided before any call](lanes.png)

| Lane | When | What goes out |
|---|---|---|
| `cloud` | nothing found | the prompt as is |
| `masked` | names, phone numbers, emails, addresses, business registration numbers, IPs | the prompt with tags like `[NAME_1]`. The answer comes back with real values |
| `local` | resident registration numbers, card numbers, bank accounts, passports, driver's licenses, an API key or private key, words like "confidential" or "대외비", or 8+ personal values in one prompt | nothing |

## Strong points, and the limits

| | |
|---|---|
| Speed | regex and checksums only, under a millisecond for a normal prompt |
| Jev | only ever sees the tagged text. If Jev fails, the first cloud id is used and the request still goes |
| Policy | every list above is a field on `Policy`. Tags are English by default; `english_tags=False` keeps kor-pseudo's `[이름_1]` style. Kinds use kor-pseudo's names, so move `전화` (phone) to `local_kinds` to keep phone numbers in-house, or add your own words |
| Misses | whatever kor-pseudo misses goes to the cloud untagged. A name with no title is the common case today. See its README |
| Not a DLP | it checks one prompt at a time. Files, images and tool results you add later are not scanned |

## Install and run

```bash
pip install "jev-private[jev] @ git+https://github.com/MinjaeKIM753/jev-private"
```

```python
from jev_private import PrivateRouter
from jev_llmcall import Router

router = PrivateRouter(
    local_model="qwen3-32b-local",
    cloud_models=["claude-sonnet-5-5", "gpt-6.1-sol"],
    jev=Router(),                       # optional
)

# "Summarize the inquiry from customer Kim Minjae (010-1234-5678)"
r = router.route("김민재 고객님(010-1234-5678) 문의 요약해 줘")
r.lane        # 'masked'
r.prompt      # '[NAME_1] 고객님([PHONE_1]) 문의 요약해 줘'
r.model_id    # Jev's pick among the cloud ids

answer = r.restore(call_cloud(r.model_id, r.prompt))
```

Or in one step, with your own clients:

```python
answer, r = router.complete(prompt, call_local=my_vllm, call_cloud=my_cloud)
```

Both callables take `(model_id, prompt)` and return text.

## Next

- [ ] scan `messages` lists and tool results, not only one prompt
- [ ] log of lane decisions per day, for the security team
- [ ] measure answer quality on masked vs unmasked prompts

MIT.
