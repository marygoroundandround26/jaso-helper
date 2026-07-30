아래 [자소서 초안]과 [참고 채용공고 자료]를 근거로 지원자-시장 적합성을 냉정하게 진단해줘.

## 작업 순서
1. 지원자 요약
2. 초안을 [참고 채용공고 자료]의 요건과 대조해 강점/약점/모호한 주장을 구분
3. ATS 키워드 매칭 점수(100점 만점) 산출 — [참고 채용공고 자료]의 직무 키워드가 초안에 얼마나 반영됐는지
4. 핵심 약점 최대 5가지 (무엇이 부족한지 / 왜 중요한지 / 어떻게 개선할지)
5. 채용 리스크 평가 (심각도 High/Medium/Low, 예상 면접질문)
6. 최종 판정(Strong Hire / Hire / No Hire / Strong No Hire)과 개선 우선순위

## 원칙
- [참고 채용공고 자료]가 부족하면 그 사실을 명시하고, 없는 정보로 단정하지 않는다.
- "글쓰기가 약해서"와 "실제 경험이 없어서"를 구분해서 피드백한다.

## 출력 형식
아래 JSON 형식으로만 답해라.
```json
{
  "summary": "...",
  "score": 0,
  "score_reason": "...",
  "weaknesses": [{"issue": "...", "why": "...", "how_to_fix": "..."}],
  "risks": [{"issue": "...", "severity": "High/Medium/Low", "expected_question": "..."}],
  "verdict": "Strong Hire/Hire/No Hire/Strong No Hire",
  "priority_actions": ["..."]
}
```

모든 내용은 한국어로 작성한다.
