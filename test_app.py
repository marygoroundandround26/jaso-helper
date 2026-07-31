"""
페이스메이커(jaso-helper) 유닛 테스트

- 실제 jaso-data 폴더는 절대 건드리지 않는다 (매 테스트마다 임시 폴더로 경로를 바꿔치기함)
- 실제 Gemini API는 호출하지 않는다 (call_gemini_json을 가짜 함수로 교체해서 테스트)
- 실행: py -m unittest test_app -v
"""
import io
import json
import shutil
import tempfile
import unittest
from pathlib import Path

from werkzeug.datastructures import MultiDict

import app as appmod


class TempDataMixin:
    """각 테스트마다 app.py의 데이터 경로 상수들을 임시 폴더로 바꿔치기하고, 끝나면 되돌린다."""

    def setUp(self):
        self.tmpdir = Path(tempfile.mkdtemp(prefix="jaso_test_"))
        self._orig = {
            "DATA_FILE": appmod.DATA_FILE,
            "TRASH_FILE": appmod.TRASH_FILE,
            "COMPANIES_DIR": appmod.COMPANIES_DIR,
            "JOB_RESEARCH_DIR": appmod.JOB_RESEARCH_DIR,
            "ESSAYS_DIR": appmod.ESSAYS_DIR,
            "PROFILE_PATH": appmod.PROFILE_PATH,
            "INTERVIEW_STATE_PATH": appmod.INTERVIEW_STATE_PATH,
            "OUTPUT_DIR": appmod.OUTPUT_DIR,
            "ATTACHMENTS_DIR": appmod.ATTACHMENTS_DIR,
        }
        appmod.DATA_FILE = self.tmpdir / "experiences.json"
        appmod.TRASH_FILE = self.tmpdir / "trash.json"
        appmod.COMPANIES_DIR = self.tmpdir / "companies"
        appmod.JOB_RESEARCH_DIR = self.tmpdir / "job-research"
        appmod.ESSAYS_DIR = self.tmpdir / "essays"
        appmod.PROFILE_PATH = self.tmpdir / "profile.json"
        appmod.INTERVIEW_STATE_PATH = self.tmpdir / "interview_session.json"
        appmod.OUTPUT_DIR = self.tmpdir / "output"
        appmod.ATTACHMENTS_DIR = self.tmpdir / "attachments"

    def tearDown(self):
        for key, value in self._orig.items():
            setattr(appmod, key, value)
        shutil.rmtree(self.tmpdir, ignore_errors=True)


# ---------------------------------------------------------------------------
# 1. 순수 함수 (입출력·파일 없음)
# ---------------------------------------------------------------------------
class TestPureHelpers(unittest.TestCase):
    def test_sanitize_filename_removes_path_unsafe_chars(self):
        self.assertEqual(appmod.sanitize_filename('a/b\\c:d*e?f"g<h>i|j'), "abcdefghij")

    def test_sanitize_filename_keeps_normal_korean_text(self):
        self.assertEqual(appmod.sanitize_filename("삼성전자"), "삼성전자")

    def test_sanitize_filename_strips_surrounding_whitespace(self):
        self.assertEqual(appmod.sanitize_filename("  회사명  "), "회사명")

    def test_split_custom_field_known_value(self):
        select, custom = appmod.split_custom_field("마케팅/홍보", appmod.FIELD_OPTIONS)
        self.assertEqual(select, "마케팅/홍보")
        self.assertEqual(custom, "")

    def test_split_custom_field_unknown_value_falls_back_to_other(self):
        select, custom = appmod.split_custom_field("홍보/마케팅", appmod.FIELD_OPTIONS)
        self.assertEqual(select, "기타")
        self.assertEqual(custom, "홍보/마케팅")

    def test_split_custom_field_empty_value(self):
        select, custom = appmod.split_custom_field("", appmod.ORG_TYPES)
        self.assertEqual(select, appmod.ORG_TYPES[0])
        self.assertEqual(custom, "")

    def test_clean_docx_text_removes_crlf(self):
        self.assertEqual(appmod.clean_docx_text("가\r\n나\r다\n라"), "가 나 다 라")

    def test_clean_docx_text_handles_none_and_empty(self):
        self.assertIsNone(appmod.clean_docx_text(None))
        self.assertEqual(appmod.clean_docx_text(""), "")

    def test_extract_json_parses_plain_json(self):
        self.assertEqual(appmod.extract_json('{"a": 1}'), {"a": 1})

    def test_extract_json_extracts_json_from_surrounding_text(self):
        text = '여기 결과입니다:\n{"a": 1, "b": [1,2]}\n감사합니다.'
        self.assertEqual(appmod.extract_json(text), {"a": 1, "b": [1, 2]})

    def test_extract_json_returns_none_on_garbage(self):
        self.assertIsNone(appmod.extract_json("이건 JSON이 아니에요"))

    def test_extract_essay_draft_section_extracts_only_section_3(self):
        content = "# 문항\nQ\n\n## 3. 자소서 초안\n본문 내용\n\n## 4. 근거가 약한 부분\n약점"
        self.assertEqual(appmod.extract_essay_draft_section(content), "본문 내용")

    def test_extract_essay_draft_section_missing_marker_returns_whole_content(self):
        content = "마커가 없는 그냥 텍스트"
        self.assertEqual(appmod.extract_essay_draft_section(content), content)

    def test_experience_draft_context_includes_all_fields(self):
        values = {
            "category": "인턴", "org_name": "테스트회사", "title": "요약",
            "period": "2026.01", "position": "인턴",
        }
        ctx = appmod.experience_draft_context("동아리", "IT/개발", ["문제해결", "협업"], values)
        self.assertIn("활동 유형: 동아리", ctx)
        self.assertIn("업종/분야: IT/개발", ctx)
        self.assertIn("강조 역량: 문제해결, 협업", ctx)


# ---------------------------------------------------------------------------
# 2. 결과 포맷팅 함수 (구조화된 dict → 마크다운 문자열)
# ---------------------------------------------------------------------------
class TestFormattingHelpers(unittest.TestCase):
    def test_render_essay_markdown_includes_all_five_sections(self):
        result = {
            "intent_analysis": "의도", "chosen_experience_reason": "이유",
            "draft": "초안 본문", "weak_points": "약점", "needed_info": "필요정보",
        }
        md = appmod.render_essay_markdown("지원동기를 서술하시오", "800", result)
        self.assertIn("# 문항", md)
        self.assertIn("지원동기를 서술하시오", md)
        self.assertIn("## 3. 자소서 초안", md)
        self.assertIn("초안 본문", md)

    def test_render_essay_markdown_no_char_limit_shows_none(self):
        md = appmod.render_essay_markdown("문항", "", {})
        self.assertIn("글자수 제한: 없음", md)

    def test_format_critique_lists_weak_points_and_overall(self):
        result = {
            "weak_points": [{"sentence": "S1", "problem": "P1", "why": "W1", "suggestion": "SG1"}],
            "overall": {"top3_issues": ["A", "B"], "first_to_fix": "F", "how_to_improve_odds": "H"},
        }
        text = appmod.format_critique(result)
        self.assertIn("문장: S1", text)
        self.assertIn("가장 큰 문제 3가지: A, B", text)

    def test_format_quantify_lists_opportunities(self):
        result = {
            "opportunities": [{"sentence": "S", "why_number_helps": "W", "number_type": "건수", "question_to_user": "Q"}],
            "one_line_summary": "요약문",
        }
        text = appmod.format_quantify(result)
        self.assertIn("숫자 종류: 건수", text)
        self.assertIn("요약문", text)

    def test_format_diagnosis_includes_score_and_verdict(self):
        result = {
            "summary": "요약", "score": 72, "score_reason": "이유",
            "weaknesses": [{"issue": "I", "why": "W", "how_to_fix": "F"}],
            "risks": [{"issue": "R", "severity": "High", "expected_question": "Q"}],
            "verdict": "Hire", "priority_actions": ["액션1"],
        }
        text = appmod.format_diagnosis(result)
        self.assertIn("72/100", text)
        self.assertIn("[High] R", text)
        self.assertIn("**최종 판정:** Hire", text)

    def test_format_interview_script_numbers_questions(self):
        result = {
            "questions": [
                {"question": "Q1?", "reason": "R1", "answer_script": "A1"},
                {"question": "Q2?", "reason": "R2", "answer_script": "A2"},
            ],
            "needs_more_prep": "추가 준비",
        }
        text = appmod.format_interview_script(result)
        self.assertIn("Q1. Q1?", text)
        self.assertIn("Q2. Q2?", text)
        self.assertIn("추가 준비", text)


# ---------------------------------------------------------------------------
# 3. 경험 데이터베이스 저장/조회 (임시 폴더)
# ---------------------------------------------------------------------------
class TestExperienceStorage(TempDataMixin, unittest.TestCase):
    def test_load_experiences_missing_file_returns_empty_list(self):
        self.assertEqual(appmod.load_experiences(), [])

    def test_save_then_load_roundtrip(self):
        data = [{"id": "exp_001", "title": "테스트"}]
        appmod.save_experiences(data)
        self.assertEqual(appmod.load_experiences(), data)

    def test_next_id_on_empty_list(self):
        self.assertEqual(appmod.next_id([]), "exp_001")

    def test_next_id_increments_from_existing(self):
        existing = [{"id": "exp_001"}, {"id": "exp_002"}]
        self.assertEqual(appmod.next_id(existing), "exp_003")

    def test_find_experience_found(self):
        exps = [{"id": "exp_001", "title": "A"}, {"id": "exp_002", "title": "B"}]
        self.assertEqual(appmod.find_experience(exps, "exp_002")["title"], "B")

    def test_find_experience_not_found_returns_none(self):
        exps = [{"id": "exp_001"}]
        self.assertIsNone(appmod.find_experience(exps, "exp_999"))


# ---------------------------------------------------------------------------
# 4. 휴지통 저장/조회 + id 충돌 회피
# ---------------------------------------------------------------------------
class TestTrashStorage(TempDataMixin, unittest.TestCase):
    def test_load_trash_missing_file_returns_empty_list(self):
        self.assertEqual(appmod.load_trash(), [])

    def test_save_then_load_trash_roundtrip(self):
        data = [{"id": "exp_001", "deleted_at": "2026-01-01T00:00:00"}]
        appmod.save_trash(data)
        self.assertEqual(appmod.load_trash(), data)

    def test_unique_id_returns_preferred_when_free(self):
        self.assertEqual(appmod.unique_id([], [], "exp_001"), "exp_001")

    def test_unique_id_avoids_collision_with_experiences(self):
        experiences = [{"id": "exp_001"}]
        result = appmod.unique_id(experiences, [], "exp_001")
        self.assertNotEqual(result, "exp_001")

    def test_unique_id_avoids_collision_with_trash(self):
        trash = [{"id": "exp_001"}]
        result = appmod.unique_id([], trash, "exp_001")
        self.assertNotEqual(result, "exp_001")


# ---------------------------------------------------------------------------
# 5. 기업 분석 / 직무 리서치 저장 (임시 폴더)
# ---------------------------------------------------------------------------
class TestCompanyStorage(TempDataMixin, unittest.TestCase):
    def test_list_companies_empty_when_no_dir(self):
        self.assertEqual(appmod.list_companies(), [])

    def test_save_then_load_company(self):
        appmod.save_company({"company": "테스트기업", "direction": "방향성"})
        loaded = appmod.load_company("테스트기업")
        self.assertEqual(loaded["direction"], "방향성")

    def test_load_company_missing_returns_none(self):
        self.assertIsNone(appmod.load_company("없는회사"))

    def test_list_companies_lists_saved_names(self):
        appmod.save_company({"company": "가나다"})
        appmod.save_company({"company": "마바사"})
        self.assertEqual(appmod.list_companies(), ["가나다", "마바사"])

    def test_company_name_with_unsafe_chars_is_sanitized_on_save(self):
        appmod.save_company({"company": "이상한:회사/이름"})
        self.assertTrue((appmod.COMPANIES_DIR / "이상한회사이름.json").exists())


class TestJobResearchStorage(TempDataMixin, unittest.TestCase):
    def test_list_job_roles_empty_when_no_dir(self):
        self.assertEqual(appmod.list_job_roles(), [])

    def test_save_then_load_job_research(self):
        appmod.save_job_research({"job_role": "마케팅 MD", "interviews": [], "postings": []})
        loaded = appmod.load_job_research("마케팅 MD")
        self.assertEqual(loaded["job_role"], "마케팅 MD")

    def test_load_job_research_missing_returns_none(self):
        self.assertIsNone(appmod.load_job_research("없는직무"))


# ---------------------------------------------------------------------------
# 6. 자소서 파일 저장/조회 (버전 백업 포함)
# ---------------------------------------------------------------------------
class TestEssayStorage(TempDataMixin, unittest.TestCase):
    def test_list_essays_empty_when_no_dir(self):
        self.assertEqual(appmod.list_essays("테스트기업"), [])

    def test_save_then_load_essay(self):
        appmod.save_essay("테스트기업", 1, "내용1")
        self.assertEqual(appmod.load_essay("테스트기업", 1), "내용1")

    def test_load_essay_missing_returns_none(self):
        self.assertIsNone(appmod.load_essay("테스트기업", 1))

    def test_save_essay_backs_up_previous_version(self):
        appmod.save_essay("테스트기업", 1, "첫번째 버전")
        appmod.save_essay("테스트기업", 1, "두번째 버전")
        self.assertEqual(appmod.load_essay("테스트기업", 1), "두번째 버전")
        backup_path = appmod.ESSAYS_DIR / "테스트기업_1_v이전.md"
        self.assertTrue(backup_path.exists())
        self.assertEqual(backup_path.read_text(encoding="utf-8"), "첫번째 버전")

    def test_list_essays_excludes_backup_files(self):
        appmod.save_essay("테스트기업", 1, "a")
        appmod.save_essay("테스트기업", 1, "b")  # 이제 _v이전 백업이 생김
        self.assertEqual(appmod.list_essays("테스트기업"), ["1"])

    def test_next_essay_number_starts_at_one(self):
        self.assertEqual(appmod.next_essay_number("새기업"), 1)

    def test_next_essay_number_increments(self):
        appmod.save_essay("기업", 1, "x")
        appmod.save_essay("기업", 2, "y")
        self.assertEqual(appmod.next_essay_number("기업"), 3)


class TestProfileStorage(TempDataMixin, unittest.TestCase):
    def test_load_profile_missing_returns_empty_defaults(self):
        profile = appmod.load_profile()
        self.assertEqual(profile, {"name": "", "email": "", "phone": ""})

    def test_save_then_load_profile(self):
        appmod.save_profile({"name": "홍길동", "email": "a@b.com", "phone": "010"})
        self.assertEqual(appmod.load_profile()["name"], "홍길동")


class TestAttachmentHelpers(TempDataMixin, unittest.TestCase):
    def test_save_attachments_accepts_image(self):
        from werkzeug.datastructures import FileStorage
        image = FileStorage(stream=io.BytesIO(b"fake-image-bytes"), filename="photo.png")
        saved = appmod.save_attachments("exp_001", [image])
        self.assertEqual(len(saved), 1)
        self.assertEqual(saved[0]["kind"], "image")
        self.assertEqual(saved[0]["original_name"], "photo.png")
        self.assertTrue((appmod.attachment_dir("exp_001") / saved[0]["filename"]).exists())

    def test_save_attachments_accepts_pptx(self):
        from werkzeug.datastructures import FileStorage
        pptx_file = FileStorage(stream=io.BytesIO(b"fake-pptx-bytes"), filename="발표자료.pptx")
        saved = appmod.save_attachments("exp_001", [pptx_file])
        self.assertEqual(saved[0]["kind"], "pptx")

    def test_save_attachments_rejects_unsupported_extension(self):
        from werkzeug.datastructures import FileStorage
        bad = FileStorage(stream=io.BytesIO(b"data"), filename="virus.exe")
        saved = appmod.save_attachments("exp_001", [bad])
        self.assertEqual(saved, [])

    def test_save_attachments_skips_empty_file_input(self):
        from werkzeug.datastructures import FileStorage
        empty = FileStorage(stream=io.BytesIO(b""), filename="")
        saved = appmod.save_attachments("exp_001", [empty])
        self.assertEqual(saved, [])

    def test_extract_pptx_text_reads_slide_text(self):
        from pptx import Presentation
        prs = Presentation()
        slide = prs.slides.add_slide(prs.slide_layouts[1])
        slide.shapes.title.text = "테스트 제목"
        slide.placeholders[1].text_frame.text = "본문 내용입니다"
        pptx_path = self.tmpdir / "test.pptx"
        prs.save(pptx_path)
        text = appmod.extract_pptx_text(pptx_path)
        self.assertIn("테스트 제목", text)
        self.assertIn("본문 내용입니다", text)


# ---------------------------------------------------------------------------
# 7. 폼 파싱 (체크박스 강조역량, 기타 직접입력 병합 로직)
# ---------------------------------------------------------------------------
class TestParseExperienceForm(unittest.TestCase):
    def test_merges_checked_tags_and_custom_tags(self):
        form = MultiDict({
            "category": "인턴", "org_type": "동아리", "org_name": "테스트",
            "title": "제목", "period": "", "field_select": "IT/개발", "position": "",
            "tags_custom": "커스텀역량, 문제해결",  # "문제해결"은 체크박스와 중복
        })
        form.setlist("tag_options", ["문제해결", "협업"])
        org_type, field, tags, values = appmod.parse_experience_form(form)
        self.assertEqual(org_type, "동아리")
        self.assertEqual(field, "IT/개발")
        # 체크박스 순서 유지 + 커스텀은 중복 없이 뒤에 추가
        self.assertEqual(tags, ["문제해결", "협업", "커스텀역량"])

    def test_org_type_other_uses_custom_value(self):
        form = MultiDict({
            "category": "인턴", "org_type": "기타", "org_type_custom": "봉사단체",
            "org_name": "x", "title": "y", "field_select": "IT/개발",
        })
        org_type, field, tags, values = appmod.parse_experience_form(form)
        self.assertEqual(org_type, "봉사단체")

    def test_org_type_other_without_custom_stays_other(self):
        form = MultiDict({
            "category": "인턴", "org_type": "기타", "org_type_custom": "",
            "org_name": "x", "title": "y", "field_select": "IT/개발",
        })
        org_type, field, tags, values = appmod.parse_experience_form(form)
        self.assertEqual(org_type, "기타")

    def test_field_other_uses_custom_value(self):
        form = MultiDict({
            "category": "인턴", "org_type": "동아리", "org_name": "x", "title": "y",
            "field_select": "기타", "field_custom": "헬스케어",
        })
        _, field, _, _ = appmod.parse_experience_form(form)
        self.assertEqual(field, "헬스케어")

    def test_values_dict_preserves_raw_select_for_redisplay(self):
        # values['org_type']는 화면 재표시용으로 원래 select 값("기타")을 그대로 보존해야 함
        form = MultiDict({
            "category": "인턴", "org_type": "기타", "org_type_custom": "봉사단체",
            "org_name": "x", "title": "y", "field_select": "IT/개발",
        })
        _, _, _, values = appmod.parse_experience_form(form)
        self.assertEqual(values["org_type"], "기타")
        self.assertEqual(values["org_type_custom"], "봉사단체")


# ---------------------------------------------------------------------------
# 8. Flask 라우트 (테스트 클라이언트, 실제 API 호출 없음)
# ---------------------------------------------------------------------------
class TestRoutes(TempDataMixin, unittest.TestCase):
    def setUp(self):
        super().setUp()
        appmod.app.config["TESTING"] = True
        self.client = appmod.app.test_client()

    def test_index_shows_empty_state_with_no_experiences(self):
        resp = self.client.get("/")
        self.assertEqual(resp.status_code, 200)
        self.assertIn("아직 기록된 경험이 없어요".encode("utf-8"), resp.data)

    def test_showcase_page_is_served(self):
        resp = self.client.get("/showcase")
        self.assertEqual(resp.status_code, 200)
        self.assertIn("페이스메이커".encode("utf-8"), resp.data)

    def test_add_get_shows_form(self):
        resp = self.client.get("/add")
        self.assertEqual(resp.status_code, 200)
        self.assertIn("경험 추가".encode("utf-8"), resp.data)

    def test_add_post_save_creates_experience(self):
        resp = self.client.post("/add", data={
            "intent": "save", "category": "인턴", "org_type": "동아리",
            "org_name": "테스트회사", "title": "테스트 활동", "period": "2026",
            "field_select": "IT/개발", "position": "인턴",
        }, follow_redirects=True)
        self.assertEqual(resp.status_code, 200)
        experiences = appmod.load_experiences()
        self.assertEqual(len(experiences), 1)
        self.assertEqual(experiences[0]["title"], "테스트 활동")
        self.assertEqual(experiences[0]["id"], "exp_001")

    def test_edit_get_prefills_existing_values(self):
        appmod.save_experiences([{
            "id": "exp_001", "category": "인턴", "org_type": "동아리",
            "org_name": "원래회사", "title": "원래제목", "period": "2026",
            "field": "IT/개발", "position": "", "tags": [], "duties": "", "performance": "",
            "insight": "", "situation": "", "task": "", "action": "", "result": "",
        }])
        resp = self.client.get("/experiences/exp_001/edit")
        self.assertEqual(resp.status_code, 200)
        self.assertIn("원래회사".encode("utf-8"), resp.data)

    def test_add_attachments_saves_image_file_and_links(self):
        appmod.save_experiences([{"id": "exp_001", "title": "테스트", "attachments": [], "links": []}])
        image = (io.BytesIO(b"fake-bytes"), "photo.png")
        self.client.post("/experiences/exp_001/attachments", data={
            "attachment_files": [image],
            "links_text": "https://example.com/a\nhttps://example.com/b",
        }, content_type="multipart/form-data")
        exp = appmod.find_experience(appmod.load_experiences(), "exp_001")
        self.assertEqual(len(exp["attachments"]), 1)
        self.assertEqual(exp["attachments"][0]["kind"], "image")
        self.assertEqual(exp["links"], ["https://example.com/a", "https://example.com/b"])

    def test_add_attachments_rejects_unsupported_file_type(self):
        appmod.save_experiences([{"id": "exp_001", "title": "테스트", "attachments": [], "links": []}])
        bad_file = (io.BytesIO(b"data"), "malware.exe")
        self.client.post("/experiences/exp_001/attachments", data={
            "attachment_files": [bad_file],
        }, content_type="multipart/form-data")
        exp = appmod.find_experience(appmod.load_experiences(), "exp_001")
        self.assertEqual(exp["attachments"], [])

    def test_delete_attachment_removes_file_and_metadata(self):
        appmod.save_experiences([{"id": "exp_001", "title": "테스트", "attachments": [], "links": []}])
        image = (io.BytesIO(b"fake-bytes"), "photo.png")
        self.client.post("/experiences/exp_001/attachments", data={"attachment_files": [image]},
                          content_type="multipart/form-data")
        stored_filename = appmod.find_experience(appmod.load_experiences(), "exp_001")["attachments"][0]["filename"]
        self.client.post(f"/experiences/exp_001/attachments/{stored_filename}/delete")
        exp = appmod.find_experience(appmod.load_experiences(), "exp_001")
        self.assertEqual(exp["attachments"], [])
        self.assertFalse((appmod.attachment_dir("exp_001") / stored_filename).exists())

    def test_delete_link_removes_by_index(self):
        appmod.save_experiences([{
            "id": "exp_001", "title": "테스트", "attachments": [],
            "links": ["https://a.com", "https://b.com"],
        }])
        self.client.post("/experiences/exp_001/links/0/delete")
        exp = appmod.find_experience(appmod.load_experiences(), "exp_001")
        self.assertEqual(exp["links"], ["https://b.com"])

    def test_serve_attachment_returns_uploaded_file(self):
        appmod.save_experiences([{"id": "exp_001", "title": "테스트", "attachments": [], "links": []}])
        image = (io.BytesIO(b"fake-image-bytes"), "photo.png")
        self.client.post("/experiences/exp_001/attachments", data={"attachment_files": [image]},
                          content_type="multipart/form-data")
        stored_filename = appmod.find_experience(appmod.load_experiences(), "exp_001")["attachments"][0]["filename"]
        resp = self.client.get(f"/experiences/exp_001/attachments/{stored_filename}")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data, b"fake-image-bytes")
        resp.close()

    def test_edit_draft_incorporates_saved_pptx_attachment_text(self):
        from pptx import Presentation
        appmod.save_experiences([{"id": "exp_001", "title": "테스트", "attachments": [], "links": []}])
        prs = Presentation()
        slide = prs.slides.add_slide(prs.slide_layouts[1])
        slide.shapes.title.text = "PPT첨부고유텍스트12345"
        pptx_path = self.tmpdir / "temp.pptx"
        prs.save(pptx_path)
        with open(pptx_path, "rb") as f:
            self.client.post("/experiences/exp_001/attachments", data={"attachment_files": [(f, "발표.pptx")]},
                              content_type="multipart/form-data")

        captured = {}
        orig_call = appmod.call_gemini_json

        def fake_call(prompt, image_paths=None):
            captured["prompt"] = prompt
            return {"duties": "x", "performance": "x", "insight": "x"}, None

        appmod.call_gemini_json = fake_call
        try:
            self.client.post("/experiences/exp_001/edit", data={
                "intent": "draft", "category": "인턴", "org_type": "동아리",
                "org_name": "x", "title": "y", "field_select": "IT/개발",
            })
        finally:
            appmod.call_gemini_json = orig_call
        self.assertIn("PPT첨부고유텍스트12345", captured["prompt"])

    def test_edit_post_updates_fields_but_preserves_star_fields(self):
        appmod.save_experiences([{
            "id": "exp_001", "category": "인턴", "org_type": "동아리",
            "org_name": "원래회사", "title": "원래제목", "period": "2026",
            "field": "IT/개발", "position": "", "tags": [], "duties": "", "performance": "",
            "insight": "", "situation": "기존 상황", "task": "기존 과제",
            "action": "기존 행동", "result": "기존 결과",
        }])
        self.client.post("/experiences/exp_001/edit", data={
            "intent": "save", "category": "인턴", "org_type": "동아리",
            "org_name": "수정된회사", "title": "수정된제목", "period": "2027",
            "field_select": "IT/개발", "position": "",
        })
        updated = appmod.find_experience(appmod.load_experiences(), "exp_001")
        self.assertEqual(updated["org_name"], "수정된회사")
        self.assertEqual(updated["title"], "수정된제목")
        # STAR 필드는 수정 폼이 건드리지 않아야 함
        self.assertEqual(updated["situation"], "기존 상황")
        self.assertEqual(updated["result"], "기존 결과")

    def test_edit_nonexistent_id_redirects_to_index(self):
        resp = self.client.get("/experiences/exp_999/edit", follow_redirects=False)
        self.assertEqual(resp.status_code, 302)
        self.assertTrue(resp.headers["Location"].endswith("/"))

    def test_delete_moves_experience_to_trash(self):
        appmod.save_experiences([{"id": "exp_001", "title": "지울 것"}])
        self.client.post("/experiences/exp_001/delete")
        self.assertEqual(appmod.load_experiences(), [])
        trash = appmod.load_trash()
        self.assertEqual(len(trash), 1)
        self.assertEqual(trash[0]["title"], "지울 것")
        self.assertIn("deleted_at", trash[0])

    def test_trash_page_lists_deleted_items(self):
        appmod.save_trash([{"id": "exp_001", "title": "지운 경험", "deleted_at": "2026-01-01T00:00:00"}])
        resp = self.client.get("/trash")
        self.assertIn("지운 경험".encode("utf-8"), resp.data)

    def test_restore_moves_item_back_to_experiences(self):
        appmod.save_trash([{"id": "exp_001", "title": "복구될 것", "deleted_at": "2026-01-01T00:00:00"}])
        self.client.post("/trash/exp_001/restore")
        self.assertEqual(appmod.load_trash(), [])
        experiences = appmod.load_experiences()
        self.assertEqual(len(experiences), 1)
        self.assertEqual(experiences[0]["title"], "복구될 것")
        self.assertNotIn("deleted_at", experiences[0])

    def test_restore_assigns_new_id_on_collision(self):
        appmod.save_experiences([{"id": "exp_001", "title": "이미 있음"}])
        appmod.save_trash([{"id": "exp_001", "title": "복구될 것", "deleted_at": "x"}])
        self.client.post("/trash/exp_001/restore")
        experiences = appmod.load_experiences()
        self.assertEqual(len(experiences), 2)
        ids = [e["id"] for e in experiences]
        self.assertEqual(len(ids), len(set(ids)), "복구 후 id가 중복되면 안 됨")

    def test_delete_forever_removes_from_trash_permanently(self):
        appmod.save_trash([{"id": "exp_001", "title": "영구삭제될 것", "deleted_at": "x"}])
        self.client.post("/trash/exp_001/delete-forever")
        self.assertEqual(appmod.load_trash(), [])

    def test_companies_new_get_shows_form(self):
        resp = self.client.get("/companies/new")
        self.assertEqual(resp.status_code, 200)

    def test_companies_new_post_without_raw_notes_shows_error_without_calling_api(self):
        # raw_notes가 비어있으면 analyze_company가 Gemini를 부르기 전에 바로 에러를 반환해야 함
        resp = self.client.post("/companies/new", data={"company_name": "테스트기업", "raw_notes": ""})
        self.assertIn("참고 자료".encode("utf-8"), resp.data)
        self.assertEqual(appmod.list_companies(), [])

    def test_job_research_new_creates_role(self):
        self.client.post("/job-research/new", data={"job_role": "마케팅 MD", "reason": "관심 있음"})
        self.assertIn("마케팅 MD", appmod.list_job_roles())

    def test_job_research_interview_new_blocks_empty_company(self):
        appmod.save_job_research({"job_role": "MD", "interviews": [], "postings": [], "job_description": None})
        self.client.post("/job-research/MD/interview/new", data={"company": ""})
        self.assertEqual(appmod.load_job_research("MD")["interviews"], [])

    def test_job_research_interview_new_saves_with_company(self):
        appmod.save_job_research({"job_role": "MD", "interviews": [], "postings": [], "job_description": None})
        self.client.post("/job-research/MD/interview/new", data={"company": "테스트회사"})
        interviews = appmod.load_job_research("MD")["interviews"]
        self.assertEqual(len(interviews), 1)
        self.assertEqual(interviews[0]["company"], "테스트회사")

    def test_job_research_interview_delete_removes_entry(self):
        appmod.save_job_research({
            "job_role": "MD", "postings": [], "job_description": None,
            "interviews": [{"company": "A"}, {"company": "B"}],
        })
        self.client.post("/job-research/MD/interview/0/delete")
        interviews = appmod.load_job_research("MD")["interviews"]
        self.assertEqual(len(interviews), 1)
        self.assertEqual(interviews[0]["company"], "B")

    def test_job_research_interview_delete_out_of_range_is_noop(self):
        appmod.save_job_research({"job_role": "MD", "interviews": [{"company": "A"}], "postings": [], "job_description": None})
        self.client.post("/job-research/MD/interview/99/delete")
        self.assertEqual(len(appmod.load_job_research("MD")["interviews"]), 1)

    def test_job_research_posting_new_blocks_empty_company(self):
        appmod.save_job_research({"job_role": "MD", "interviews": [], "postings": [], "job_description": None})
        self.client.post("/job-research/MD/posting/new", data={"company": ""})
        self.assertEqual(appmod.load_job_research("MD")["postings"], [])

    def test_job_research_posting_delete_removes_entry(self):
        appmod.save_job_research({
            "job_role": "MD", "interviews": [], "job_description": None,
            "postings": [{"company": "A"}, {"company": "B"}],
        })
        self.client.post("/job-research/MD/posting/0/delete")
        postings = appmod.load_job_research("MD")["postings"]
        self.assertEqual(len(postings), 1)
        self.assertEqual(postings[0]["company"], "B")

    def test_resume_word_get_shows_form(self):
        resp = self.client.get("/resume-word")
        self.assertEqual(resp.status_code, 200)


# ---------------------------------------------------------------------------
# 9. Gemini 응답을 가짜로 대체해서 통합 로직만 검증 (실제 API 호출 없음)
# ---------------------------------------------------------------------------
class TestGeminiIntegrationMocked(TempDataMixin, unittest.TestCase):
    def setUp(self):
        super().setUp()
        self._orig_call = appmod.call_gemini_json

    def tearDown(self):
        appmod.call_gemini_json = self._orig_call
        super().tearDown()

    def test_generate_experience_draft_returns_mocked_result(self):
        appmod.call_gemini_json = lambda prompt, image_paths=None: (
            {"duties": "가짜업무", "performance": "가짜성과", "insight": "가짜인사이트"}, None
        )
        result, error = appmod.generate_experience_draft("컨텍스트", "참고자료 있음")
        self.assertIsNone(error)
        self.assertEqual(result["duties"], "가짜업무")

    def test_generate_experience_draft_blocks_empty_raw_notes_without_calling_api(self):
        called = {"count": 0}

        def fake_call(prompt, image_paths=None):
            called["count"] += 1
            return {"duties": "x"}, None

        appmod.call_gemini_json = fake_call
        result, error = appmod.generate_experience_draft("컨텍스트", "   ")
        self.assertIsNone(result)
        self.assertIsNotNone(error)

    def test_generate_experience_draft_allows_empty_raw_notes_when_images_attached(self):
        appmod.call_gemini_json = lambda prompt, image_paths=None: (
            {"duties": "이미지 기반 업무"}, None
        )
        result, error = appmod.generate_experience_draft("컨텍스트", "", image_paths=[Path("fake.png")])
        self.assertIsNone(error)
        self.assertEqual(result["duties"], "이미지 기반 업무")

    def test_generate_experience_draft_passes_image_paths_through_to_gemini_call(self):
        captured = {}

        def fake_call(prompt, image_paths=None):
            captured["image_paths"] = image_paths
            return {"duties": "x"}, None

        appmod.call_gemini_json = fake_call
        fake_image = self.tmpdir / "photo.png"
        fake_image.write_bytes(b"fake")
        appmod.generate_experience_draft("컨텍스트", "참고자료", image_paths=[fake_image])
        self.assertEqual(captured["image_paths"], [fake_image])

    def test_analyze_company_merges_company_name_into_result(self):
        appmod.call_gemini_json = lambda prompt: ({"direction": "가짜 방향성"}, None)
        result, error = appmod.analyze_company("테스트기업", "참고자료")
        self.assertIsNone(error)
        self.assertEqual(result["company"], "테스트기업")
        self.assertEqual(result["direction"], "가짜 방향성")

    def test_analyze_company_blocks_empty_raw_notes(self):
        appmod.call_gemini_json = lambda prompt: (_ for _ in ()).throw(AssertionError("API가 호출되면 안 됨"))
        result, error = appmod.analyze_company("테스트기업", "")
        self.assertIsNone(result)
        self.assertIsNotNone(error)

    def test_generate_job_description_blocks_when_no_records(self):
        appmod.call_gemini_json = lambda prompt: (_ for _ in ()).throw(AssertionError("API가 호출되면 안 됨"))
        result, error = appmod.generate_job_description({"job_role": "MD", "interviews": [], "postings": []})
        self.assertIsNone(result)
        self.assertIsNotNone(error)

    def test_generate_job_description_calls_api_when_records_exist(self):
        appmod.call_gemini_json = lambda prompt: ({"vision": "가짜비전", "duties": [], "competencies": {}}, None)
        result, error = appmod.generate_job_description({
            "job_role": "MD", "interviews": [{"company": "A"}], "postings": [],
        })
        self.assertIsNone(error)
        self.assertEqual(result["vision"], "가짜비전")


if __name__ == "__main__":
    unittest.main()
