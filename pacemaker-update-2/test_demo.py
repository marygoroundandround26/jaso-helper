"""체험판(DEMO_MODE) 동작 테스트. 실행: py -m unittest test_demo -v"""
import importlib
import os
import tempfile
import unittest
from unittest import mock


class DemoModeTest(unittest.TestCase):
    def setUp(self):
        import app
        tmp = tempfile.mkdtemp(prefix="jaso_demo_")
        self.env = mock.patch.dict(os.environ, {"DEMO_MODE": "1", "DATA_ROOT": tmp, "GEMINI_API_KEY": ""})
        self.env.start()
        self.app = importlib.reload(app)

    def tearDown(self):
        self.env.stop()
        importlib.reload(self.app)

    def test_every_demo_page_opens(self):
        c = self.app.app.test_client()
        company, role = self.app.demo_data.COMPANY_NAME, self.app.demo_data.JOB_ROLE
        for url in ["/", "/companies", f"/companies/{company}", f"/companies/{company}/match",
                    f"/essays/{company}/1", "/job-research", f"/job-research/{role}", "/resume-word", "/trash"]:
            self.assertEqual(c.get(url).status_code, 200, url)
        essay = c.get(f"/essays/{company}/1").get_data(as_text=True)
        for heading in ["첨삭 결과", "수치화 제안", "시장 적합성 진단", "예상 면접질문"]:
            self.assertIn(heading, essay)

    def test_visitors_do_not_see_each_others_data(self):
        a, b = self.app.app.test_client(), self.app.app.test_client()
        a.get("/")
        b.get("/")
        a.post("/add", data={"category": "인턴", "title": "A만의 경험", "org_type": "근로"})
        self.assertIn("A만의 경험", a.get("/").get_data(as_text=True))
        self.assertNotIn("A만의 경험", b.get("/").get_data(as_text=True))

    def test_bad_cookie_is_replaced(self):
        c = self.app.app.test_client()
        c.set_cookie("pm_visitor", "../../etc")
        response = c.get("/")
        self.assertEqual(response.status_code, 200)
        self.assertRegex(response.headers["Set-Cookie"], r"pm_visitor=[0-9a-f]{32}")

    def test_resume_download_contains_only_draft(self):
        import io
        from docx import Document
        c = self.app.app.test_client()
        response = c.post("/resume-word", data={"name": "홍길동", "essay_choice": f"{self.app.demo_data.COMPANY_NAME}|1"})
        text = "\n".join(p.text for p in Document(io.BytesIO(response.data)).paragraphs)
        self.assertIn("주당 3시간 걸리던", text)
        self.assertNotIn("첨삭 결과", text)

    def test_essay_text_is_escaped(self):
        html = str(self.app.essay_html("## 3. 초안\n<script>x</script> **굵게**"))
        self.assertNotIn("<script>", html)
        self.assertIn("<strong>굵게</strong>", html)
