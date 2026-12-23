"""체험판(배포 환경)에 채워 넣는 가상의 예시 데이터.

AI를 호출한 결과가 아니라, 각 단계의 화면을 보여주려고 미리 작성한 내용이다.
실제 사용자 데이터는 쓰지 않는다. 경험에 없는 수치는 넣지 않고 [ ] 빈칸으로 남긴다.
"""

COMPANY_NAME = "체험용 테크기업"
JOB_ROLE = "체험용 서비스 기획"
OTHER_COMPANY_NAME = "체험용 유통회사"

# 마감일은 방문한 날을 기준으로 계산해 항상 다가오는 일정으로 보이게 한다.
APPLICATIONS = [
    {"id": "demo0001", "company": COMPANY_NAME, "in_days": 5, "questions": 2, "chars_per_question": 500},
    {"id": "demo0002", "company": OTHER_COMPANY_NAME, "in_days": 12, "questions": 3, "chars_per_question": 700},
]
QUESTION = "지원 동기와 직무 관련 경험을 서술하시오."

SAMPLE_NOTE = "> 체험용 예시예요. AI가 만든 결과가 아니라, 화면 구성을 보여주려고 미리 작성한 내용입니다."

EXPERIENCES = [
    {
        "id": "exp_001", "category": "인턴", "org_type": "근로", "org_name": "체험용 물류 스타트업",
        "title": "재고 데이터 정리 및 리포트 자동화", "period": "2025.06 ~ 2025.08",
        "field": "생산/제조", "position": "인턴", "tags": ["문제해결", "꼼꼼함"],
        "duties": "매주 수기로 작성하던 재고 현황표를 스프레드시트 함수로 자동 집계되도록 정리했습니다.",
        "performance": "리포트 작성 시간을 주당 3시간에서 30분으로 줄였습니다.",
        "insight": "반복 작업을 표준화하면 실수도 줄고 시간도 절약된다는 걸 배웠습니다.",
        "situation": "매주 재고 현황표를 손으로 다시 만들고 있었습니다.",
        "task": "반복해서 드는 작성 시간을 줄여야 했습니다.",
        "action": "표의 항목을 정리하고 스프레드시트 함수로 자동 집계되도록 바꿨습니다.",
        "result": "주당 리포트 작성 시간이 3시간에서 30분으로 줄었습니다.",
        "attachments": [], "links": [],
    },
    {
        "id": "exp_002", "category": "대내(교내)활동", "org_type": "동아리", "org_name": "체험용 홍보 동아리",
        "title": "신입 부원 모집 캠페인 기획", "period": "2025.03 ~ 2025.04",
        "field": "마케팅/홍보", "position": "홍보부장", "tags": ["기획력", "협업"],
        "duties": "SNS 콘텐츠 캘린더를 만들고 부원 5명과 역할을 나눠 카드뉴스를 제작했습니다.",
        "performance": "지난해 대비 지원자 수가 40% 늘었습니다.",
        "insight": "명확한 역할 분담이 협업 속도를 크게 높인다는 걸 체감했습니다.",
        "situation": "", "task": "", "action": "", "result": "",
        "attachments": [], "links": [],
    },
]

COMPANY = {
    "company": COMPANY_NAME,
    "direction": "[가상 예시] 중소 제조·물류 업체의 재고 관리를 자동화하는 서비스를 만드는 회사입니다.",
    "recent_issues": "[가상 예시] 스프레드시트를 쓰던 고객사가 서비스로 옮겨 오는 과정을 돕는 일이 과제입니다.",
    "global_market": "정보 없음 (참고 자료에 없는 항목은 지어내지 않고 이렇게 표시해요)",
    "analysis_report": "[가상 예시] 현장의 반복 업무를 겪어 본 경험이 지원자의 강점이 될 수 있습니다.",
    "sources": ["미리 작성한 체험용 예시 (실제 기업·AI 생성 결과 아님)"],
    "required_skills": ["데이터 정리", "스프레드시트 활용", "고객 문제 파악", "협업"],
    "preferred_skills": ["업무 자동화 경험", "물류·재고 업무 이해"],
    "ncs_competencies": [
        "문제해결능력 (일반 직무 지식 기반)",
        "정보능력 (일반 직무 지식 기반)",
        "의사소통능력 (일반 직무 지식 기반)",
    ],
    "employee_sentiment": "정보 없음 (재직자 후기를 넣지 않은 예시)",
    "keyword_gap": {
        "keywords": [
            {"category": "직무", "keyword": "업무 자동화", "reason": "담당업무에 반복 작업 개선이 들어 있어요."},
            {"category": "직무", "keyword": "데이터 정리", "reason": "고객사의 재고 데이터를 다루는 일이에요."},
            {"category": "태도", "keyword": "고객 문제 파악", "reason": "기획 직무는 사용자의 불편에서 출발해요."},
        ],
        "resume_match": [
            {"keyword": "업무 자동화", "status": "있음", "description": "재고 현황표 자동 집계 경험이 직접 맞아요."},
            {"keyword": "데이터 정리", "status": "있음", "description": "표의 항목을 정리한 경험이 있어요."},
            {"keyword": "고객 문제 파악", "status": "약함", "description": "누구의 어떤 불편을 풀었는지가 드러나지 않아요."},
        ],
        "summary": {
            "weaknesses": ["사용자 관점 서술"],
            "fixable_by_wording": ["현황표를 누가 쓰는지 덧붙이기"],
            "need_more_experience": ["외부 고객 응대 경험"],
        },
    },
    "resume_rewrite": {
        "rewrites": [
            {
                "before": "재고 현황표를 정리하는 업무를 했습니다.",
                "after": "수기 재고 현황표를 함수 기반 자동 집계로 바꿔 주당 리포트 작성 시간을 3시간에서 30분으로 줄였습니다.",
            },
            {
                "before": "동아리 홍보를 담당했습니다.",
                "after": "홍보부장으로 부원 5명과 역할을 나눠 카드뉴스를 제작했고, 지원자 수가 전년보다 40% 늘었습니다.",
            },
        ],
        "questions": ["재고 현황표의 품목은 몇 개였나요?", "모집 캠페인 동안 올린 콘텐츠는 몇 건이었나요?"],
    },
}

JOB_RESEARCH = {
    "job_role": JOB_ROLE,
    "reason": "[가상 예시] 반복 업무를 줄여 본 경험에서 관심이 생겼습니다.",
    "interviews": [
        {
            "company": COMPANY_NAME, "department": "서비스 기획팀", "source": "가상의 예시",
            "task_keywords": ["고객 인터뷰", "화면 설계", "우선순위 정리"],
            "competency_keywords": ["문제 정의", "의사소통"],
            "notes": "실제 인터뷰가 아닌 체험용 기록입니다.",
        }
    ],
    "postings": [
        {
            "company": COMPANY_NAME, "department": "서비스 기획팀",
            "responsibilities": "고객사의 반복 업무를 파악해 기능으로 정리",
            "requirements": "스프레드시트 활용, 문서 작성",
            "preferred": "업무 자동화 경험",
            "unknown_keywords": [], "required_documents": [], "essay_questions": [QUESTION],
        }
    ],
    "job_description": {
        "vision": "현장의 반복 작업을 줄여 고객이 중요한 일에 시간을 쓰게 한다.",
        "duties": [
            {"task": "고객 업무 파악", "subtasks": ["고객 인터뷰", "현재 작업 순서 정리"]},
            {"task": "기능 기획", "subtasks": ["우선순위 정하기", "화면 설계"]},
        ],
        "competencies": {
            "knowledge": ["재고 관리 흐름"],
            "skill": ["스프레드시트", "문서 작성"],
            "attitude": ["먼저 듣기", "작게 확인하기"],
        },
    },
}

DRAFT = """물류 스타트업에서 인턴으로 일할 때, 매주 재고 현황표를 손으로 다시 만들고 있었습니다. 같은 작업에 매번 시간이 들었습니다. 저는 표의 항목부터 정리한 뒤 스프레드시트 함수로 자동 집계되도록 바꿨고, 주당 3시간 걸리던 리포트 작성이 30분으로 줄었습니다.

이 경험으로 반복 작업을 표준화하면 실수도 줄고 시간도 아낄 수 있다는 것을 배웠습니다. 체험용 테크기업은 중소 업체의 재고 관리를 쉽게 만드는 일을 합니다. 수기 현황표를 직접 다뤄 본 사람으로서, 고객이 처음 서비스로 옮겨 올 때 막히는 지점을 먼저 찾아 기획에 반영하겠습니다."""

CRITIQUE = {
    "weak_points": [
        {
            "sentence": "같은 작업에 매번 시간이 들었습니다.",
            "problem": "누가 얼마나 불편했는지가 보이지 않아요.",
            "why": "문제의 크기를 읽는 사람이 가늠하기 어려워요.",
            "suggestion": "현황표를 받아 보던 사람과 그때의 불편을 한 문장 넣어보세요.",
        },
        {
            "sentence": "막히는 지점을 먼저 찾아 기획에 반영하겠습니다.",
            "problem": "어떻게 찾을지가 없어요.",
            "why": "다짐으로 끝나면 다른 지원자와 구분되지 않아요.",
            "suggestion": "'도입 첫 주 고객 질문을 모아 분류하겠다'처럼 첫 행동을 적어보세요.",
        },
    ],
    "overall": {
        "top3_issues": ["문제의 크기가 흐림", "기여 방법이 다짐에 머묾", "함께 일한 사람이 안 보임"],
        "first_to_fix": "마지막 문장에 첫 행동 넣기",
        "how_to_improve_odds": "현황표를 누가 썼는지 덧붙이기",
    },
}

QUANTIFY = {
    "opportunities": [
        {
            "sentence": "매주 재고 현황표를 손으로 다시 만들고 있었습니다.",
            "why_number_helps": "자동화한 대상의 규모가 보여요.",
            "number_type": "품목 수 또는 행 수",
            "question_to_user": "현황표에는 품목이 몇 개였나요?",
        }
    ],
    "one_line_summary": "리포트 작성 시간을 주당 3시간에서 30분으로 단축",
}

DIAGNOSIS = {
    "summary": "재고 리포트 자동화 경험으로 직무 적합성을 설명하는 지원자",
    "score": 70,
    "score_reason": "예시 점수. 자동화·데이터 정리는 드러나고 고객 파악은 약함",
    "weaknesses": [
        {"issue": "사용자 관점 부족", "why": "기획 직무는 사용자를 먼저 봐요", "how_to_fix": "현황표를 보던 사람의 불편 적기"}
    ],
    "risks": [{"severity": "중", "issue": "혼자 한 일로 읽힐 수 있음", "expected_question": "팀원과는 어떻게 맞췄나요?"}],
    "verdict": "보완 후 제출",
    "priority_actions": ["첫 행동 구체화", "협업 장면 추가"],
}

INTERVIEW = {
    "questions": [
        {
            "question": "자동 집계로 바꾸면서 가장 먼저 한 일은 무엇인가요?",
            "reason": "직접 한 일인지 확인하는 질문이에요.",
            "answer_script": "표의 항목부터 정리했습니다. [정리가 필요했던 이유를 실제 장면으로 넣기] 그 뒤 함수로 집계되도록 바꿔 작성 시간을 3시간에서 30분으로 줄였습니다.",
        },
        {
            "question": "3시간에서 30분이라는 수치는 어떻게 확인했나요?",
            "reason": "성과 수치의 근거를 묻는 질문이에요.",
            "answer_script": "[측정한 방법과 기간 넣기] 근거를 말하기 어렵다면 수치를 고치는 편이 좋아요.",
        },
    ],
    "needs_more_prep": "수치의 측정 근거와 함께 일한 사람과의 협업 과정",
}
