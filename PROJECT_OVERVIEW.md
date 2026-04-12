# Stockl 2nd Opus — 프로젝트 종합 문서

> **목적**: 다른 AI 또는 개발자가 이 코드베이스를 처음 접할 때 단일 문서만으로 전체 구조·로직·제약사항을 파악할 수 있도록 작성된 마스터 레퍼런스입니다.

---

## 1. 프로젝트 개요

### 목적
실시간 주식 기술분석 대시보드. 미국(US) / 한국(KR) 시장의 주요 종목에 대해 RSI, MACD, 볼린저밴드, 이동평균, 거래량 기술지표를 자동 계산하고, 종합점수(0~100)와 투자의견(강력매수~강력매도)을 산출하여 시각화합니다.

### 기술 스택

| 레이어 | 기술 |
|--------|------|
| 백엔드 | Python 3.11, FastAPI, Uvicorn, Pydantic v2 |
| 데이터 수집 | FinanceDataReader (FDR) |
| 지표 계산 | pandas, numpy, pandas-ta (optional) |
| 캐싱 | 인메모리 TTL 캐시 (자체 구현, threading.RLock) |
| 프론트엔드 | Vanilla JS (ES6 IIFE 모듈), Chart.js (CDN) |
| 서빙 | nginx:alpine (정적 파일) |
| 컨테이너 | Docker + docker-compose |
| 테스트 | pytest, pytest-asyncio, httpx |

### 아키텍처 요약

```
[Browser]
    │  HTTP GET/POST
    ▼
[nginx:3000]  ─── 정적 파일 서빙 (index.html, css, js)
    │  API 프록시 (선택사항) or 직접 호출
    ▼
[FastAPI:8000]
    ├── /api/stocks/*   ← stocks 라우터
    └── /health
         │
         ▼
    DataCollector (service)
         │  ThreadPoolExecutor (비동기→동기 브리지)
         ▼
    FinanceDataReader  ─── 외부 금융 데이터 소스
         │
         ▼
    TechnicalIndicators → ScoreCalculator → IndicatorResult
         │
         ▼
    TTLCache (stock_cache / list_cache / analysis_cache)
```

---

## 2. 디렉토리 구조

```
Stockl_2nd_opus/
├── docker-compose.yml              # 전체 서비스 오케스트레이션
├── PROJECT_OVERVIEW.md             # 이 문서
│
├── backend/
│   ├── Dockerfile                  # python:3.11-slim 기반, uvicorn --reload
│   ├── requirements.txt            # FastAPI, FDR, pandas, pandas-ta 등
│   ├── .env.example                # 환경변수 템플릿
│   │
│   └── app/
│       ├── main.py                 # FastAPI 앱 생성, CORS, 전역 예외 핸들러
│       ├── config.py               # pydantic-settings 기반 설정 (Settings 클래스)
│       │
│       ├── api/routes/
│       │   └── stocks.py           # /api/stocks/* 전체 라우터 (6개 엔드포인트)
│       │
│       ├── models/
│       │   └── schemas.py          # Pydantic 모델: StockData, IndicatorResult, StockListResponse
│       │
│       ├── services/
│       │   └── data_collector.py   # DataCollector: FDR 호출, 데이터 정제, 병렬 수집
│       │
│       └── utils/
│           ├── indicators.py       # 기술지표 계산 (RSI/MACD/BB/MA/Volume) + 점수화
│           ├── cache.py            # TTLCache 클래스 + 전역 캐시 인스턴스 3개
│           ├── validators.py       # 입력값 검증 + XSS/인젝션 방지
│           └── error_handler.py    # ErrorCode enum, 표준화 에러 응답
│
├── frontend/
│   ├── Dockerfile                  # nginx:alpine 기반 정적 파일 서빙
│   ├── index.html                  # 단일 페이지 앱 진입점
│   │
│   ├── css/
│   │   └── styles.css              # 다크 테마 CSS (CSS 변수 기반)
│   │
│   └── js/
│       ├── api.js                  # API 호출 모듈 (실제 + Mock)
│       ├── components.js           # UI 렌더링 함수 모음
│       └── app.js                  # 상태 관리 + 이벤트 바인딩 메인 로직
│
└── backend/tests/
    ├── test_indicators.py          # 기술지표·점수 계산 단위 테스트
    ├── test_data_collector.py      # DataCollector 단위·통합 테스트
    └── test_api.py                 # FastAPI 엔드포인트 E2E 테스트
```

---

## 3. 백엔드 상세

### 3-1. FastAPI 앱 구조 (`main.py`)

```
FastAPI(title="Stockl API", version="0.1.0")
    ├── CORSMiddleware
    │       allow_origins: ["http://localhost:3000", "http://localhost:5173"]
    │
    ├── Router: /api/stocks  ←  stocks.router
    │
    └── 전역 예외 핸들러 (4개)
            ├── StarletteHTTPException   → 정형화된 JSON 에러
            ├── RequestValidationError   → API_001 (400)
            ├── ValueError               → API_001 (400)
            └── Exception (catch-all)    → SYS_001 (500)
```

모든 에러는 `ErrorHandler.create_error()` → `ErrorResponse.to_dict()` 경로를 거쳐 아래 형태로 반환됩니다:
```json
{
  "error": {
    "code": "STOCK_001",
    "message": "요청하신 종목을 찾을 수 없습니다.",
    "detail": "..."  // debug=true 일 때만 포함
  }
}
```

### 3-2. 설정 (`config.py`)

`pydantic-settings`의 `BaseSettings`를 사용. `.env` 파일 또는 환경변수로 오버라이드 가능.

| 변수 | 기본값 | 설명 |
|------|--------|------|
| `API_HOST` | `0.0.0.0` | 바인딩 호스트 |
| `API_PORT` | `8000` | 포트 |
| `DEBUG` | `true` | 에러 상세 노출 여부 |
| `CORS_ORIGINS` | `["http://localhost:3000", "http://localhost:5173"]` | 허용 오리진 |
| `DATABASE_URL` | `sqlite:///./stockl.db` | Phase 2 예약 |
| `REDIS_URL` | `redis://localhost:6379` | Phase 2 예약 |
| `OPENAI_API_KEY` | `""` | Phase 3 예약 |

### 3-3. 데이터 모델 (`schemas.py`)

```
MarketType (Enum): US | KR
InvestmentOpinion (Enum): 강력매수 | 매수 | 중립 | 매도 | 강력매도

IndicatorResult
    symbol, rsi_14, rsi_signal
    macd, macd_signal, macd_histogram, macd_trend
    bb_upper, bb_middle, bb_lower, bb_position
    ma_5, ma_20, ma_60, ma_trend
    volume_ratio
    total_score (0~100), opinion (InvestmentOpinion)
    confidence (0~100)
    calculated_at

StockData
    symbol, name, market (MarketType)
    current_price, change, change_percent
    open, high, low, close, volume
    indicators (IndicatorResult)
    ai_summary
    updated_at
    [validators] symbol: SYMBOL_PATTERN(^[A-Za-z0-9.\-]{1,10}$), name: html.escape

StockListResponse
    market, count, stocks (List[StockData]), disclaimer
```

### 3-4. DataCollector (`services/data_collector.py`)

핵심 서비스 클래스. `FinanceDataReader`를 `ThreadPoolExecutor`로 비동기 처리합니다.

**기본 종목 목록**
- US 10종: AAPL, MSFT, GOOGL, NVDA, TSLA, AMZN, META, JPM, V, WMT
- KR 10종: 005930(삼성전자), 000660(SK하이닉스), 035420(NAVER), 005380(현대차), 051910(LG화학), 006400(삼성SDI), 035720(카카오), 003670(포스코퓨처엠), 105560(KB금융), 055550(신한지주)

**이상치 임계값**
- KR: ±35% 초과 일간 변동 제거
- US: ±55% 초과 일간 변동 제거

**데이터 수집 흐름**

```
fetch_stock_data(symbol, market, days=100)
    │
    ├── TTL 캐시 조회 (stock_cache, TTL 5분)
    │   └── Hit → 즉시 반환
    │
    └── Cache Miss
            │
            ▼
        loop.run_in_executor(ThreadPoolExecutor)
            │
            ▼
        _fetch_stock_data_sync()
            │  FDR.DataReader(symbol, start, end)
            │  start = now - days * 1.5  (주말/휴일 여유분)
            │
            ▼
        _clean_data()
            ├── 컬럼명 정규화 (소문자 → 대문자)
            ├── NaN: ffill → bfill → dropna(subset=['Close'])
            ├── DatetimeIndex 정규화 + sort_index
            ├── _remove_outliers() — pct_change > threshold → 행 제거
            └── 숫자 타입 강제 (pd.to_numeric)
            │
            ▼
        iloc[-days:]  (최근 N일만 반환)
            │
            ▼
        stock_cache.set(TTL=300)
```

**상위 호출 메서드**

| 메서드 | 설명 | 캐시 TTL |
|--------|------|---------|
| `fetch_stock_data()` | 단일 종목 DataFrame | 5분 |
| `fetch_multiple_stocks()` | asyncio.gather 병렬 수집 | 개별 5분 |
| `get_stock_data()` | DataFrame → StockData 객체 | - |
| `get_stock_list()` | 여러 종목 StockData 리스트 (점수순 정렬) | 1분 |
| `get_indicators()` | 기술지표 IndicatorResult 반환 | 10분 |
| `clear_cache()` | 패턴 기반 또는 전체 캐시 삭제 | - |

### 3-5. 기술지표 계산 (`utils/indicators.py`)

#### TechnicalIndicators (계산 클래스)

**RSI (14일, Wilder Smoothing)**
- `pandas_ta.rsi()` 우선 사용, 없으면 수동 계산
- 수동: `delta.ewm(alpha=1/14, min_periods=14, adjust=False)` — SMMA 방식
- 데이터 < `period + 1` 이면 빈 Series 반환

**MACD (12, 26, 9)**
- `pandas_ta.macd()` 우선 사용, 없으면 수동 EMA 계산
- 반환: `{macd, signal, histogram}` Series 딕셔너리
- 데이터 < `slow + signal (35)` 이면 빈 결과 반환

**Bollinger Bands (20일, 2σ)**
- `pandas_ta.bbands()` 우선 사용, 없으면 rolling std 수동 계산
- 추가 파생: `bandwidth = (upper-lower)/middle*100`, `percent_b = (close-lower)/(upper-lower)*100`

**이동평균 (MA5, MA20, MA60, MA120)**
- `rolling(window=N).mean()`
- 데이터 길이 < N 이면 해당 MA는 빈 Series

**거래량 분석**
- `volume_ma`: 20일 평균 거래량
- `volume_ratio`: 현재거래량 / volume_ma
- `obv`: On-Balance Volume (루프 계산)

#### ScoreCalculator (점수화 클래스)

각 지표를 0~100점으로 변환 후 가중 평균:

| 지표 | 가중치 | 점수 로직 |
|------|--------|-----------|
| RSI | 20% | RSI≤30 → 100, RSI≥70 → 0, 선형 보간 |
| MACD | 25% | histogram 양수+증가 → 최대 100, 음수+감소 → 최소 0 |
| BB | 20% | %B≤0(하단이탈) → 100, %B≥100(상단이탈) → 0, 역선형 |
| MA | 20% | 정배열(가격>MA5>MA20>MA60) 보너스 +15, 역배열 -15 |
| Volume | 15% | ratio≥2.0 → 100, ratio=1.0 → 50, ratio≤0.5 → 20 |

**투자의견 매핑**

| 점수 범위 | 의견 |
|-----------|------|
| 80 이상 | 강력매수 |
| 60~79 | 매수 |
| 40~59 | 중립 |
| 20~39 | 매도 |
| 20 미만 | 강력매도 |

### 3-6. 신뢰도 점수 계산 (`ConfidenceCalculator`)

0~100 정수. 4가지 요소 가중 평균:

| 요소 | 가중치 | 로직 |
|------|--------|------|
| 데이터 충분성 | 30% | 거래일수: <20일→0~50, 20~60일→50~100, ≥60일→100 |
| 지표 일치성 | 40% | RSI/MACD/MA 신호 방향 일치 수: 3개→100, 2개→70, 분산→40 |
| 거래량 확인 | 15% | volume_ratio: ≥2→100, 1~2→70~100, 0.5~1→40~70 |
| 변동성 | 15% | 20일 일간수익률 표준편차: <1%→100, 1~3%→60~100, >5%→최대30 |

### 3-7. 캐시 (`utils/cache.py`)

`TTLCache` — Thread-safe 인메모리 캐시 (threading.RLock 사용)

- **Lazy expiration**: `get()` 시점에 만료 확인 후 삭제
- **LRU-like eviction**: max_size 초과 시 만료 항목 정리 후에도 초과이면 만료시각 가장 빠른 항목 제거
- **패턴 삭제**: `delete_pattern(pattern)` — 부분 문자열 매칭으로 일괄 삭제

**전역 인스턴스 3개**

| 인스턴스 | TTL | max_size | 용도 |
|----------|-----|----------|------|
| `stock_cache` | 300초 (5분) | 500 | 종목 DataFrame |
| `list_cache` | 60초 (1분) | 50 | 종목 목록 |
| `analysis_cache` | 600초 (10분) | 200 | 지표 분석 결과 |

**캐시 키 형식**
- DataFrame: `stock:{market}:{symbol}:df:{days}`
- 지표: `stock:{market}:{symbol}:indicators`
- 목록: `stock_list:{market}:{limit}`

### 3-8. 입력 검증 (`utils/validators.py`)

| 함수 | 검증 내용 |
|------|-----------|
| `validate_symbol(symbol)` | `^[A-Za-z0-9.\-]{1,10}$` 패턴 + 위험 패턴(XSS/SQL) 검사 → 대문자 반환 |
| `validate_market(market)` | US / KR 만 허용 → 대문자 반환 |
| `validate_period(period)` | 1mo / 3mo / 6mo / 1y / 2y / 5y |
| `validate_interval(interval)` | 1d / 1wk / 1mo |
| `validate_limit(limit, min, max)` | 정수 범위 검증 |
| `validate_days(days, min, max)` | 정수 범위 검증 |
| `validate_strategy(strategy)` | swing_trading / day_trading / long_term |
| `sanitize_input(value)` | html.escape + 위험패턴 제거 + null byte 제거 |

위험 패턴: `<script`, `javascript:`, `on\w+=`, `--`, `;.*drop`, `union select` 등

### 3-9. 에러 처리 (`utils/error_handler.py`)

**ErrorCode 체계**

| 코드 | HTTP | 메시지 |
|------|------|--------|
| STOCK_001 | 404 | 요청하신 종목을 찾을 수 없습니다 |
| STOCK_002 | 503 | 주식 데이터를 불러올 수 없습니다 |
| STOCK_003 | 500 | 기술지표 계산에 실패했습니다 |
| STOCK_004 | 503 | 차트 데이터를 불러올 수 없습니다 |
| API_001 | 400 | 잘못된 요청입니다 |
| API_002 | 401 | 인증에 실패했습니다 |
| API_003 | 403 | 접근 권한이 없습니다 |
| API_004 | 429 | 요청이 너무 많습니다 |
| SYS_001 | 500 | 서비스에 일시적인 문제 |
| SYS_002 | 503 | 외부 서비스 연결 실패 |
| SYS_003 | 500 | 데이터 처리 중 문제 |

`debug=True` 일 때만 `detail` 필드가 응답에 포함됨 (내부 에러 메시지 노출 방지).

---

## 4. API 엔드포인트 목록

Base URL: `http://localhost:8000/api`

### `GET /stocks`
주식 목록 조회 (종합점수 내림차순 정렬)

| 파라미터 | 타입 | 기본값 | 설명 |
|----------|------|--------|------|
| `market` | string | `US` | US / KR |
| `limit` | int | `10` | 1~50 |

응답: `StockListResponse` (market, count, stocks[], disclaimer)

### `GET /stocks/markets/symbols`
시장별 지원 종목 심볼 목록

| 파라미터 | 타입 | 기본값 |
|----------|------|--------|
| `market` | string | `US` |

응답: `{market, count, symbols: [{symbol, name}]}`

### `GET /stocks/{symbol}`
개별 종목 상세 (모든 기술지표 포함)

| 파라미터 | 위치 | 설명 |
|----------|------|------|
| `symbol` | path | 종목 코드 |
| `market` | query | US / KR (기본 US) |
| `strategy` | query | swing_trading / day_trading / long_term (기본 swing_trading) |

응답: `StockData`

### `GET /stocks/{symbol}/indicators`
개별 종목 기술지표만 조회

응답: `IndicatorResult`

### `GET /stocks/{symbol}/history`
차트용 OHLCV 히스토리

| 파라미터 | 기본값 | 범위 |
|----------|--------|------|
| `market` | US | - |
| `days` | 30 | 5~365 |

응답: `{symbol, market, days, history: [{date, open, high, low, close, volume}], disclaimer}`

### `POST /stocks/cache/clear`
캐시 무효화

| 파라미터 | 설명 |
|----------|------|
| `market` (optional) | 특정 시장만 |
| `symbol` (optional) | 특정 종목만 (market 필수) |

응답: `{status, cleared: {stock, list, analysis}, market, symbol}`

### `GET /stocks/cache/stats`
캐시 통계 조회

응답: `{stock_cache, list_cache, analysis_cache}` 각각 `{total_items, active_items, expired_items, max_size, default_ttl}`

### `GET /health`
헬스체크

응답: `{"status": "healthy"}`

---

## 5. 데이터 흐름 다이어그램

```mermaid
sequenceDiagram
    participant C as Client（Browser）
    participant R as stocks.py（Router）
    participant DC as DataCollector
    participant Cache as TTLCache
    participant FDR as FinanceDataReader
    participant Ind as indicators.py

    C->>R: GET /api/stocks?market=US&limit=10
    R->>R: validate_market, validate_limit
    R->>DC: get_stock_list（market, limit）
    DC->>Cache: list_cache.get（key）
    alt Cache Hit
        Cache-->>DC: cached StockData[]
    else Cache Miss
        DC->>DC: get_default_symbols（US）[:10]
        DC->>DC: fetch_multiple_stocks（asyncio.gather）
        loop 각 종목
            DC->>Cache: stock_cache.get（df key）
            alt DataFrame Cached
                Cache-->>DC: DataFrame
            else
                DC->>FDR: DataReader（symbol, start, end）
                FDR-->>DC: raw DataFrame
                DC->>DC: _clean_data（정규화/NaN/이상치 제거）
                DC->>Cache: stock_cache.set（TTL=300）
            end
            DC->>Ind: calculate_indicators（symbol, df）
            Ind->>Ind: TechnicalIndicators.calculate_all
            Ind->>Ind: ScoreCalculator（점수화）
            Ind->>Ind: ConfidenceCalculator
            Ind-->>DC: IndicatorResult
            DC->>Ind: calculate_confidence_score
        end
        DC->>DC: sort by total_score DESC
        DC->>Cache: list_cache.set（TTL=60）
    end
    DC-->>R: StockData[]
    R-->>C: StockListResponse（JSON）
```

---

## 6. 프론트엔드 상세

### 6-1. 전체 구조

단일 페이지 앱(SPA). 프레임워크 없이 Vanilla JS IIFE 모듈 패턴 사용.
스크립트 로드 순서: `api.js` → `components.js` → `app.js`

```
index.html
├── [aside.sidebar]         시장 선택 버튼 (US / KR)
├── [main.main-content]
│   ├── [header]            전략 선택 드롭다운 + 새로고침 + 전략편집 버튼
│   ├── [#summary-cards]    투자의견별 집계 카드 (강력매수~강력매도 5개)
│   ├── [.controls]         검색 입력 + 필터 버튼 (전체/강력매수/…)
│   └── [#stocks-table]     메인 데이터 테이블
├── [aside#drawer]          우측 슬라이드 드로어 (종목 상세 + 가격 차트)
└── [#strategy-modal]       전략 JSON 편집 모달
```

### 6-2. `api.js` — API 통신 모듈

`API` IIFE 노출 함수:

| 함수 | 설명 |
|------|------|
| `fetchStocks(market, strategy)` | `/api/stocks` 호출, 응답을 프론트엔드 형식으로 매핑 |
| `fetchStockDetail(symbol)` | `/api/stocks/{symbol}` 호출 |
| `fetchStocksMock(market)` | 하드코딩된 Mock 데이터 반환 (500ms 지연) |
| `fetchStockDetailMock(symbol)` | Mock 상세 데이터 반환 (generatePriceHistory 포함) |
| `saveStrategy(strategy)` | `/strategies` POST |
| `saveStrategyMock(strategy)` | 로컬 콘솔 출력 |

**백엔드 응답 → 프론트 매핑** (`fetchStocks` 내부):
```
stock.current_price     → stock.price
stock.change_percent    → stock.changePercent
stock.indicators.total_score → stock.score
stock.indicators.opinion     → normalizeOpinion() → 영문 키
stock.indicators.rsi_14      → stock.rsi
stock.confidence             → stock.confidence
```

**에러 처리 계층**:
- `AbortController` 타임아웃 (10초) → `TIMEOUT` 타입
- `Failed to fetch` → `NETWORK_ERROR` 타입
- HTTP 4xx/5xx → `HTTP_ERROR` 타입 + 상태코드

### 6-3. `components.js` — UI 렌더링 모듈

`Components` IIFE 노출 함수 목록:

| 함수 | 출력 |
|------|------|
| `renderTableRow(stock)` | `<tr>` HTML 문자열 |
| `renderSummaryCards(stocks)` | 5개 카드 HTML |
| `renderDrawerContent(detail)` | 상세 패널 HTML (기본정보 + 지표 + AI분석 + 면책) |
| `renderSparkline(data, w, h)` | SVG polyline (추세 색상 자동) |
| `renderRsiBar(rsi)` | RSI 프로그레스 바 HTML |
| `renderConfidenceDots(confidence)` | 신뢰도 점 5개 HTML |
| `renderPriceChart(canvasId, history)` | Chart.js 라인차트 생성 (기존 인스턴스 파괴 후 재생성) |
| `filterStocks(stocks, query, filter)` | 필터링된 배열 반환 |
| `normalizeOpinion(opinion)` | 한글/영문 → 영문 키 정규화 |
| `validateStrategyJson(jsonStr)` | `{valid, data}` 또는 `{valid, error}` |
| `openStrategyModal(strategy)` | 모달 DOM 조작 |

**색상 체계** (CSS 변수 기반):
- 강력매수: `--color-strong-buy: #00d26a`
- 매수: `--color-buy: #7bed9f`
- 중립: `--color-neutral: #ffd93d`
- 매도: `--color-sell: #ff6b6b`
- 강력매도: `--color-strong-sell: #c0392b`

### 6-4. `app.js` — 상태 관리 및 이벤트

**`state` 객체**:
```javascript
{
    market: 'US',
    strategy: 'default',
    stocks: [],          // 전체 로드된 목록
    filteredStocks: [],  // 검색/필터 적용된 목록
    selectedSymbol: null,
    isLoading: false,
    useMock: true,       // ⚠️ 개발 모드 기본값 true
    searchQuery: '',
    opinionFilter: 'all',
    sortKey: null,
    sortDirection: 'asc',
    customStrategy: null
}
```

**주요 흐름**:
1. `init()` → `cacheElements()` + `bindEvents()` + `loadStocks()`
2. `loadStocks()` → `useMock ? fetchStocksMock : fetchStocks` → `renderSummaryCards()` + `renderTable()`
3. 행 클릭 → `selectStock(symbol)` → `openDrawer()` + `fetchStockDetailMock/fetchStockDetail()` → `renderDrawerContent()` + `renderPriceChart()`
4. 검색/필터 → `applyFilters()` → `filterStocks()` → `renderTable()`
5. 헤더 클릭 → `handleSort(key)` → `sortStocks()` → `renderTable()`
6. 전략 저장 → `validateStrategyJson()` → `localStorage.setItem('stockl_custom_strategy', ...)` → `loadStocks()`

**정렬 지원 컬럼**: `symbol`, `name`, `price`, `change`, `changePercent`, `score`, `opinion`

---

## 7. 테스트 구조

### `test_indicators.py`

| 테스트 클래스 | 커버 범위 |
|---------------|-----------|
| `TestTechnicalIndicators` | RSI 정확성, Wilder Smoothing 검증, 데이터 부족 처리, MACD/BB/MA/Volume 계산 |
| `TestScoreCalculator` | RSI/MACD/BB/MA/Volume 점수화, 종합점수, 투자의견 매핑 경계값 |
| `TestCalculateIndicators` | 통합 함수 반환 타입, 빈/None DataFrame 처리 |

### `test_data_collector.py`

| 테스트 클래스 | 커버 범위 |
|---------------|-----------|
| `TestDataCollectorSymbols` | US/KR 기본 종목 리스트, 대소문자 무관 처리 |
| `TestDataCollectorCleanData` | 컬럼명 정규화, NaN 처리, 이상치 제거(KR ±35%, US ±55%) |
| `TestDataCollectorStockName` | 종목명 조회, 알 수 없는 종목 처리 |
| `TestInvestmentOpinionLogic` | 점수 → 의견 매핑, 경계값 (79.9/60/39.9 등) |
| `TestSignalStrengthCalculation` | RSI/BB/MA 신호 문자열 반환 |
| `TestDataCollectorAsync` | Mock 기반 비동기 수집, StockData 반환 타입, None 처리 |

### `test_api.py`

| 테스트 클래스 | 커버 범위 |
|---------------|-----------|
| `TestGetStocksEndpoint` | 정상 응답, 형식 검증, disclaimer 포함, 잘못된 market/limit, 빈 결과 |
| `TestGetStockDetailEndpoint` | 성공, 404, 잘못된 market |
| `TestGetStockIndicatorsEndpoint` | 성공, 404 |
| `TestGetStockHistoryEndpoint` | 성공, disclaimer, OHLCV 형식, 404, days 파라미터 |
| `TestMarketSymbolsEndpoint` | US/KR 조회, 형식 검증, 잘못된 market |
| `TestErrorHandling` | 서버 에러 500, limit/days 범위 초과 422 |

**테스트 실행**:
```bash
cd backend
pytest tests/ -v
pytest tests/ -v --asyncio-mode=auto  # 비동기 테스트
```

---

## 8. Docker / 배포

### docker-compose.yml 구성

```yaml
services:
  backend:
    build: ./backend          # python:3.11-slim
    container_name: stockl-backend
    ports: "8000:8000"
    volumes:
      - ./backend/app:/app/app:ro   # 핫리로드용 소스 마운트 (읽기전용)
    environment:
      ENVIRONMENT: development
      DEBUG: "true"
    networks: stockl-network

  frontend:
    build: ./frontend          # nginx:alpine
    container_name: stockl-frontend
    ports: "3000:80"
    volumes:                   # 개발 시 정적파일 핫리로드
      - ./frontend/index.html:/usr/share/nginx/html/index.html:ro
      - ./frontend/css:/usr/share/nginx/html/css:ro
      - ./frontend/js:/usr/share/nginx/html/js:ro
    depends_on: backend
    networks: stockl-network
```

### 포트 요약

| 서비스 | 호스트 포트 | 컨테이너 포트 |
|--------|------------|--------------|
| FastAPI | 8000 | 8000 |
| nginx (프론트) | 3000 | 80 |

### 환경변수 (.env)

`.env.example` 복사 후 사용:
```bash
cp backend/.env.example backend/.env
```

주요 변수: `DEBUG=true`, `CORS_ORIGINS=["http://localhost:3000","http://localhost:5173"]`

---

## 9. 핵심 비즈니스 로직 요약

### 투자의견 산출 알고리즘

```
[OHLCV DataFrame]
    │
    ▼
TechnicalIndicators.calculate_all()
    ├── RSI(14)  →  rsi_value
    ├── MACD(12,26,9)  →  histogram, histogram_prev
    ├── BB(20, 2σ)  →  percent_b, bandwidth
    ├── MA(5,20,60)  →  ma_5, ma_20, ma_60
    └── Volume(20일)  →  volume_ratio
    │
    ▼
ScoreCalculator (각 0~100점)
    ├── score_rsi(rsi_value)              × 0.20
    ├── score_macd(hist, hist_prev)        × 0.25
    ├── score_bollinger(percent_b)         × 0.20
    ├── score_moving_averages(price, mas)  × 0.20
    └── score_volume(volume_ratio)         × 0.15
    │
    ▼
calculate_total_score()  →  가중 평균 (유효한 지표만 참여, 가중치 재정규화)
    │
    ▼
get_opinion(total_score)  →  강력매수/매수/중립/매도/강력매도
```

### 신뢰도 점수 계산

```
ConfidenceCalculator.calculate(df, indicators)
    ├── _score_data_sufficiency(df)       × 0.30  [거래일수 기반]
    ├── _score_indicator_agreement(ind)   × 0.40  [RSI+MACD+MA 신호 방향 일치도]
    ├── _score_volume_confirmation(ind)   × 0.15  [volume_ratio]
    └── _score_volatility(df)             × 0.15  [20일 수익률 표준편차]
    │
    ▼
int(round(가중합))  →  0~100 정수
```

---

## 10. 알려진 제약사항 및 주의사항

### ⚠️ 개발 모드 고정 (중요)
`app.js`의 `state.useMock = true`로 하드코딩. 프론트엔드를 실제 API에 연결하려면 **수동으로 `false`로 변경** 필요. 실제 API 연결 시 `fetchStocks()` 호출 경로로 변경됨.

### ⚠️ strategy 파라미터 미활용
`GET /stocks/{symbol}` 엔드포인트에 `strategy` 파라미터가 있으나, `DataCollector`는 이를 실제 지표 계산에 반영하지 않음. 파라미터 수용만 하고 로직 분기 없음.

### ⚠️ pandas_ta 선택적 의존성
`pandas_ta`가 없어도 수동 계산으로 폴백하지만, `calculate_rsi()`의 수동 계산 경로와 `pandas_ta` 경로는 Wilder smoothing 방식 차이로 미세한 수치 차이가 발생할 수 있음. 테스트에서 `assert abs(...) < 0.01 or True`로 실질적으로 통과시킴.

### ⚠️ ThreadPoolExecutor 누수 가능성
`DataCollector.executor` 프로퍼티가 `_shutdown` 체크를 하지만, 컨테이너 환경에서 `__del__`에 의존한 `shutdown()` 호출은 보장되지 않음. FastAPI 앱 lifetime 이벤트(`lifespan`)와 연동하지 않음.

### ⚠️ AI Summary 미구현
`StockData.ai_summary` 필드는 스키마에 정의되어 있으나 `DataCollector._create_stock_data()`에서 항상 `None`으로 설정됨. OpenAI 연동은 Phase 3 예약.

### ⚠️ confidence 필드 불일치
`IndicatorResult.confidence` 필드는 0~100 정수이지만, `api.js`의 `fetchStocks()` 매핑 코드에서 `stock.confidence ?? null`로 최상위 `StockData` 레벨에서 가져옴 (`stock.indicators.confidence`가 아님). 실제 API 응답에서는 `indicators.confidence`에 있으므로 실제 API 연결 시 매핑 수정 필요.

### ⚠️ nginx.conf 미포함
`frontend/Dockerfile`에서 `nginx.conf` 복사를 시도하지만, 해당 파일이 프로젝트에 없음. Docker 빌드 시 오류 발생 가능.

### ⚠️ test_api.py 일부 테스트 실패 예상
`TestErrorHandling.test_internal_server_error`는 응답 `detail`에 `"Failed to fetch"` 포함을 확인하지만, 실제 응답은 `error_handler`를 거쳐 `{"error": {"code": ..., "message": ...}}` 형식임. `detail` 키가 없어 `KeyError` 발생 가능.

---

## 11. 빠른 시작 가이드

### Docker Compose 실행 (권장)

```bash
# 1. 환경 변수 설정
cp backend/.env.example backend/.env

# 2. 전체 서비스 시작
docker-compose up --build

# 접속
# 프론트엔드: http://localhost:3000
# 백엔드 API: http://localhost:8000
# API 문서: http://localhost:8000/docs
```

### 로컬 개발 환경

**백엔드**:
```bash
cd backend
python -m venv venv
source venv/bin/activate      # Windows: venv\Scripts\activate
pip install -r requirements.txt

# .env 파일 생성
cp .env.example .env

# 개발 서버 시작
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

**프론트엔드**:
```bash
# nginx 없이 간단히 확인 (Python 내장 서버)
cd frontend
python -m http.server 3000
# 또는 VS Code Live Server 사용
```

**테스트 실행**:
```bash
cd backend
pip install pytest pytest-asyncio httpx
pytest tests/ -v
```

### 실제 API 연결 전환

`frontend/js/app.js` 파일에서:
```javascript
// 변경 전
useMock: true,

// 변경 후
useMock: false,
```

또한 `api.js`의 `fetchStocks()` 매핑 코드에서 confidence 필드 수정 필요:
```javascript
// 변경 전
confidence: stock.confidence ?? null

// 변경 후
confidence: stock.indicators?.confidence ?? null
```