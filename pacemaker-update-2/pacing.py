"""글자수, 기업명 오기 검사, 마감 역산 페이스. AI를 쓰지 않는 규칙 기반 기능."""
import math
import re
from datetime import date, datetime, timedelta, timezone

KST = timezone(timedelta(hours=9))
DRAFT_MARKER = "## 3. 자소서 초안"
_DRAFT_HEADING = re.compile(r"^## 3\. 자소서 초안[ \t]*$", re.M)
_NEXT_HEADING = re.compile(r"^## ", re.M)
_LIMIT_LINE = re.compile(r"^\(글자수 제한:([^)\n]*)\)[ \t]*\n?", re.M)


def today_kst():
    return datetime.now(KST).date()


def normalize(text):
    return (text or "").replace("\r\n", "\n").replace("\r", "\n")


# ---------- 글자수 ----------
def count_chars(text):
    """화면의 editor.js와 같은 기준: 줄바꿈 1자, 바이트는 한글 등 2바이트."""
    text = normalize(text)
    return {
        "with_spaces": len(text),
        "no_spaces": len(re.sub(r"\s", "", text)),
        "bytes": sum(1 if ord(c) < 128 else 2 for c in text),
    }


# ---------- 자소서 마크다운에서 초안 다루기 ----------
def _draft_span(content):
    heading = _DRAFT_HEADING.search(content)
    if not heading:
        return None
    following = _NEXT_HEADING.search(content, heading.end())
    return heading.start(), heading.end(), following.start() if following else len(content)


def get_draft(content):
    span = _draft_span(normalize(content))
    return normalize(content)[span[1]:span[2]].strip() if span else ""


def set_draft(content, draft):
    content = normalize(content)
    # 초안 속 '## ' 줄이 다음 구역의 제목으로 읽히지 않게 한 칸 들여쓴다.
    draft = re.sub(r"^(#{1,3}\s)", r" \1", normalize(draft).strip(), flags=re.M)
    span = _draft_span(content)
    if span is None:
        return f"{content.rstrip()}\n\n{DRAFT_MARKER}\n{draft}\n"
    tail = content[span[2]:]
    return f"{content[:span[1]]}\n{draft}\n" + (f"\n{tail}" if tail else "")


def remove_draft(content):
    content = normalize(content)
    span = _draft_span(content)
    return content[:span[0]] + content[span[2]:] if span else content


def _question_end(content):
    first = _NEXT_HEADING.search(content)
    return first.start() if first else len(content)


def get_char_limit(content):
    content = normalize(content)
    line = _LIMIT_LINE.search(content[:_question_end(content)])
    digits = re.search(r"\d+", line.group(1).replace(",", "")) if line else None
    return int(digits.group()) if digits and int(digits.group()) > 0 else None


def set_char_limit(content, limit):
    content = normalize(content)
    end = _question_end(content)
    head = _LIMIT_LINE.sub("", content[:end]).rstrip()
    if limit:
        head += f"\n\n(글자수 제한: {limit})"
    return f"{head}\n\n{content[end:]}"


# ---------- 기업명 오기 검사 ----------
def _core_name(name):
    return re.sub(r"\(주\)|㈜|주식회사|\(유\)", "", name or "").strip()


def _key(name):
    return re.sub(r"\s", "", _core_name(name)).lower()


def _pattern(name):
    chars = [c for c in _core_name(name) if not c.isspace()]
    body = r"[ \t]*".join(re.escape(c) for c in chars)
    # 영문 이름은 다른 단어 속 글자(risk 안의 SK)를 잡지 않는다.
    if chars[0].isascii() and chars[0].isalnum():
        body = r"(?<![A-Za-z0-9])" + body
    if chars[-1].isascii() and chars[-1].isalnum():
        body = body + r"(?![A-Za-z0-9])"
    return re.compile(body, re.IGNORECASE)


def find_other_companies(text, current, others):
    """text에 남아 있는 '지금 지원하는 곳이 아닌' 기업 이름을 찾는다."""
    text = normalize(text)
    own = [m.span() for m in _pattern(current).finditer(text)] if _key(current) else []
    hits, seen = [], {_key(current)}
    for name in others:
        key = _key(name)
        if len(key) < 2 or key in seen:
            continue
        seen.add(key)
        found = [
            m for m in _pattern(name).finditer(text)
            if not any(start <= m.start() and m.end() <= end for start, end in own)
        ]
        if found:
            first = found[0]
            snippet = text[max(first.start() - 15, 0):first.end() + 15].replace("\n", " ").strip()
            hits.append({"name": name, "count": len(found), "snippet": snippet})
    return hits


# ---------- 마감 역산 ----------
def written_total(application, draft_lengths):
    """문항 수만큼만, 문항당 분량까지만 센다."""
    longest = sorted(draft_lengths, reverse=True)[:application["questions"]]
    return sum(min(n, application["chars_per_question"]) for n in longest)


def pace(application, draft_lengths, today=None):
    """마감 전날까지 끝낸다고 보고, 남은 분량을 남은 날로 나눈다."""
    today = today or today_kst()
    days_left = (date.fromisoformat(application["deadline"]) - today).days
    questions = application["questions"]
    per_question = application["chars_per_question"]
    target = questions * per_question
    written = written_total(application, draft_lengths)
    remaining = max(target - written, 0)
    # 오늘 목표는 하루를 시작할 때의 분량으로 정해서, 쓰는 동안 바뀌지 않게 한다.
    start = application.get("day_written", written) if application.get("day") == today.isoformat() else written
    per_day, done_today, left_today = 0, max(written - start, 0), 0

    if days_left < 0:
        state, message = "over", "마감이 지났어요."
    elif remaining == 0:
        state, message = "done", "분량을 다 채웠어요. 내기 전에 기업명과 맞춤법을 확인하세요."
    elif days_left == 0:
        state, per_day = "today", remaining
        message = f"오늘 마감이에요. {remaining:,}자가 남았어요."
    else:
        state, per_day = "going", math.ceil(max(target - start, 0) / days_left)
        left_today = min(max(per_day - (written - start), 0), remaining)
        if left_today == 0:
            message = f"오늘 분량을 다 썼어요. 오늘 {done_today:,}자를 썼어요."
        elif done_today:
            message = f"오늘 {per_day:,}자 중 {done_today:,}자를 썼어요. {left_today:,}자 남았어요."
        else:
            message = f"마감 전날까지 끝내려면 오늘 {left_today:,}자를 쓰면 돼요."

    label = "D-DAY" if days_left == 0 else (f"D-{days_left}" if days_left > 0 else f"D+{-days_left}")
    return {
        **application,
        "days_left": days_left, "label": label, "target": target, "written": written,
        "remaining": remaining, "per_day": per_day,
        "done_today": done_today, "left_today": left_today,
        "percent": written * 100 // target if target else 0,
        "state": state, "message": message,
    }
