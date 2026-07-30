# 디자인 시스템 — 페이스메이커

> 소개 페이지(`intro.html`)에만 적용되어 있던 팔레트를 실제 앱(`static/style.css`, `templates/*.html`)의 공식 디자인 시스템으로 승격시킨 문서입니다. Phase A에서 이 문서의 토큰을 실제 CSS에 반영합니다.

## 1. 색상 토큰

`intro.html`에서 이미 검증된 크림/오렌지/잉크 팔레트를 그대로 가져온다.

| 토큰 | 값 | 용도 |
|---|---|---|
| `--cream` | `#F3F0EE` | 페이지 배경 |
| `--lifted` | `#FCFBFA` | 카드 등 배경보다 한 톤 밝은 표면 |
| `--white` | `#FFFFFF` | 카드/입력창 배경 |
| `--ink` | `#141413` | 기본 텍스트, 제목 |
| `--charcoal` | `#262627` | 보조 텍스트 (진함) |
| `--slate` | `#696969` | 보조 텍스트 (연함), placeholder |
| `--orange` | `#CF4500` | 기본 강조색 — 버튼, 링크, 포인트 |
| `--light-orange` | `#F37338` | 강조색의 밝은 변형 — hover, 보조 강조 |
| `--ghost` | `#E8E2DA` | 테두리, 구분선 |
| `--dust` | `#D1CDC7` | 비활성/약한 테두리 |

기존 `style.css`의 파란색 계열(`#2f6feb` 등)은 위 `--orange`/`--light-orange`로 전량 교체한다. 상태색(성공/경고/에러)은 기존 값을 유지하되 톤만 팔레트에 맞춰 조정한다.

| 상태 | 값 | 용도 |
|---|---|---|
| 에러/경고 | `#c0392b` (배경 `#fdecea`) | `.ai-error`, 삭제 확인 상태 |
| 부족 안내 | `#b8860b` | "5건 이상 채워두는 걸 추천해요" 같은 은은한 경고 |

## 2. 타이포그래피

- 폰트: `'Apple SD Gothic Neo', 'Malgun Gothic', 'Noto Sans KR', sans-serif` (intro.html과 동일 — 시스템 폰트만 사용해 외부 폰트 로딩 없이 어디서든 동일하게 보인다)
- 제목(`h1`): 22px, 굵게
- 소제목(`h2`, `.category`): 16~18px
- 본문: 14~15px
- 보조 텍스트(안내문, placeholder): 12~13px, `--slate`

## 3. 레이아웃

- 본문 최대 너비: 720px, 중앙 정렬 (기존 유지 — 폼 중심 UI에 적합)
- 여백: 카드 내부 16px, 카드 사이 14px, 섹션 구분(`hr.section-divider`) 위아래 28px/16px
- 모바일 대응: `<meta name="viewport">` 필수(2026-07-30 수정 완료), 버튼이 여러 개 나란히 오는 곳은 `flex-wrap: wrap` 필수

## 4. 컴포넌트

| 컴포넌트 | 현재 클래스 | 새 스타일 규칙 |
|---|---|---|
| 기본 버튼 | `.button`, `form button` | 배경 `--orange`, 텍스트 `--white`, hover 시 `--light-orange`, radius 6px |
| 보조 버튼 | `.button-secondary` | 배경 `--white`, 테두리 `--orange`, 텍스트 `--orange` |
| 카드 | `.card` | 배경 `--white`, 테두리 `--ghost`, radius 8px |
| 카테고리 배지 | `.card .category` | 배경 `--ghost`, 텍스트 `--orange` |
| 태그/체크박스 필 | `.tags span`, `.checkbox-pill` | 배경 `--cream`, 테두리 `--dust` |
| 입력창 | `input, select, textarea` | 테두리 `--ghost`, focus 시 `--orange` |
| 상단바 | `.top-bar` | 버튼 그룹은 `flex-wrap: wrap` |
| 안내 상자 | `.empty` | 점선 테두리 `--dust`, 텍스트 `--slate` |

## 5. 원칙

- **외부 리소스 없음**: 폰트·아이콘 모두 시스템 기본값만 사용 (로컬 실행 도구이므로 오프라인에서도 동일하게 보여야 한다)
- **기능 우선, 장식 최소화**: 이 도구는 취준 과정의 실용 도구이므로, 색은 강조와 상태 구분에만 쓰고 화려한 장식은 넣지 않는다
- **일관성**: 소개 페이지와 실제 앱이 같은 톤을 쓰도록 해서, 소개 페이지를 보고 들어온 사용자가 실제 화면에서도 같은 제품이라고 느끼게 한다
