# 📈 Stockl 2nd Opus

> 미국(US) / 한국(KR) 주식 시장의 기술적 분석 대시보드  
> RSI · MACD · 볼린저밴드 · 이동평균 · 거래량 지표를 자동 계산하고, 종합 점수와 AI 요약 투자의견을 시각화합니다.

![Python](https://img.shields.io/badge/Python-3.11-blue?logo=python)
![FastAPI](https://img.shields.io/badge/FastAPI-0.11x-green?logo=fastapi)
![Vanilla JS](https://img.shields.io/badge/Frontend-Vanilla_JS-yellow?logo=javascript)
![SQLite](https://img.shields.io/badge/Database-SQLite-lightblue?logo=sqlite)
![Docker](https://img.shields.io/badge/Deploy-Docker-blue?logo=docker)

---

## 🖥️ 스크린샷

| 대시보드 | 종목 상세 드로어 |
|----------|------------------|
| 종목 목록 + 종합 점수 테이블 | 기술지표 + AI 분석 요약 + 분석 이력 |

---

## ✨ 주요 기능

- **📊 실시간 기술지표 계산**: RSI(14), MACD(12/26/9), 볼린저밴드(20일), MA(5/20/60), 거래량 비율
- **🏆 종합 점수 산출**: 지표별 가중 평균으로 0~100점 산출, 강력매수~강력매도 5단계 투자의견
- **🤖 AI 분석 요약**: 룰 기반 한국어 분석 요약 자동 생성
- **📁 분석 이력 저장**: SQLite DB에 분석 결과 자동 저장, 과거 이력 조회 가능
- **🇺🇸🇰🇷 US / KR 시장 지원**: 미국 10종목 / 한국 10종목 지원
- **⚡ 성능 최적화**: TTL 캐시 3단계(DataFrame 5분 / 목록 1분 / 지표 10분)
- **🔒 보안**: 입력 검증, XSS/SQL Injection 방지, Pydantic v2 스키마 검증

---

## 🏗️ 아키텍처

```
[Browser (Vanilla JS)]
        │  HTTP
        ▼
[nginx:3000] ─── 정적 파일 서빙
        │
        ▼
[FastAPI:8000]
        ├── GET /api/stocks                   ← 종목 목록 (점수 내림차순)
        ├── GET /api/stocks/{symbol}          ← 종목 상세 + AI 요약
        ├── GET /api/stocks/{symbol}/history  ← 차트용 OHLCV
        ├── GET /api/stocks/{symbol}/analysis-history ← 분석 이력 (DB)
        └── GET /health
                │
                ▼
        DataCollector (service)
                │  ThreadPoolExecutor (비동기 브리지)
                ▼
        FinanceDataReader ─── 외부 금융 데이터
                │
                ▼
        TechnicalIndicators → ScoreCalculator → IndicatorResult
                │
                ▼
        SQLite DB (AnalysisHistory) + TTLCache
```

---

## 🔧 기술 스택

| 레이어 | 기술 |
|--------|------|
| 백엔드 | Python 3.11, FastAPI, Uvicorn, Pydantic v2 |
| 데이터 수집 | FinanceDataReader (FDR) |
| 지표 계산 | pandas, numpy, pandas-ta (optional) |
| 데이터베이스 | SQLite + SQLAlchemy |
| 캐싱 | 인메모리 TTL 캐시 (threading.RLock, 자체 구현) |
| 프론트엔드 | Vanilla JS (ES6 IIFE 모듈), Chart.js |
| 서빙 | nginx:alpine |
| 컨테이너 | Docker + docker-compose |
| 테스트 | pytest, pytest-asyncio, httpx |

---

## 📁 디렉토리 구조

```
Stockl_2nd_opus/
├── start_server.bat             # ⚡ 윈도우 서버 실행 스크립트 (한글 지원)
├── docker-compose.yml
├── PROJECT_OVERVIEW.md          # 기술 상세 문서
│
├── backend/
│   ├── .env                     # 환경변수 (직접 생성 필요)
│   ├── .env.example             # 환경변수 템플릿
│   ├── requirements.txt
│   └── app/
│       ├── main.py              # FastAPI 앱, CORS, 전역 예외 핸들러
│       ├── config.py            # pydantic-settings 설정 (Settings 클래스)
│       ├── db/
│       │   └── database.py      # SQLite 연결 (SessionLocal, Base)
│       ├── models/
│       │   ├── schemas.py       # Pydantic 모델 (StockData, IndicatorResult 등)
│       │   └── db_models.py     # SQLAlchemy 모델 (AnalysisHistory)
│       ├── api/routes/
│       │   └── stocks.py        # /api/stocks/* 라우터
│       ├── services/
│       │   └── data_collector.py # 데이터 수집 + AI 요약 + DB 저장
│       └── utils/
│           ├── indicators.py    # 기술지표 계산 + 점수화
│           ├── cache.py         # TTLCache
│           ├── validators.py    # 입력 검증
│           └── error_handler.py # 표준화 에러 처리
│
├── frontend/
│   ├── index.html
│   ├── css/styles.css           # 다크 테마
│   └── js/
│       ├── api.js               # API 통신 모듈
│       ├── components.js        # UI 렌더링 함수
│       └── app.js               # 상태 관리 + 이벤트
│
└── backend/tests/
    ├── test_indicators.py
    ├── test_data_collector.py
    └── test_api.py
```

---

## 🚀 빠른 시작

### 방법 1: 윈도우 배치 파일 (가장 간단)

프로젝트 루트에서 `start_server.bat` 더블클릭  
- 포트 8000에서 실행중인 서버 자동 감지 후 종료
- 한글 깨짐 없이 uvicorn 서버 실행

### 방법 2: 로컬 개발 환경 (수동)

**1. 백엔드 설정**
```bash
cd backend

# 가상환경 생성 및 활성화
python -m venv venv
venv\Scripts\activate          # Windows
# source venv/bin/activate     # macOS/Linux

# 패키지 설치
pip install -r requirements.txt

# 환경변수 설정
copy .env.example .env         # Windows
# cp .env.example .env         # macOS/Linux
```

**2. 백엔드 서버 실행**
```bash
cd backend
venv\Scripts\python -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

**3. 프론트엔드 실행**
```bash
cd frontend
python -m http.server 3000
```

**4. 접속**
- 대시보드: http://localhost:3000
- API 문서: http://localhost:8000/docs
- 헬스체크: http://localhost:8000/health

### 방법 3: Docker Compose

```bash
cp backend/.env.example backend/.env
docker-compose up --build
```

---

## 🌐 지원 종목

| 시장 | 종목 |
|------|------|
| 🇺🇸 US | AAPL, MSFT, GOOGL, NVDA, TSLA, AMZN, META, JPM, V, WMT |
| 🇰🇷 KR | 삼성전자, SK하이닉스, NAVER, 현대차, LG화학, 삼성SDI, 카카오, 포스코퓨처엠, KB금융, 신한지주 |

---

## 📊 점수 산출 방식

| 지표 | 가중치 | 산출 로직 |
|------|--------|-----------|
| RSI (14일) | 20% | RSI ≤ 30 → 100점, RSI ≥ 70 → 0점 (선형 보간) |
| MACD (12/26/9) | 25% | Histogram 양수·증가 → 최대, 음수·감소 → 최소 |
| 볼린저밴드 | 20% | %B ≤ 0 (하단 이탈) → 100점, %B ≥ 100 → 0점 |
| 이동평균 | 20% | 정배열(가격>MA5>MA20>MA60) +15 보너스 |
| 거래량 | 15% | 비율 ≥ 2.0 → 100점, 1.0 → 50점, ≤ 0.5 → 20점 |

**투자의견 기준**:

| 점수 | 의견 |
|------|------|
| 80점 이상 | 🟢 강력매수 |
| 60~79점 | 🟩 매수 |
| 40~59점 | 🟡 중립 |
| 20~39점 | 🟠 매도 |
| 20점 미만 | 🔴 강력매도 |

---

## 🔌 API 엔드포인트

| Method | 엔드포인트 | 설명 |
|--------|-----------|------|
| GET | `/api/stocks?market=US&limit=10` | 종목 목록 (점수순) |
| GET | `/api/stocks/{symbol}?market=US` | 종목 상세 + 기술지표 + AI 요약 |
| GET | `/api/stocks/{symbol}/indicators` | 기술지표만 조회 |
| GET | `/api/stocks/{symbol}/history?days=30` | OHLCV 차트 데이터 |
| GET | `/api/stocks/{symbol}/analysis-history` | 과거 분석 이력 (DB) |
| GET | `/api/stocks/markets/symbols` | 지원 종목 목록 |
| POST | `/api/stocks/cache/clear` | 캐시 무효화 |
| GET | `/api/stocks/cache/stats` | 캐시 통계 |
| GET | `/health` | 헬스체크 |

---

## ⚙️ 환경변수 (.env)

```env
API_HOST=0.0.0.0
API_PORT=8000
DEBUG=true
CORS_ORIGINS=["http://localhost:3000","http://localhost:5173"]
DATABASE_URL=sqlite:///./stockl.db
GOOGLE_API_KEY=         # Gemini API (선택)
OPENAI_API_KEY=         # OpenAI API (선택)
```

---

## 🧪 테스트 실행

```bash
cd backend
pip install pytest pytest-asyncio httpx
pytest tests/ -v
pytest tests/ -v --asyncio-mode=auto  # 비동기 포함
```

---

## ⚠️ 알려진 제약사항

| 항목 | 내용 |
|------|------|
| Mock 모드 | `app.js`의 `useMock: true` 기본값 → 실제 API 연결 시 `false`로 변경 필요 |
| strategy 파라미터 | 수용되지만 실제 계산에는 미반영 |
| pandas_ta | 없으면 수동 계산으로 폴백 (미세 수치 차이 가능) |
| nginx.conf | Docker 빌드 시 `frontend/nginx.conf` 파일 별도 생성 필요 |

---

## 📝 라이선스

개인 학습 프로젝트 — 투자 결정에 직접 활용 시 주의 필요.  
본 대시보드의 분석 결과는 **참고용**이며 실제 투자 손익에 대한 책임은 사용자 본인에게 있습니다.
