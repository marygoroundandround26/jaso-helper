"""마감 페이스·글자수·기업명 검사 테스트. 실행: py -m unittest test_features -v"""
import re
import unittest
from datetime import date, timedelta

import app as appmod
import pacing
from test_app import TempDataMixin


def application(days, questions=2, per=500):
    today = date(2026, 12, 24)
    return {"id": "a", "company": "가나", "deadline": (today + timedelta(days=days)).isoformat(),
            "questions": questions, "chars_per_question": per}, today


class TestPacing(unittest.TestCase):
    def test_count_treats_crlf_as_one_and_hangul_as_two_bytes(self):
        self.assertEqual(pacing.count_chars("가 a\r\n나"), {"with_spaces": 5, "no_spaces": 3, "bytes": 7})

    def test_set_draft_keeps_other_sections(self):
        content = "# 문항\n질문\n\n## 3. 자소서 초안\n처음\n\n## 6. 첨삭 결과\n좋아요\n"
        updated = pacing.set_draft(content, "고친 글\r\n## 제목처럼 쓴 줄")
        self.assertEqual(pacing.get_draft(updated), "고친 글\n ## 제목처럼 쓴 줄")
        self.assertIn("## 6. 첨삭 결과\n좋아요", updated)
        self.assertNotIn("처음", updated)
        self.assertIn("첨삭 결과", pacing.remove_draft(updated))
        self.assertNotIn("고친 글", pacing.remove_draft(updated))

    def test_char_limit_is_read_only_from_the_question_part(self):
        content = "# 문항\n질문\n\n## 3. 자소서 초안\n(글자수 제한: 10)\n"
        self.assertIsNone(pacing.get_char_limit(content))
        content = pacing.set_char_limit(content, 800)
        self.assertEqual(pacing.get_char_limit(content), 800)
        self.assertEqual(pacing.get_draft(content), "(글자수 제한: 10)")
        self.assertIsNone(pacing.get_char_limit(pacing.set_char_limit(content, None)))

    def test_finds_other_company_name_with_spacing_difference(self):
        hits = pacing.find_other_companies("CJ 제일제당에서 일하고 싶습니다.", "오뚜기", ["CJ제일제당", "오뚜기"])
        self.assertEqual([h["name"] for h in hits], ["CJ제일제당"])

    def test_ignores_names_inside_current_company_or_other_words(self):
        self.assertEqual(pacing.find_other_companies("삼성SDS에 지원합니다. risk", "삼성SDS", ["삼성", "SK"]), [])
        hits = pacing.find_other_companies("(주)삼성전자 지원", "삼성", ["삼성전자"])
        self.assertEqual(len(hits), 1)

    def test_pace_splits_remaining_until_the_day_before(self):
        app_, today = application(5)
        p = pacing.pace(app_, [320], today)
        self.assertEqual((p["label"], p["written"], p["remaining"], p["per_day"]), ("D-5", 320, 680, 136))

    def test_pace_caps_each_question_and_handles_edges(self):
        app_, today = application(0)
        self.assertEqual(pacing.pace(app_, [900], today)["per_day"], 500)
        self.assertEqual(pacing.pace(app_, [900, 900, 900], today)["state"], "done")
        app_, today = application(-1)
        self.assertEqual(pacing.pace(app_, [], today)["label"], "D+1")


class TestFeatureRoutes(TempDataMixin, unittest.TestCase):
    def setUp(self):
        super().setUp()
        self.client = appmod.app.test_client()
        self.deadline = (pacing.today_kst() + timedelta(days=4)).isoformat()

    def add(self, company, **extra):
        data = {"company": company, "deadline": self.deadline, "questions": "1", "chars_per_question": "400"}
        return self.client.post("/applications", data={**data, **extra})

    def write(self, company, text, limit="400"):
        self.client.post(f"/companies/{company}/essay/manual", data={
            "manual_question_text": "지원 동기", "manual_draft_text": text, "manual_char_limit": limit})

    def test_add_write_and_see_todays_amount_without_ai(self):
        self.assertEqual(self.add("와일리").status_code, 302)
        self.write("와일리", "가" * 100)
        page = self.client.get("/applications").get_data(as_text=True)
        self.assertIn("D-4", page)
        self.assertIn("100 / 400자", page)
        self.assertIn("오늘 분량을 다 썼어요. 오늘 100자를 썼어요.", page)
        self.assertIn("아직 기업 분석을 하지 않았어요", self.client.get("/companies/와일리").get_data(as_text=True))

    def test_todays_target_stays_fixed_while_writing(self):
        self.add("와일리")
        self.write("와일리", "가" * 30)
        page = self.client.get("/applications").get_data(as_text=True)
        self.assertIn("오늘 100자 중 30자를 썼어요. 70자 남았어요.", page)
        self.add("와일리", deadline=self.deadline)
        self.assertIn("오늘 100자 중 30자", self.client.get("/applications").get_data(as_text=True))
        result = self.client.post("/essays/와일리/1/draft", json={"draft": "가" * 10, "first": True}).get_json()
        self.assertEqual(result["pace_message"], "오늘 100자 중 10자를 썼어요. 90자 남았어요.")

    def test_new_day_starts_from_what_is_already_written(self):
        self.add("와일리")
        self.write("와일리", "가" * 100)
        saved = appmod.load_applications()
        saved[0]["day"] = "2000-01-01"
        appmod.save_applications(saved)
        page = self.client.get("/applications").get_data(as_text=True)
        self.assertIn("오늘 75자를 쓰면 돼요", page)

    def test_adding_again_replaces_and_delete_removes(self):
        self.add("와일리")
        self.add("와일리", questions="3")
        saved = appmod.load_applications()
        self.assertEqual([a["questions"] for a in saved], [3])
        self.client.post(f"/applications/{saved[0]['id']}/delete")
        self.assertEqual(appmod.load_applications(), [])

    def test_bad_input_is_rejected(self):
        for bad in [{"deadline": "내일"}, {"questions": "0"}, {"chars_per_question": "abc"}]:
            self.assertEqual(self.add("와일리", **bad).status_code, 200, bad)
        self.assertEqual(self.add("..").status_code, 200)
        self.assertEqual(appmod.load_applications(), [])

    def test_autosave_updates_draft_and_warns(self):
        self.add("와일리")
        self.add("오뚜기")
        self.write("와일리", "처음 글")
        url = "/essays/와일리/1/draft"
        result = self.client.post(url, json={"draft": "오뚜기에서 일하고 싶습니다", "limit": "600", "first": True}).get_json()
        self.assertTrue(result["changed"])
        self.assertEqual(result["warnings"][0]["name"], "오뚜기")
        self.client.post(url, json={"draft": "와일리에서 일하고 싶습니다", "first": False})
        content = appmod.load_essay("와일리", 1)
        self.assertEqual(pacing.get_draft(content), "와일리에서 일하고 싶습니다")
        self.assertEqual(pacing.get_char_limit(content), 600)
        backup = (appmod.ESSAYS_DIR / "와일리_1_v이전.md").read_text(encoding="utf-8")
        self.assertIn("처음 글", backup)

    def test_autosave_rejects_missing_essay_and_non_json(self):
        self.assertEqual(self.client.post("/essays/없음/1/draft", json={"draft": "x"}).status_code, 404)
        self.add("와일리")
        self.write("와일리", "글")
        self.assertEqual(self.client.post("/essays/와일리/1/draft", data={"draft": "x"}).status_code, 400)

    def test_essay_page_escapes_draft(self):
        self.add("와일리")
        self.write("와일리", "</textarea><script>x</script>")
        page = self.client.get("/essays/와일리/1").get_data(as_text=True)
        self.assertNotIn("<script>x", page)


if __name__ == "__main__":
    unittest.main()
