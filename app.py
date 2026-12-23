import json
import mimetypes
import os
import re
import shutil
import uuid
from contextvars import ContextVar
from datetime import date, datetime, timedelta
from pathlib import Path

from dotenv import load_dotenv
from urllib.parse import unquote

from flask import Flask, g, jsonify, redirect, render_template, request, send_file, send_from_directory, url_for
from markupsafe import Markup, escape

import demo_data
import pacing

load_dotenv()

app = Flask(__name__)

BASE_DIR = Path(__file__).resolve().parent
PROMPTS_DIR = BASE_DIR / "prompts"

# 배포 환경(Vercel 등)은 코드가 담긴 디렉터리가 읽기 전용이라 /tmp 처럼 쓰기 가능한 위치를 써야 한다.
# VERCEL(플랫폼이 자동으로 심어주는 값) 또는 DEMO_MODE(수동 지정)가 있으면 배포 모드로 간주한다.
IS_DEPLOYED = bool(os.environ.get("VERCEL") or os.environ.get("DEMO_MODE"))
DATA_ROOT = Path(os.environ.get("DATA_ROOT", "/tmp/jaso-data")) if IS_DEPLOYED else BASE_DIR / "jaso-data"

# 체험판은 여러 사람이 같은 서버를 쓰므로, 방문자(쿠키)마다 데이터 폴더를 따로 둔다.
_visitor_id = ContextVar("visitor_id", default="shared")
VISITOR_COOKIE = "pm_visitor"


class VisitorPath(os.PathLike):
    """쓸 때마다 현재 방문자의 폴더 기준으로 계산되는 경로."""

    def __init__(self, relative):
        self._relative = relative

    def _now(self):
        return DATA_ROOT / "visitors" / _visitor_id.get() / self._relative

    def __fspath__(self):
        return str(self._now())

    __str__ = __fspath__

    def __truediv__(self, other):
        return self._now() / other

    def __getattr__(self, attr):
        return getattr(self._now(), attr)


def data_path(relative):
    return VisitorPath(relative) if IS_DEPLOYED else DATA_ROOT / relative


DATA_FILE = data_path("experiences.json")
TRASH_FILE = data_path("trash.json")
COMPANIES_DIR = data_path("companies")
JOB_RESEARCH_DIR = data_path("job-research")
ESSAYS_DIR = data_path("essays")
PROFILE_PATH = data_path("profile.json")
INTERVIEW_STATE_PATH = data_path("interview_session.json")
OUTPUT_DIR = data_path("output")
ATTACHMENTS_DIR = data_path("attachments")
ATTACHMENT_IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".gif", ".webp"}
ATTACHMENT_DOC_EXTS = {".pptx"}

CATEGORIES = [
    "대외활동",
    "대내(교내)활동",
    "공모전 및 수상",
    "인턴",
    "아르바이트",
    "군경력",
    "현장실습",
]

ORG_TYPES = [
    "동아리",
    "학회",
    "서포터즈",
    "학생회",
    "랩실",
    "근로",
    "기타",
]

FIELD_OPTIONS = [
    "마케팅/홍보",
    "영업",
    "기획/전략",
    "재무/회계",
    "인사/총무",
    "IT/개발",
    "디자인",
    "복지/공공",
    "교육",
    "미디어/콘텐츠",
    "고객서비스/CS",
    "생산/제조",
    "연구개발(R&D)",
    "물류/무역",
    "기타",
]

TAG_OPTIONS = [
    "문제해결",
    "리더십",
    "협업",
    "책임감",
    "소통",
    "창의성",
    "실행력",
    "분석력",
    "기획력",
    "꼼꼼함",
    "도전정신",
    "위기대응",
]


def load_experiences():
    if not DATA_FILE.exists():
        return []
    with open(DATA_FILE, "r", encoding="utf-8") as f:
        return json.load(f)


def save_experiences(experiences):
    DATA_FILE.parent.mkdir(parents=True, exist_ok=True)
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(experiences, f, ensure_ascii=False, indent=2)


def next_id(experiences):
    return f"exp_{len(experiences) + 1:03d}"


def load_trash():
    if not TRASH_FILE.exists():
        return []
    with open(TRASH_FILE, "r", encoding="utf-8") as f:
        return json.load(f)


def save_trash(trash):
    TRASH_FILE.parent.mkdir(parents=True, exist_ok=True)
    with open(TRASH_FILE, "w", encoding="utf-8") as f:
        json.dump(trash, f, ensure_ascii=False, indent=2)


def unique_id(experiences, trash, preferred_id):
    """preferred_id가 experiences/trash 어디에도 없으면 그대로, 있으면 새 id를 만든다."""
    taken = {e.get("id") for e in experiences} | {e.get("id") for e in trash}
    if preferred_id not in taken:
        return preferred_id
    n = len(experiences) + len(trash) + 1
    while f"exp_{n:03d}" in taken:
        n += 1
    return f"exp_{n:03d}"


def split_custom_field(value, options):
    """저장된 값이 옵션 목록 안에 있으면 (옵션값, ''), 없으면 ('기타', 원래값)을 돌려준다."""
    if not value:
        return options[0], ""
    if value in options:
        return value, ""
    return "기타", value


def sanitize_filename(name):
    return "".join(c for c in name if c not in '/\\:*?"<>|').strip()


def attachment_dir(exp_id):
    return ATTACHMENTS_DIR / exp_id


def save_attachments(exp_id, file_storages):
    """업로드된 파일들을 jaso-data/attachments/{exp_id}/ 아래 저장하고 메타데이터 리스트를 돌려준다.
    허용되지 않는 확장자는 조용히 건너뛴다."""
    saved = []
    for f in file_storages:
        if not f or not f.filename:
            continue
        ext = Path(f.filename).suffix.lower()
        if ext in ATTACHMENT_IMAGE_EXTS:
            kind = "image"
        elif ext in ATTACHMENT_DOC_EXTS:
            kind = "pptx"
        else:
            continue
        exp_dir = attachment_dir(exp_id)
        exp_dir.mkdir(parents=True, exist_ok=True)
        stored_name = datetime.now().strftime("%Y%m%d%H%M%S%f") + ext
        f.save(exp_dir / stored_name)
        saved.append({"filename": stored_name, "original_name": f.filename, "kind": kind})
    return saved


def extract_pptx_text(path):
    """첨부된 PPT 파일에서 텍스트만 뽑아 하나의 문자열로 합친다."""
    from pptx import Presentation
    prs = Presentation(path)
    lines = []
    for slide in prs.slides:
        for shape in slide.shapes:
            if shape.has_text_frame and shape.text_frame.text.strip():
                lines.append(shape.text_frame.text.strip())
    return "\n".join(lines)


def load_prompt(filename):
    path = PROMPTS_DIR / filename
    with open(path, "r", encoding="utf-8") as f:
        return f.read()


def list_companies():
    if not COMPANIES_DIR.exists():
        return []
    return sorted(p.stem for p in COMPANIES_DIR.glob("*.json"))


def load_company(name):
    path = COMPANIES_DIR / f"{sanitize_filename(name)}.json"
    if not path.exists():
        return None
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def save_company(data):
    COMPANIES_DIR.mkdir(parents=True, exist_ok=True)
    path = COMPANIES_DIR / f"{sanitize_filename(data['company'])}.json"
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def list_job_roles():
    if not JOB_RESEARCH_DIR.exists():
        return []
    return sorted(p.stem for p in JOB_RESEARCH_DIR.glob("*.json"))


def load_job_research(job_role):
    path = JOB_RESEARCH_DIR / f"{sanitize_filename(job_role)}.json"
    if not path.exists():
        return None
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def save_job_research(data):
    JOB_RESEARCH_DIR.mkdir(parents=True, exist_ok=True)
    path = JOB_RESEARCH_DIR / f"{sanitize_filename(data['job_role'])}.json"
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def essay_path(company, qnum):
    return ESSAYS_DIR / f"{sanitize_filename(company)}_{qnum}.md"


def list_essays(company):
    if not ESSAYS_DIR.exists():
        return []
    prefix = f"{sanitize_filename(company)}_"
    return sorted(
        p.stem[len(prefix):] for p in ESSAYS_DIR.glob(f"{prefix}*.md") if not p.stem.endswith("_v이전")
    )


def load_essay(company, qnum):
    path = essay_path(company, qnum)
    if not path.exists():
        return None
    with open(path, "r", encoding="utf-8") as f:
        return f.read()


def save_essay(company, qnum, content, backup=True):
    application_paces()  # 글이 바뀌기 전에 오늘 시작 분량을 기록해 둔다.
    ESSAYS_DIR.mkdir(parents=True, exist_ok=True)
    path = essay_path(company, qnum)
    if backup and path.exists():
        backup_path = ESSAYS_DIR / f"{sanitize_filename(company)}_{qnum}_v이전.md"
        path.replace(backup_path)
    with open(path, "w", encoding="utf-8") as f:
        f.write(content)


def applications_path():
    return DATA_FILE.parent / "applications.json"


def load_applications():
    path = applications_path()
    if not path.exists():
        return []
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def save_applications(applications):
    path = applications_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(applications, f, ensure_ascii=False, indent=2)


def other_company_names():
    """기업명 오기 검사에 쓸 이름: 분석한 기업 + 마감 일정에 넣은 기업."""
    return list_companies() + [a["company"] for a in load_applications()]


def draft_lengths(company):
    return [
        len(pacing.get_draft(load_essay(company, n) or ""))
        for n in list_essays(company) if n.isdigit()
    ]


def application_paces():
    """다가오는 마감이 먼저, 지난 마감은 뒤로."""
    today = pacing.today_kst()
    applications, paces, new_day = load_applications(), [], False
    for a in applications:
        lengths = draft_lengths(a["company"])
        if a.get("day") != today.isoformat():
            a["day"], a["day_written"] = today.isoformat(), pacing.written_total(a, lengths)
            new_day = True
        paces.append(pacing.pace(a, lengths, today))
    if new_day:
        save_applications(applications)
    return sorted(paces, key=lambda p: (p["days_left"] < 0, abs(p["days_left"])))


def load_profile():
    if not PROFILE_PATH.exists():
        return {"name": "", "email": "", "phone": ""}
    with open(PROFILE_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


def save_profile(profile):
    PROFILE_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(PROFILE_PATH, "w", encoding="utf-8") as f:
        json.dump(profile, f, ensure_ascii=False, indent=2)


def load_interview_state():
    if not INTERVIEW_STATE_PATH.exists():
        return None
    with open(INTERVIEW_STATE_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


def save_interview_state(state):
    INTERVIEW_STATE_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(INTERVIEW_STATE_PATH, "w", encoding="utf-8") as f:
        json.dump(state, f, ensure_ascii=False, indent=2)


def extract_essay_draft_section(content):
    """자소서 md 파일 전체 텍스트에서 '## 3. 자소서 초안' 섹션 본문만 뽑아낸다."""
    marker = "## 3. 자소서 초안"
    start = content.find(marker)
    if start == -1:
        return content
    start += len(marker)
    end = content.find("\n## ", start)
    section = content[start:end] if end != -1 else content[start:]
    return section.strip()


def extract_json(text):
    try:
        return json.loads(text)
    except (json.JSONDecodeError, TypeError):
        pass
    start = text.find("{")
    end = text.rfind("}")
    if start != -1 and end != -1 and end > start:
        try:
            return json.loads(text[start:end + 1])
        except json.JSONDecodeError:
            return None
    return None


def call_gemini_json(prompt, image_paths=None):
    """Gemini에 프롬프트(+선택적으로 이미지)를 보내고 JSON으로 파싱된 결과를 받는다 (공통 호출부).
    반환값: (결과 dict 또는 None, 에러메시지 또는 None)
    """
    api_key = os.environ.get("GEMINI_API_KEY")
    if not api_key:
        if IS_DEPLOYED:
            return None, f"체험판은 AI를 꺼 둬서 새로 만들지는 않아요. '{demo_data.COMPANY_NAME}'에 미리 작성해 둔 예시 결과로 화면을 볼 수 있어요."
        return None, "GEMINI_API_KEY가 설정되어 있지 않아요. .env 파일에 키를 넣은 뒤 서버를 다시 시작해주세요."

    try:
        from google import genai
        from google.genai import types
    except ImportError:
        return None, "google-genai 패키지가 설치되어 있지 않아요. `py -m pip install google-genai`를 실행해주세요."

    model_name = os.environ.get("GEMINI_MODEL", "gemini-flash-latest")
    try:
        client = genai.Client(api_key=api_key)
        contents = [prompt]
        for image_path in (image_paths or []):
            mime_type = mimetypes.guess_type(str(image_path))[0] or "image/png"
            contents.append(types.Part.from_bytes(data=Path(image_path).read_bytes(), mime_type=mime_type))
        response = client.models.generate_content(
            model=model_name,
            contents=contents,
            config={"response_mime_type": "application/json"},
        )
        data = extract_json(response.text or "")
        if data is None:
            return None, "AI 응답에서 JSON 형식을 찾지 못했어요. 다시 시도해주세요."
        return data, None
    except Exception as e:
        return None, f"AI 호출 중 오류가 발생했어요: {e}"


def generate_experience_draft(context_text, raw_notes, image_paths=None):
    """참고 자료(raw_notes, 첨부 이미지)를 바탕으로 담당업무/성과/배운점 초안을 만든다.
    근거 없는 내용은 지어내지 않고, 정보가 부족하면 '정보 없음'으로 표시하도록 프롬프트에서 강제한다.
    """
    image_paths = image_paths or []
    if not raw_notes.strip() and not image_paths:
        return None, "참고 자료를 먼저 입력해주세요."
    image_note = "\n첨부된 이미지도 참고 자료로 함께 확인하세요." if image_paths else ""
    notes_text = raw_notes.strip() if raw_notes.strip() else "(텍스트 참고자료 없음 — 첨부 이미지 참고)"
    prompt = f"""다음은 한 사람의 활동 정보와, 본인이 그 활동에 대해 자유롭게 적어둔 참고 자료입니다.
참고 자료에 실제로 나온 내용만 근거로 아래 세 항목의 "초안"을 한국어로 작성하세요.
근거 없는 성과·수치·경험은 절대 지어내지 마세요. 참고 자료에 없는 내용은 "정보 없음 (추가로 알려주시면 반영할게요)"라고 쓰세요.{image_note}

[활동 정보]
{context_text}

[참고 자료]
{notes_text}

아래 JSON 형식으로만 답하세요:
{{"duties": "담당/주요 업무 초안", "performance": "성과/정량지표 초안", "insight": "배운 점/인사이트 초안"}}
"""
    return call_gemini_json(prompt, image_paths=image_paths)


def analyze_company(company_name, raw_notes):
    """사용자가 붙여넣은 참고 자료(raw_notes)만 근거로 기업 정보를 정리한다.
    (무료 등급에서는 구글 검색 그라운딩 도구가 429 할당량 오류로 막혀 있어, 검색 대신 붙여넣기 방식을 사용한다 — plan.md 8장 참고)
    """
    if not raw_notes.strip():
        return None, "참고 자료를 먼저 입력해주세요 (홈페이지 소개, 기사 일부 등 아무거나 괜찮아요)."
    instructions = load_prompt("company-analysis.md")
    prompt = f"{instructions}\n\n대상 기업: {company_name}\n\n[참고 자료]\n{raw_notes}"
    data, error = call_gemini_json(prompt)
    if data is not None:
        data.setdefault("company", company_name)
    return data, error


def analyze_job(job_notes):
    """사용자가 붙여넣은 채용공고·직무 자료(job_notes)를 바탕으로 직무 요건을 정리한다."""
    if not job_notes.strip():
        return None, "참고 자료(채용공고 등)를 먼저 입력해주세요."
    instructions = load_prompt("job-analysis.md")
    prompt = f"{instructions}\n\n[참고 자료]\n{job_notes}"
    return call_gemini_json(prompt)


def analyze_keyword_gap(posting_text, resume_text):
    """채용공고 원문과 이력서를 대조해 핵심 키워드 5개와 갭 분석 결과를 만든다."""
    if not posting_text.strip() or not resume_text.strip():
        return None, "채용공고 원문과 이력서를 모두 입력해주세요."
    instructions = load_prompt("keyword-gap-analysis.md")
    prompt = f"{instructions}\n\n[채용공고]\n{posting_text}\n\n[이력서]\n{resume_text}"
    return call_gemini_json(prompt)


def find_experience(experiences, exp_id):
    for e in experiences:
        if e.get("id") == exp_id:
            return e
    return None


def match_experience_star(company_data, experience):
    """경험을 기업 맥락에 맞춰 STAR+Insight로 재구성한다."""
    instructions = load_prompt("star-matching.md")
    company_context = (
        f"기업명: {company_data.get('company', '')}\n"
        f"방향성: {company_data.get('direction', '')}\n"
        f"최근 이슈: {company_data.get('recent_issues', '')}\n"
    )
    experience_context = json.dumps(experience, ensure_ascii=False, indent=2)
    prompt = f"{instructions}\n\n[기업 정보]\n{company_context}\n\n[경험]\n{experience_context}"
    return call_gemini_json(prompt)


def clean_docx_text(text):
    """짧은 요약 필드 안에 어색한 개행이 남지 않도록 정리한다."""
    return text.replace("\r\n", " ").replace("\r", " ").replace("\n", " ") if text else text


def build_resume_docx(profile, experiences, essay_text, essay_company):
    from docx import Document

    doc = Document()
    doc.add_heading(profile.get("name") or "이력서", level=0)
    contact_lines = [
        f"{label}: {profile[key]}" for label, key in [("이메일", "email"), ("휴대폰", "phone")] if profile.get(key)
    ]
    if contact_lines:
        doc.add_paragraph(" | ".join(contact_lines))

    for exp in experiences:
        org = " · ".join([x for x in [exp.get("org_type", ""), exp.get("org_name", "")] if x])
        doc.add_heading(exp.get("title") or org or "경험", level=1)
        doc.add_paragraph(f"{exp.get('category', '')} | {org} | {exp.get('period', '')}")
        if exp.get("duties"):
            doc.add_paragraph(f"담당업무: {clean_docx_text(exp['duties'])}")
        if exp.get("performance"):
            doc.add_paragraph(f"성과: {clean_docx_text(exp['performance'])}")
        if exp.get("result") and exp["result"] != "정보 없음":
            doc.add_paragraph(f"STAR 재구성 성과: {clean_docx_text(exp['result'])}")

    if essay_text:
        doc.add_heading(f"자기소개서 ({essay_company})" if essay_company else "자기소개서", level=1)
        for paragraph in essay_text.replace("\r\n", "\n").split("\n"):
            if paragraph.strip():
                doc.add_paragraph(paragraph.strip())

    return doc


def generate_interview_questions(draft_text, company_context):
    instructions = load_prompt("interview-script-prompt.md")
    prompt = f"{instructions}\n\n[자소서 초안]\n{draft_text}\n\n[기업 정보]\n{company_context}"
    return call_gemini_json(prompt)


def generate_interview_feedback(question, answer_script, user_answer):
    instructions = load_prompt("interview-feedback-prompt.md")
    prompt = (
        f"{instructions}\n\n[질문]\n{question}\n\n[모범 답변 스크립트]\n{answer_script}\n\n"
        f"[사용자 답변]\n{user_answer}"
    )
    return call_gemini_json(prompt)


def generate_interview_summary(transcript_text):
    instructions = load_prompt("interview-summary-prompt.md")
    prompt = f"{instructions}\n\n[면접 문답 및 피드백 전체]\n{transcript_text}"
    return call_gemini_json(prompt)


def format_interview_script(result):
    lines = []
    for i, q in enumerate(result.get("questions", []), start=1):
        lines.append(
            f"**Q{i}. {q.get('question', '')}**\n"
            f"- 이 질문을 뽑은 이유: {q.get('reason', '')}\n"
            f"- 답변 스크립트: {q.get('answer_script', '')}"
        )
    lines.append(f"\n**대비가 더 필요한 부분:** {result.get('needs_more_prep', '')}")
    return "\n\n".join(lines)


def critique_essay(draft_text):
    instructions = load_prompt("weakness-review-prompt.md")
    prompt = f"{instructions}\n\n[자소서 초안]\n{draft_text}"
    return call_gemini_json(prompt)


def quantify_essay(draft_text):
    instructions = load_prompt("quantify-prompt.md")
    prompt = f"{instructions}\n\n[자소서 초안]\n{draft_text}"
    return call_gemini_json(prompt)


def diagnose_essay(draft_text, reference_postings):
    instructions = load_prompt("diagnosis-prompt.md")
    prompt = (
        f"{instructions}\n\n[자소서 초안]\n{draft_text}\n\n"
        f"[참고 채용공고 자료]\n{reference_postings or '(제공된 자료 없음)'}"
    )
    return call_gemini_json(prompt)


def format_critique(result):
    lines = []
    for w in result.get("weak_points", []):
        lines.append(
            f"- 문장: {w.get('sentence', '')}\n"
            f"  - 문제점: {w.get('problem', '')}\n"
            f"  - 왜 부족한가: {w.get('why', '')}\n"
            f"  - 개선 제안: {w.get('suggestion', '')}"
        )
    overall = result.get("overall", {})
    lines.append("\n**총평**")
    lines.append(f"- 가장 큰 문제 3가지: {', '.join(overall.get('top3_issues', []))}")
    lines.append(f"- 가장 먼저 고칠 것: {overall.get('first_to_fix', '')}")
    lines.append(f"- 합격 가능성을 높이려면: {overall.get('how_to_improve_odds', '')}")
    return "\n".join(lines)


def format_quantify(result):
    lines = []
    for o in result.get("opportunities", []):
        lines.append(
            f"- 문장: {o.get('sentence', '')}\n"
            f"  - 숫자가 필요한 이유: {o.get('why_number_helps', '')}\n"
            f"  - 숫자 종류: {o.get('number_type', '')}\n"
            f"  - 확인 질문: {o.get('question_to_user', '')}"
        )
    lines.append(f"\n**핵심 성과 한 줄 요약(안):** {result.get('one_line_summary', '')}")
    return "\n".join(lines)


def format_diagnosis(result):
    lines = [
        f"**지원자 요약:** {result.get('summary', '')}",
        f"**ATS 키워드 매칭 점수:** {result.get('score', '')}/100 ({result.get('score_reason', '')})",
        "\n**핵심 약점**",
    ]
    for w in result.get("weaknesses", []):
        lines.append(f"- {w.get('issue', '')} — {w.get('why', '')} → {w.get('how_to_fix', '')}")
    lines.append("\n**예상 리스크**")
    for r in result.get("risks", []):
        lines.append(f"- [{r.get('severity', '')}] {r.get('issue', '')} (예상 질문: {r.get('expected_question', '')})")
    lines.append(f"\n**최종 판정:** {result.get('verdict', '')}")
    lines.append(f"**개선 우선순위:** {', '.join(result.get('priority_actions', []))}")
    return "\n".join(lines)


def generate_essay_draft(company_data, experience, question_text, char_limit):
    """기업 정보 + STAR 경험 + 문항을 바탕으로 자소서 초안을 만든다."""
    instructions = load_prompt("draft-prompt.md")
    company_context = f"기업명: {company_data.get('company', '')}\n방향성: {company_data.get('direction', '')}"
    experience_context = json.dumps(experience, ensure_ascii=False, indent=2)
    limit_text = f"{char_limit}자 이내" if char_limit else "글자수 제한 없음"
    prompt = (
        f"{instructions}\n\n[기업 정보]\n{company_context}\n\n[경험]\n{experience_context}\n\n"
        f"[문항]\n{question_text}\n\n글자수 제한: {limit_text}"
    )
    return call_gemini_json(prompt)


def generate_job_description(job_data):
    """쌓인 인터뷰/공고 기록을 종합해 직무기술서(비전·업무·K·S·A)를 만든다."""
    if not job_data.get("interviews") and not job_data.get("postings"):
        return None, "인터뷰나 채용공고를 1건 이상 먼저 기록해주세요."
    instructions = load_prompt("job-description.md")
    interviews_text = json.dumps(job_data.get("interviews", []), ensure_ascii=False, indent=2)
    postings_text = json.dumps(job_data.get("postings", []), ensure_ascii=False, indent=2)
    prompt = (
        f"{instructions}\n\n대상 직무: {job_data['job_role']}\n\n"
        f"[인터뷰 기록]\n{interviews_text}\n\n[채용공고 기록]\n{postings_text}"
    )
    return call_gemini_json(prompt)


def rewrite_resume(resume_text, known_numbers):
    """이력서 문장을 숫자 기반 성과 문장으로 재작성한다. 숫자는 known_numbers에 있는 것만 사용한다."""
    if not resume_text.strip():
        return None, "재작성할 이력서 문장을 입력해주세요."
    instructions = load_prompt("resume-rewrite.md")
    prompt = (
        f"{instructions}\n\n[이력서 문장]\n{resume_text}\n\n"
        f"[알고 있는 숫자]\n{known_numbers or '(제공된 숫자 없음)'}"
    )
    return call_gemini_json(prompt)


@app.route("/")
def index():
    experiences = load_experiences()
    return render_template("index.html", experiences=experiences, paces=application_paces())


@app.route("/showcase")
def showcase():
    return send_file(BASE_DIR / "showcase.html")


def bounded_int(value, low, high):
    try:
        number = int(str(value).strip())
    except ValueError:
        return None
    return number if low <= number <= high else None


@app.route("/applications", methods=["GET", "POST"])
def applications():
    error = None
    form = {"company": request.args.get("company", ""), "deadline": "", "questions": "3", "chars_per_question": "700"}
    if request.method == "POST":
        form = {key: request.form.get(key, "").strip() for key in form}
        company = sanitize_filename(form["company"])
        questions = bounded_int(form["questions"], 1, 20)
        per_question = bounded_int(form["chars_per_question"], 50, 5000)
        try:
            deadline = date.fromisoformat(form["deadline"]).isoformat()
        except ValueError:
            deadline = None
        if not company.strip("."):
            error = "기업명을 입력해주세요."
        elif deadline is None:
            error = "마감일을 선택해주세요."
        elif questions is None or per_question is None:
            error = "문항 수는 1~20, 문항당 글자수는 50~5,000 사이로 입력해주세요."
        else:
            previous = load_applications()
            saved = [a for a in previous if a["company"] != company]
            today_record = next(
                ({k: a[k] for k in ("day", "day_written") if k in a} for a in previous if a["company"] == company), {}
            )
            saved.append({
                **today_record, "id": uuid.uuid4().hex[:8], "company": company, "deadline": deadline,
                "questions": questions, "chars_per_question": per_question,
            })
            save_applications(saved)
            if load_company(company) is None:
                # 기업 분석 전에도 직접 쓴 초안을 넣을 수 있게 이름만 있는 기록을 만든다.
                save_company({"company": company})
            return redirect(url_for("applications"))
    return render_template(
        "applications.html", paces=application_paces(), names=list_companies(), error=error, form=form
    )


@app.route("/applications/<app_id>/delete", methods=["POST"])
def application_delete(app_id):
    save_applications([a for a in load_applications() if a["id"] != app_id])
    return redirect(url_for("applications"))


@app.route("/name-check", methods=["POST"])
def name_check():
    data = request.get_json(silent=True) or {}
    text = str(data.get("text", ""))[:20000]
    company = str(data.get("company", ""))
    return jsonify(warnings=pacing.find_other_companies(text, company, other_company_names()))


@app.route("/companies")
def companies_index():
    names = list_companies()
    return render_template("companies_index.html", names=names)


@app.route("/companies/new", methods=["GET", "POST"])
def companies_new():
    if request.method == "POST":
        company_name = request.form.get("company_name", "").strip()
        raw_notes = request.form.get("raw_notes", "")
        if not company_name:
            return render_template("companies_new.html", error="기업명을 입력해주세요.", company_name="", raw_notes=raw_notes)
        data, error = analyze_company(company_name, raw_notes)
        if error:
            return render_template("companies_new.html", error=error, company_name=company_name, raw_notes=raw_notes)
        save_company(data)
        return redirect(url_for("companies_detail", name=data["company"]))
    return render_template("companies_new.html", error=None, company_name="", raw_notes="")


@app.route("/companies/<name>")
def companies_detail(name):
    data = load_company(name)
    if data is None:
        return redirect(url_for("companies_new"))
    essays = list_essays(name)
    return render_template("companies_detail.html", data=data, essays=essays)


@app.route("/companies/<name>/job", methods=["GET", "POST"])
def companies_job(name):
    data = load_company(name)
    if data is None:
        return redirect(url_for("companies_new"))

    if request.method == "POST":
        job_notes = request.form.get("job_notes", "")
        result, error = analyze_job(job_notes)
        if error:
            return render_template("companies_job.html", data=data, error=error, job_notes=job_notes)
        data["required_skills"] = result.get("required_skills", [])
        data["preferred_skills"] = result.get("preferred_skills", [])
        data["ncs_competencies"] = result.get("ncs_competencies", [])
        data["employee_sentiment"] = result.get("employee_sentiment", "")
        save_company(data)
        return redirect(url_for("companies_detail", name=data["company"]))

    return render_template("companies_job.html", data=data, error=None, job_notes="")


@app.route("/companies/<name>/resume-rewrite", methods=["GET", "POST"])
def companies_resume_rewrite(name):
    data = load_company(name)
    if data is None:
        return redirect(url_for("companies_new"))

    if request.method == "POST":
        resume_text = request.form.get("resume_text", "")
        known_numbers = request.form.get("known_numbers", "")
        result, error = rewrite_resume(resume_text, known_numbers)
        if error:
            return render_template(
                "companies_resume_rewrite.html", data=data, error=error,
                resume_text=resume_text, known_numbers=known_numbers,
            )
        data["resume_rewrite"] = result
        save_company(data)
        return redirect(url_for("companies_detail", name=data["company"]))

    return render_template(
        "companies_resume_rewrite.html", data=data, error=None, resume_text="", known_numbers=""
    )


@app.route("/companies/<name>/match", methods=["GET", "POST"])
def companies_match(name):
    data = load_company(name)
    if data is None:
        return redirect(url_for("companies_new"))
    experiences = load_experiences()

    error = None
    matched_id = None
    if request.method == "POST":
        exp_id = request.form.get("exp_id")
        exp = find_experience(experiences, exp_id)
        if exp is None:
            error = "선택한 경험을 찾을 수 없어요."
        else:
            result, err = match_experience_star(data, exp)
            if err:
                error = err
            else:
                exp["situation"] = result.get("situation", "")
                exp["task"] = result.get("task", "")
                exp["action"] = result.get("action", "")
                exp["result"] = result.get("result", "")
                exp["insight"] = result.get("insight", exp.get("insight", ""))
                save_experiences(experiences)
                matched_id = exp_id

    return render_template(
        "companies_match.html", data=data, experiences=experiences, error=error, matched_id=matched_id
    )


def next_essay_number(company):
    existing = list_essays(company)
    nums = [int(n) for n in existing if n.isdigit()]
    return max(nums) + 1 if nums else 1


def render_essay_markdown(question_text, char_limit, result):
    return f"""# 문항
{question_text}

(글자수 제한: {char_limit or '없음'})

## 1. 문항 의도 분석
{result.get('intent_analysis', '')}

## 2. 선택한 경험과 이유
{result.get('chosen_experience_reason', '')}

## 3. 자소서 초안
{result.get('draft', '')}

## 4. 근거가 약한 부분
{result.get('weak_points', '')}

## 5. 추가로 필요한 정보
{result.get('needed_info', '')}
"""


@app.route("/companies/<name>/essay/new", methods=["GET", "POST"])
def companies_essay_new(name):
    data = load_company(name)
    if data is None:
        return redirect(url_for("companies_new"))
    experiences = load_experiences()

    if request.method == "POST":
        question_text = request.form.get("question_text", "").strip()
        char_limit = request.form.get("char_limit", "").strip()
        exp_id = request.form.get("exp_id")
        exp = find_experience(experiences, exp_id)
        if not question_text or exp is None:
            return render_template(
                "companies_essay_new.html", data=data, experiences=experiences,
                error="문항과 경험을 모두 선택해주세요.", question_text=question_text, char_limit=char_limit,
            )
        result, error = generate_essay_draft(data, exp, question_text, char_limit)
        if error:
            return render_template(
                "companies_essay_new.html", data=data, experiences=experiences,
                error=error, question_text=question_text, char_limit=char_limit,
            )
        next_num = next_essay_number(name)
        content = render_essay_markdown(question_text, char_limit, result)
        save_essay(name, next_num, content)
        return redirect(url_for("essay_detail", company=name, qnum=next_num))

    return render_template(
        "companies_essay_new.html", data=data, experiences=experiences, error=None, question_text="", char_limit=""
    )


@app.route("/companies/<name>/essay/manual", methods=["POST"])
def companies_essay_manual(name):
    data = load_company(name)
    if data is None:
        return redirect(url_for("companies_new"))

    question_text = request.form.get("manual_question_text", "").strip()
    draft_text = request.form.get("manual_draft_text", "").strip()
    if not question_text or not draft_text:
        experiences = load_experiences()
        return render_template(
            "companies_essay_new.html", data=data, experiences=experiences,
            error="문항과 이미 쓴 초안을 모두 입력해주세요.", question_text="", char_limit="",
        )

    next_num = next_essay_number(name)
    limit = bounded_int(request.form.get("manual_char_limit", ""), 1, 10000)
    content = pacing.set_draft(f"# 문항\n{pacing.normalize(question_text)}\n", draft_text)
    content = pacing.set_char_limit(content, limit)
    save_essay(name, next_num, content)
    return redirect(url_for("essay_detail", company=name, qnum=next_num, saved=1))


def render_essay(company, qnum, content, error=None):
    draft = pacing.get_draft(content)
    return render_template(
        "essay_detail.html", company=company, qnum=qnum, content=content, error=error,
        draft=draft, rest=pacing.remove_draft(content), char_limit=pacing.get_char_limit(content),
        warnings=pacing.find_other_companies(draft, company, other_company_names()),
        pace=next((p for p in application_paces() if p["company"] == company), None),
    )


@app.route("/essays/<company>/<int:qnum>")
def essay_detail(company, qnum):
    content = load_essay(company, qnum)
    if content is None:
        return redirect(url_for("companies_index"))
    return render_essay(company, qnum, content)


@app.route("/essays/<company>/<int:qnum>/draft", methods=["POST"])
def essay_save_draft(company, qnum):
    content = load_essay(company, qnum)
    if content is None:
        return jsonify(ok=False, error="저장된 글을 찾지 못했어요. 내용을 복사해 두세요."), 404
    data = request.get_json(silent=True) or {}
    draft = data.get("draft")
    if not isinstance(draft, str) or len(draft) > 20000:
        return jsonify(ok=False, error="저장할 수 없는 내용이에요 (20,000자까지)."), 400
    updated = pacing.set_draft(content, draft)
    if "limit" in data:
        updated = pacing.set_char_limit(updated, bounded_int(data["limit"], 1, 10000))
    changed = pacing.normalize(updated) != pacing.normalize(content)
    if changed:
        # 이전 버전 백업은 이번 편집의 첫 저장 때만 남긴다.
        save_essay(company, qnum, updated, backup=bool(data.get("first")))
    pace = next((p for p in application_paces() if p["company"] == company), None)
    return jsonify(
        ok=True, changed=changed, pace_message=pace and pace["message"],
        warnings=pacing.find_other_companies(draft, company, other_company_names()),
    )


@app.route("/essays/<company>/<int:qnum>/critique", methods=["POST"])
def essay_critique(company, qnum):
    content = load_essay(company, qnum)
    if content is None:
        return redirect(url_for("companies_index"))
    result, error = critique_essay(content)
    if error:
        return render_essay(company, qnum, content, error)
    content += "\n\n## 6. 첨삭 결과\n" + format_critique(result)
    save_essay(company, qnum, content)
    return redirect(url_for("essay_detail", company=company, qnum=qnum))


@app.route("/essays/<company>/<int:qnum>/quantify", methods=["POST"])
def essay_quantify(company, qnum):
    content = load_essay(company, qnum)
    if content is None:
        return redirect(url_for("companies_index"))
    result, error = quantify_essay(content)
    if error:
        return render_essay(company, qnum, content, error)
    content += "\n\n## 7. 수치화 제안\n" + format_quantify(result)
    save_essay(company, qnum, content)
    return redirect(url_for("essay_detail", company=company, qnum=qnum))


@app.route("/essays/<company>/<int:qnum>/interview-script", methods=["POST"])
def essay_interview_script(company, qnum):
    content = load_essay(company, qnum)
    if content is None:
        return redirect(url_for("companies_index"))
    company_data = load_company(company) or {}
    company_context = f"기업명: {company_data.get('company', company)}\n방향성: {company_data.get('direction', '')}"
    result, error = generate_interview_questions(content, company_context)
    if error:
        return render_essay(company, qnum, content, error)
    content += "\n\n## 9. 예상 면접질문 & 답변 스크립트\n" + format_interview_script(result)
    save_essay(company, qnum, content)
    return redirect(url_for("essay_detail", company=company, qnum=qnum))


@app.route("/essays/<company>/<int:qnum>/interview/start", methods=["POST"])
def essay_interview_start(company, qnum):
    content = load_essay(company, qnum)
    if content is None:
        return redirect(url_for("companies_index"))
    company_data = load_company(company) or {}
    company_context = f"기업명: {company_data.get('company', company)}\n방향성: {company_data.get('direction', '')}"
    result, error = generate_interview_questions(content, company_context)
    if error:
        return render_essay(company, qnum, content, error)

    interview_state = {
        "company": company,
        "qnum": qnum,
        "questions": result.get("questions", []),
        "user_answers": [],
        "feedbacks": [],
        "index": 0,
        "summary": None,
    }
    save_interview_state(interview_state)
    return redirect(url_for("interview_practice"))


@app.route("/interview/practice", methods=["GET", "POST"])
def interview_practice():
    interview = load_interview_state()
    if not interview:
        return redirect(url_for("index"))

    if request.method == "POST":
        if request.form.get("action") == "finish":
            transcript = "\n\n".join(
                f"Q: {q['question']}\nA: {a}\n피드백: {f}"
                for q, a, f in zip(interview["questions"], interview["user_answers"], interview["feedbacks"])
            )
            summary, error = generate_interview_summary(transcript)
            interview["summary"] = summary.get("summary", "") if summary else f"(총평 생성 실패: {error})"
            save_interview_state(interview)
            return redirect(url_for("interview_practice"))

        user_answer = request.form.get("user_answer", "")
        idx = interview["index"]
        q = interview["questions"][idx]
        feedback, error = generate_interview_feedback(q["question"], q.get("answer_script", ""), user_answer)
        interview["user_answers"].append(user_answer)
        interview["feedbacks"].append(feedback.get("feedback", "") if feedback else f"(피드백 생성 실패: {error})")
        interview["index"] = idx + 1
        save_interview_state(interview)
        return redirect(url_for("interview_practice"))

    return render_template("interview_practice.html", interview=interview)


@app.route("/essays/<company>/<int:qnum>/diagnose", methods=["GET", "POST"])
def essay_diagnose(company, qnum):
    content = load_essay(company, qnum)
    if content is None:
        return redirect(url_for("companies_index"))

    if request.method == "POST":
        reference_postings = request.form.get("reference_postings", "")
        result, error = diagnose_essay(content, reference_postings)
        if error:
            return render_template(
                "essay_diagnose.html", company=company, qnum=qnum, error=error, reference_postings=reference_postings
            )
        content += "\n\n## 8. 시장 적합성 진단\n" + format_diagnosis(result)
        save_essay(company, qnum, content)
        return redirect(url_for("essay_detail", company=company, qnum=qnum))

    return render_template("essay_diagnose.html", company=company, qnum=qnum, error=None, reference_postings="")


@app.route("/companies/<name>/keyword-gap", methods=["GET", "POST"])
def companies_keyword_gap(name):
    data = load_company(name)
    if data is None:
        return redirect(url_for("companies_new"))

    if request.method == "POST":
        posting_text = request.form.get("posting_text", "")
        resume_text = request.form.get("resume_text", "")
        result, error = analyze_keyword_gap(posting_text, resume_text)
        if error:
            return render_template(
                "companies_keyword_gap.html", data=data, error=error,
                posting_text=posting_text, resume_text=resume_text,
            )
        data["keyword_gap"] = result
        save_company(data)
        return redirect(url_for("companies_detail", name=data["company"]))

    return render_template("companies_keyword_gap.html", data=data, error=None, posting_text="", resume_text="")


@app.route("/job-research")
def job_research_index():
    roles = list_job_roles()
    return render_template("job_research_index.html", roles=roles)


@app.route("/job-research/new", methods=["GET", "POST"])
def job_research_new():
    if request.method == "POST":
        job_role = request.form.get("job_role", "").strip()
        if not job_role:
            return render_template("job_research_new.html", error="관심 직무를 입력해주세요.")
        data = {
            "job_role": job_role,
            "reason": request.form.get("reason", ""),
            "interviews": [],
            "postings": [],
            "job_description": None,
        }
        save_job_research(data)
        return redirect(url_for("job_research_detail", job_role=job_role))
    return render_template("job_research_new.html", error=None)


@app.route("/job-research/<job_role>")
def job_research_detail(job_role):
    data = load_job_research(job_role)
    if data is None:
        return redirect(url_for("job_research_new"))
    return render_template("job_research_detail.html", data=data)


@app.route("/job-research/<job_role>/interview/new", methods=["GET", "POST"])
def job_research_interview_new(job_role):
    data = load_job_research(job_role)
    if data is None:
        return redirect(url_for("job_research_new"))

    if request.method == "POST":
        company = request.form.get("company", "").strip()
        if not company:
            return render_template("job_research_interview_new.html", data=data, error="회사명을 입력해주세요.")
        entry = {
            "company": company,
            "department": request.form.get("department", ""),
            "source": request.form.get("source", ""),
            "task_keywords": [k.strip() for k in request.form.get("task_keywords", "").split(",") if k.strip()],
            "competency_keywords": [k.strip() for k in request.form.get("competency_keywords", "").split(",") if k.strip()],
            "notes": request.form.get("notes", ""),
        }
        data["interviews"].append(entry)
        save_job_research(data)
        return redirect(url_for("job_research_detail", job_role=job_role))

    return render_template("job_research_interview_new.html", data=data, error=None)


@app.route("/job-research/<job_role>/interview/<int:idx>/delete", methods=["POST"])
def job_research_interview_delete(job_role, idx):
    data = load_job_research(job_role)
    if data is None:
        return redirect(url_for("job_research_new"))
    if 0 <= idx < len(data["interviews"]):
        data["interviews"].pop(idx)
        save_job_research(data)
    return redirect(url_for("job_research_detail", job_role=job_role))


@app.route("/job-research/<job_role>/posting/new", methods=["GET", "POST"])
def job_research_posting_new(job_role):
    data = load_job_research(job_role)
    if data is None:
        return redirect(url_for("job_research_new"))

    if request.method == "POST":
        company = request.form.get("company", "").strip()
        if not company:
            return render_template("job_research_posting_new.html", data=data, error="회사명을 입력해주세요.")
        entry = {
            "company": company,
            "department": request.form.get("department", ""),
            "responsibilities": request.form.get("responsibilities", ""),
            "requirements": request.form.get("requirements", ""),
            "preferred": request.form.get("preferred", ""),
            "unknown_keywords": [k.strip() for k in request.form.get("unknown_keywords", "").split(",") if k.strip()],
            "required_documents": [k.strip() for k in request.form.get("required_documents", "").split(",") if k.strip()],
            "essay_questions": [q.strip() for q in request.form.get("essay_questions", "").split("\n") if q.strip()],
        }
        data["postings"].append(entry)
        save_job_research(data)
        return redirect(url_for("job_research_detail", job_role=job_role))

    return render_template("job_research_posting_new.html", data=data, error=None)


@app.route("/job-research/<job_role>/posting/<int:idx>/delete", methods=["POST"])
def job_research_posting_delete(job_role, idx):
    data = load_job_research(job_role)
    if data is None:
        return redirect(url_for("job_research_new"))
    if 0 <= idx < len(data["postings"]):
        data["postings"].pop(idx)
        save_job_research(data)
    return redirect(url_for("job_research_detail", job_role=job_role))


@app.route("/job-research/<job_role>/description", methods=["POST"])
def job_research_description(job_role):
    data = load_job_research(job_role)
    if data is None:
        return redirect(url_for("job_research_new"))

    result, error = generate_job_description(data)
    if error:
        return render_template("job_research_detail.html", data=data, description_error=error)
    data["job_description"] = result
    save_job_research(data)
    return redirect(url_for("job_research_detail", job_role=job_role))


@app.route("/resume-word", methods=["GET", "POST"])
def resume_word():
    profile = load_profile()
    experiences = load_experiences()
    essay_options = [
        f"{c}|{n}" for c in list_companies() for n in list_essays(c)
    ]

    if request.method == "POST":
        profile = {
            "name": request.form.get("name", "").strip(),
            "email": request.form.get("email", "").strip(),
            "phone": request.form.get("phone", "").strip(),
        }
        save_profile(profile)

        essay_choice = request.form.get("essay_choice", "")
        essay_text = None
        essay_company = None
        if "|" in essay_choice:
            c, n = essay_choice.split("|", 1)
            content = load_essay(c, n)
            if content:
                essay_text = extract_essay_draft_section(content)
                essay_company = c

        doc = build_resume_docx(profile, experiences, essay_text, essay_company)
        OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
        output_path = OUTPUT_DIR / "이력서.docx"
        doc.save(output_path)
        return send_file(output_path, as_attachment=True, download_name="이력서.docx")

    return render_template(
        "resume_word.html", profile=profile, experiences=experiences, essay_options=essay_options
    )


def parse_experience_form(form):
    """경험 추가/수정 폼 데이터를 (org_type, field, tags, values)로 정리한다."""
    selected_tags = form.getlist("tag_options")
    custom_tags = [t.strip() for t in form.get("tags_custom", "").split(",") if t.strip()]
    tags = selected_tags + [t for t in custom_tags if t not in selected_tags]

    org_type = form.get("org_type", "")
    if org_type == "기타":
        custom = form.get("org_type_custom", "").strip()
        if custom:
            org_type = custom

    field = form.get("field_select", "")
    if field == "기타":
        custom = form.get("field_custom", "").strip()
        if custom:
            field = custom

    values = {
        "category": form.get("category", ""),
        "org_type": form.get("org_type", ""),
        "org_type_custom": form.get("org_type_custom", ""),
        "org_name": form.get("org_name", ""),
        "title": form.get("title", ""),
        "period": form.get("period", ""),
        "field_select": form.get("field_select", ""),
        "field_custom": form.get("field_custom", ""),
        "position": form.get("position", ""),
        "selected_tags": selected_tags,
        "tags_custom": form.get("tags_custom", ""),
        "raw_notes": form.get("raw_notes", ""),
        "duties": form.get("duties", ""),
        "performance": form.get("performance", ""),
        "insight": form.get("insight", ""),
    }
    return org_type, field, tags, values


def experience_draft_context(org_type, field, tags, values):
    return (
        f"카테고리: {values['category']}\n"
        f"활동 유형: {org_type}\n"
        f"활동 기관명: {values['org_name']}\n"
        f"활동 내용 한 줄: {values['title']}\n"
        f"기간: {values['period']}\n"
        f"업종/분야: {field}\n"
        f"직위/직급: {values['position']}\n"
        f"강조 역량: {', '.join(tags)}"
    )


@app.route("/add", methods=["GET", "POST"])
def add():
    if request.method == "POST":
        intent = request.form.get("intent", "save")
        org_type, field, tags, values = parse_experience_form(request.form)

        if intent == "draft":
            draft, error = generate_experience_draft(
                experience_draft_context(org_type, field, tags, values), values["raw_notes"]
            )
            if error:
                values["ai_error"] = error
            elif draft:
                values["duties"] = draft.get("duties", "")
                values["performance"] = draft.get("performance", "")
                values["insight"] = draft.get("insight", "")
            return render_template(
                "add.html",
                categories=CATEGORIES,
                org_types=ORG_TYPES,
                field_options=FIELD_OPTIONS,
                tag_options=TAG_OPTIONS,
                values=values,
                edit_id=None,
                attachments=[],
                links=[],
            )

        experiences = load_experiences()
        new_exp = {
            "id": next_id(experiences),
            "category": values["category"],
            "org_type": org_type,
            "org_name": values["org_name"],
            "title": values["title"],
            "period": values["period"],
            "field": field,
            "position": values["position"],
            "tags": tags,
            "duties": values["duties"],
            "performance": values["performance"],
            "insight": values["insight"],
            "situation": "",
            "task": "",
            "action": "",
            "result": "",
            "attachments": [],
            "links": [],
        }
        experiences.append(new_exp)
        save_experiences(experiences)
        return redirect(url_for("index"))

    return render_template(
        "add.html",
        categories=CATEGORIES,
        org_types=ORG_TYPES,
        field_options=FIELD_OPTIONS,
        tag_options=TAG_OPTIONS,
        values={},
        edit_id=None,
        attachments=[],
        links=[],
    )


@app.route("/experiences/<exp_id>/edit", methods=["GET", "POST"])
def edit_experience(exp_id):
    experiences = load_experiences()
    exp = find_experience(experiences, exp_id)
    if exp is None:
        return redirect(url_for("index"))

    if request.method == "POST":
        intent = request.form.get("intent", "save")
        org_type, field, tags, values = parse_experience_form(request.form)

        if intent == "draft":
            attachments = exp.get("attachments", [])
            image_paths = [
                attachment_dir(exp_id) / a["filename"] for a in attachments if a.get("kind") == "image"
            ]
            combined_notes = values["raw_notes"]
            for a in attachments:
                if a.get("kind") == "pptx":
                    try:
                        pptx_text = extract_pptx_text(attachment_dir(exp_id) / a["filename"])
                        if pptx_text:
                            combined_notes += f"\n\n[첨부 PPT: {a['original_name']}]\n{pptx_text}"
                    except Exception:
                        pass
            links = exp.get("links", [])
            if links:
                combined_notes += "\n\n[참고 링크]\n" + "\n".join(links)

            draft, error = generate_experience_draft(
                experience_draft_context(org_type, field, tags, values), combined_notes, image_paths=image_paths
            )
            if error:
                values["ai_error"] = error
            elif draft:
                values["duties"] = draft.get("duties", "")
                values["performance"] = draft.get("performance", "")
                values["insight"] = draft.get("insight", "")
            return render_template(
                "add.html",
                categories=CATEGORIES,
                org_types=ORG_TYPES,
                field_options=FIELD_OPTIONS,
                tag_options=TAG_OPTIONS,
                values=values,
                edit_id=exp_id,
                attachments=attachments,
                links=links,
            )

        exp["category"] = values["category"]
        exp["org_type"] = org_type
        exp["org_name"] = values["org_name"]
        exp["title"] = values["title"]
        exp["period"] = values["period"]
        exp["field"] = field
        exp["position"] = values["position"]
        exp["tags"] = tags
        exp["duties"] = values["duties"]
        exp["performance"] = values["performance"]
        exp["insight"] = values["insight"]
        save_experiences(experiences)
        return redirect(url_for("index"))

    field_select, field_custom = split_custom_field(exp.get("field", ""), FIELD_OPTIONS)
    org_type_select, org_type_custom = split_custom_field(exp.get("org_type", ""), ORG_TYPES)
    values = {
        "category": exp.get("category", ""),
        "org_type": org_type_select,
        "org_type_custom": org_type_custom,
        "org_name": exp.get("org_name", ""),
        "title": exp.get("title", ""),
        "period": exp.get("period", ""),
        "field_select": field_select,
        "field_custom": field_custom,
        "position": exp.get("position", ""),
        "selected_tags": exp.get("tags", []),
        "tags_custom": "",
        "raw_notes": "",
        "duties": exp.get("duties", ""),
        "performance": exp.get("performance", ""),
        "insight": exp.get("insight", ""),
    }
    return render_template(
        "add.html",
        categories=CATEGORIES,
        org_types=ORG_TYPES,
        field_options=FIELD_OPTIONS,
        tag_options=TAG_OPTIONS,
        values=values,
        edit_id=exp_id,
        attachments=exp.get("attachments", []),
        links=exp.get("links", []),
    )


@app.route("/experiences/<exp_id>/attachments", methods=["POST"])
def add_attachments(exp_id):
    experiences = load_experiences()
    exp = find_experience(experiences, exp_id)
    if exp is None:
        return redirect(url_for("index"))
    new_files = save_attachments(exp_id, request.files.getlist("attachment_files"))
    exp.setdefault("attachments", []).extend(new_files)
    new_links = [line.strip() for line in request.form.get("links_text", "").split("\n") if line.strip()]
    exp.setdefault("links", []).extend(new_links)
    save_experiences(experiences)
    return redirect(url_for("edit_experience", exp_id=exp_id))


@app.route("/experiences/<exp_id>/attachments/<filename>/delete", methods=["POST"])
def delete_attachment(exp_id, filename):
    experiences = load_experiences()
    exp = find_experience(experiences, exp_id)
    if exp is None:
        return redirect(url_for("index"))
    exp["attachments"] = [a for a in exp.get("attachments", []) if a.get("filename") != filename]
    file_path = attachment_dir(exp_id) / filename
    if file_path.exists():
        file_path.unlink()
    save_experiences(experiences)
    return redirect(url_for("edit_experience", exp_id=exp_id))


@app.route("/experiences/<exp_id>/links/<int:idx>/delete", methods=["POST"])
def delete_link(exp_id, idx):
    experiences = load_experiences()
    exp = find_experience(experiences, exp_id)
    if exp is None:
        return redirect(url_for("index"))
    links = exp.get("links", [])
    if 0 <= idx < len(links):
        links.pop(idx)
    exp["links"] = links
    save_experiences(experiences)
    return redirect(url_for("edit_experience", exp_id=exp_id))


@app.route("/experiences/<exp_id>/attachments/<filename>")
def serve_attachment(exp_id, filename):
    return send_from_directory(attachment_dir(exp_id), filename)


@app.route("/experiences/<exp_id>/delete", methods=["POST"])
def delete_experience(exp_id):
    experiences = load_experiences()
    exp = find_experience(experiences, exp_id)
    if exp is None:
        return redirect(url_for("index"))
    experiences = [e for e in experiences if e.get("id") != exp_id]
    trash = load_trash()
    trashed = dict(exp)
    trashed["deleted_at"] = datetime.now().isoformat(timespec="seconds")
    trash.append(trashed)
    save_experiences(experiences)
    save_trash(trash)
    return redirect(url_for("index"))


@app.route("/trash")
def trash_index():
    trash = load_trash()
    return render_template("trash.html", trash=trash)


@app.route("/trash/<exp_id>/restore", methods=["POST"])
def restore_experience(exp_id):
    trash = load_trash()
    item = find_experience(trash, exp_id)
    if item is None:
        return redirect(url_for("trash_index"))
    trash = [e for e in trash if e.get("id") != exp_id]
    experiences = load_experiences()
    restored = dict(item)
    restored.pop("deleted_at", None)
    old_id = restored.get("id", "")
    restored["id"] = unique_id(experiences, trash, old_id)
    if restored["id"] != old_id:
        old_dir = attachment_dir(old_id)
        if old_dir.exists():
            old_dir.rename(attachment_dir(restored["id"]))
    experiences.append(restored)
    save_experiences(experiences)
    save_trash(trash)
    return redirect(url_for("trash_index"))


@app.route("/trash/<exp_id>/delete-forever", methods=["POST"])
def delete_experience_forever(exp_id):
    trash = [e for e in load_trash() if e.get("id") != exp_id]
    save_trash(trash)
    exp_dir = attachment_dir(exp_id)
    if exp_dir.exists():
        shutil.rmtree(exp_dir)
    return redirect(url_for("trash_index"))


def seed_demo_data_if_empty():
    """배포 환경에서 이 방문자의 데이터가 비어있으면 가상의 예시(demo_data.py)를 채운다."""
    if not IS_DEPLOYED or DATA_FILE.exists():
        return

    save_experiences(demo_data.EXPERIENCES)
    save_company(demo_data.COMPANY)
    save_company({"company": demo_data.OTHER_COMPANY_NAME})
    save_job_research(demo_data.JOB_RESEARCH)
    save_essay(
        demo_data.COMPANY_NAME, 1,
        f"# 문항\n{demo_data.QUESTION}\n\n(글자수 제한: 500)\n\n{demo_data.SAMPLE_NOTE}\n\n"
        f"## 3. 자소서 초안\n{demo_data.DRAFT}\n\n"
        f"## 6. 첨삭 결과\n{format_critique(demo_data.CRITIQUE)}\n\n"
        f"## 7. 수치화 제안\n{format_quantify(demo_data.QUANTIFY)}\n\n"
        f"## 8. 시장 적합성 진단\n{format_diagnosis(demo_data.DIAGNOSIS)}\n\n"
        f"## 9. 예상 면접질문 & 답변 스크립트\n{format_interview_script(demo_data.INTERVIEW)}\n",
    )
    today = pacing.today_kst()
    save_applications([
        {**item, "deadline": (today + timedelta(days=item["in_days"])).isoformat()}
        for item in demo_data.APPLICATIONS
    ])


@app.url_value_preprocessor
def decode_path_values(endpoint, values):
    """배포 환경(Vercel)은 한글 주소를 %EC.. 형태 그대로 넘겨서, 여기서 한 번 풀어준다."""
    for key, value in (values or {}).items():
        if isinstance(value, str) and "%" in value:
            values[key] = unquote(value)


@app.before_request
def use_visitor_data():
    if not IS_DEPLOYED or request.endpoint in ("static", "showcase"):
        return
    visitor = request.cookies.get(VISITOR_COOKIE, "")
    if not re.fullmatch(r"[0-9a-f]{32}", visitor):
        visitor = uuid.uuid4().hex
        g.new_visitor = visitor
    _visitor_id.set(visitor)
    seed_demo_data_if_empty()


@app.after_request
def remember_visitor(response):
    visitor = g.pop("new_visitor", None)
    if visitor:
        response.set_cookie(
            VISITOR_COOKIE, visitor, max_age=60 * 60 * 24, httponly=True, samesite="Lax",
            secure=bool(os.environ.get("VERCEL")),
        )
    return response


@app.context_processor
def inject_demo_flag():
    return {
        "is_demo": IS_DEPLOYED, "demo_company": demo_data.COMPANY_NAME,
        "demo_other_company": demo_data.OTHER_COMPANY_NAME,
    }


@app.template_filter("essay_html")
def essay_html(content):
    """자소서 md 텍스트를 제목·문단으로 보여준다. 원문은 모두 이스케이프한다."""
    blocks = []
    for line in content.replace("\r\n", "\n").split("\n"):
        heading = re.match(r"^#{1,3}\s+(?:\d+\.\s*)?(.*)$", line)
        if heading:
            blocks.append(Markup("<h2>{}</h2>").format(heading.group(1)))
        elif line.strip():
            is_note = line.startswith("> ")
            text = str(escape(line[2:] if is_note else line.strip()))
            text = Markup(re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", text))
            css = "note" if is_note else ("sub" if line.startswith("  ") else "")
            blocks.append(Markup('<p class="{}">{}</p>').format(css, text))
    return Markup("").join(blocks)


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=True, use_reloader=False)
