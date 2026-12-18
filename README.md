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

Detection comes from [kor-pseudo](https://github.com/MinjaeKIM753/kor-pseudo). Cloud model choice comes from Jev, or the first id you list.

## Why it matters

Teams that run a local model next to a cloud API usually pick one by hand, or send everything to the local one and lose quality. Most prompts carry nothing sensitive. Some carry a name that can be swapped for a tag. A few must not leave at all.

![Three lanes, decided before any call](lanes.png)

| Lane | When | What goes out |
|---|---|---|
| `cloud` | nothing found | the prompt as is |
| `masked` | 이름, 전화, 이메일, 주소, 사업자번호, IP | the prompt with tags. The answer comes back with real values |
| `local` | 주민번호, 카드, 계좌, 여권, 운전면허, an API key or private key, "대외비" / "confidential", or 8+ personal values in one prompt | nothing |

## Strong points, and the limits

| | |
|---|---|
| Speed | regex and checksums only, under a millisecond for a normal prompt |
| Jev | only ever sees the tagged text. If Jev fails, the first cloud id is used and the request still goes |
| Policy | every list above is a field on `Policy`. Move `전화` to local, add your own words |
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

r = router.route("김민재 고객님(010-1234-5678) 문의 요약해 줘")
r.lane        # 'masked'
r.prompt      # '[이름_1] 고객님([전화_1]) 문의 요약해 줘'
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

## 한국어

프롬프트마다 로컬 모델로 보낼지, 개인정보를 태그로 바꿔 클라우드로 보낼지, 그대로 클라우드로 보낼지 정합니다. 주민번호, 카드, 계좌, API 키, 대외비 문서는 로컬에만 남고, 이름이나 전화번호는 태그로 바꿔 보낸 뒤 답에서 되돌립니다. 클라우드 모델 선택은 jev-llmcall이 맡습니다.

MIT.
