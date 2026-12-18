import pytest

from jev_private import Policy, PrivateRouter

R = PrivateRouter("qwen3-32b-local", ["claude-sonnet-5-5", "gpt-6.1-sol"])


def test_plain_prompt_goes_to_cloud():
    r = R.route("파이썬에서 리스트를 정렬하는 방법 알려줘")
    assert r.lane == "cloud" and r.model_id == "claude-sonnet-5-5" and r.found == {}


def test_names_and_phones_are_masked_then_restored():
    r = R.route("김민재 고객님(010-1234-5678) 문의 내용을 정중하게 요약해 줘")
    assert r.lane == "masked"
    assert "김민재" not in r.prompt and "[NAME_1]" in r.prompt
    assert r.restore("[NAME_1]님 문의 요약") == "김민재님 문의 요약"


@pytest.mark.parametrize("text", [
    "주민번호 950315-1234567 본인 확인해 줘",
    "카드 4111-1111-1111-1111 결제 취소 문구 써 줘",
    "국민은행 123456-01-234567 로 환불 안내문",
])
def test_hard_kinds_stay_local(text):
    r = R.route(text)
    assert r.lane == "local" and r.model_id == "qwen3-32b-local"
    assert r.prompt == text


def test_secrets_and_marked_docs_stay_local():
    assert R.route("이 키로 테스트해 줘 sk-ant-api03-abcdefghijklmnopqrstuvwx").reason == "contains a credential"
    assert R.route("[대외비] 3분기 조직 개편안 요약").lane == "local"


def test_bulk_records_stay_local():
    rows = "\n".join(f"홍길{c} 고객님 010-1111-{i:04d}" for i, c in enumerate("동순자영민"))
    r = R.route("아래 명단 정리해 줘\n" + rows)
    assert r.lane == "local" and "record dump" in r.reason


def test_custom_policy():
    r = PrivateRouter("local", ["cloud"], Policy(local_kinds=frozenset({"주민번호", "전화"}), mask_kinds=frozenset({"이름"})))
    assert r.route("010-1234-5678 로 연락").lane == "local"


class FakeJev:
    def __init__(self, fail=False):
        self.fail, self.seen = fail, None

    def select(self, prompt, models, **kw):
        if self.fail:
            raise RuntimeError("timeout")
        self.seen = prompt
        return type("D", (), {"model_id": models[-1]})()


def test_jev_picks_cloud_model_and_only_sees_masked_text():
    jev = FakeJev()
    r = PrivateRouter("local", ["a", "b"], jev=jev).route("이서연 대리 메일 초안")
    assert r.model_id == "b" and "이서연" not in jev.seen


def test_jev_failure_falls_back():
    r = PrivateRouter("local", ["a", "b"], jev=FakeJev(fail=True)).route("hello")
    assert r.model_id == "a"


def test_complete_calls_the_right_client():
    calls = []
    local = lambda m, p: calls.append(("local", m)) or "로컬 답"
    cloud = lambda m, p: calls.append(("cloud", m, p)) or "[NAME_1]님께 회신했습니다"
    out, r = R.complete("박지훈 님께 회신 메일 써 줘", local, cloud)
    assert out == "박지훈님께 회신했습니다" and calls[0][0] == "cloud" and "박지훈" not in calls[0][2]
    out, r = R.complete("주민번호 950315-1234567", local, cloud)
    assert out == "로컬 답" and r.lane == "local"


def test_jev_error_is_kept_on_the_route():
    r = PrivateRouter("local", ["a", "b"], jev=FakeJev(fail=True)).route("hello")
    assert isinstance(r.cloud_decision, Exception)


def test_google_key_stays_local():
    r = PrivateRouter("local", ["a"]).route("키는 AIza" + "x" * 35 + " 입니다")
    assert r.lane == "local"


def test_korean_tags_when_asked():
    r = PrivateRouter("local", ["a"], Policy(english_tags=False)).route("김민재 고객님 문의")
    assert "[이름_1]" in r.prompt and r.restore("[이름_1]님") == "김민재님"
