/**
 * API 호출 모듈
 * 백엔드 API와의 통신을 담당
 */

const API = (() => {
    // 기본 설정
    const BASE_URL = 'http://localhost:8000/api';
    const TIMEOUT = 10000;

    /**
     * Opinion 정규화 (한글 → 영문)
     * Components 의존성 없이 자체 구현
     */
    const OPINION_MAP = {
        '강력매수': 'strong_buy',
        '강매수': 'strong_buy',
        '매수': 'buy',
        '중립': 'neutral',
        'hold': 'neutral',
        '매도': 'sell',
        '강력매도': 'strong_sell',
        '강매도': 'strong_sell'
    };

    function normalizeOpinion(opinion) {
        if (!opinion) return 'neutral';
        const lower = opinion.toLowerCase();
        return OPINION_MAP[opinion] || OPINION_MAP[lower] || lower;
    }

    /**
     * HTTP 요청 래퍼
     * @param {string} endpoint - API 엔드포인트
     * @param {object} options - fetch 옵션
     * @returns {Promise<object>}
     */
    async function request(endpoint, options = {}) {
        const controller = new AbortController();
        const timeoutId = setTimeout(() => controller.abort(), TIMEOUT);

        try {
            const response = await fetch(`${BASE_URL}${endpoint}`, {
                ...options,
                signal: controller.signal,
                headers: {
                    'Content-Type': 'application/json',
                    ...options.headers,
                },
            });

            clearTimeout(timeoutId);

            if (!response.ok) {
                // 상세 에러 메시지 처리
                let errorMessage = `HTTP ${response.status}: ${response.statusText}`;
                try {
                    const errorBody = await response.json();
                    if (errorBody.detail) {
                        errorMessage = typeof errorBody.detail === 'string' 
                            ? errorBody.detail 
                            : JSON.stringify(errorBody.detail);
                    } else if (errorBody.message) {
                        errorMessage = errorBody.message;
                    }
                } catch (parseError) {
                    // JSON 파싱 실패 시 기본 메시지 유지
                }
                
                const error = new Error(errorMessage);
                error.status = response.status;
                error.statusText = response.statusText;
                throw error;
            }

            return await response.json();
        } catch (error) {
            clearTimeout(timeoutId);
            
            // 네트워크 오류 구분
            if (error.name === 'AbortError') {
                const timeoutError = new Error('요청 시간이 초과되었습니다. 네트워크 연결을 확인해주세요.');
                timeoutError.type = 'TIMEOUT';
                throw timeoutError;
            }
            
            if (error.name === 'TypeError' && error.message.includes('Failed to fetch')) {
                const networkError = new Error('서버에 연결할 수 없습니다. 네트워크 연결 또는 서버 상태를 확인해주세요.');
                networkError.type = 'NETWORK_ERROR';
                throw networkError;
            }
            
            // 이미 처리된 HTTP 에러는 그대로 전파
            if (error.status) {
                error.type = 'HTTP_ERROR';
            }
            
            throw error;
        }
    }

    /**
     * 주식 목록 조회
     * @param {string} market - 시장 코드 ('US' | 'KR')
     * @param {string} strategy - 전략 ID
     * @returns {Promise<Array>}
     */
    async function fetchStocks(market = 'US', strategy = 'default') {
        const params = new URLSearchParams({ market, strategy });
        const response = await request(`/stocks?${params}`);
        
        // 백엔드 응답 필드를 프론트엔드 형식으로 매핑
        if (response && response.stocks) {
            return response.stocks.map(stock => ({
                symbol: stock.symbol,
                name: stock.name,
                price: stock.current_price ?? 0,
                change: stock.change ?? 0,
                changePercent: stock.change_percent ?? 0,
                score: stock.indicators?.total_score ?? 0,
                opinion: normalizeOpinion(stock.indicators?.opinion),
                aiSummary: stock.ai_summary || '',
                // Mock/실제 API 정합성: 기본값 제공
                sparkline: stock.sparkline || [],
                rsi: stock.indicators?.rsi_14 ?? stock.rsi ?? null,
                confidence: stock.indicators?.confidence ?? null
            }));
        }
        return [];
    }

    /**
     * 주식 상세 조회
     * @param {string} symbol - 종목 코드
     * @returns {Promise<object>}
     */
    async function fetchStockDetail(symbol, market = 'US') {
        const params = new URLSearchParams({ market });
        // 상세 정보, 히스토리(차트), 분석 이력을 병렬로 요청
        const [detail, historyRes, analysisHistory] = await Promise.all([
            request(`/stocks/${encodeURIComponent(symbol)}?${params}`),
            request(`/stocks/${encodeURIComponent(symbol)}/history?${params}`).catch(() => null),
            request(`/stocks/${encodeURIComponent(symbol)}/analysis-history`).catch(() => [])
        ]);
        
        if (detail) {
            return {
                symbol: detail.symbol,
                name: detail.name,
                market: detail.market,
                price: detail.current_price ?? 0,
                change: detail.change ?? 0,
                changePercent: detail.change_percent ?? 0,
                score: detail.indicators?.total_score ?? 0,
                opinion: normalizeOpinion(detail.indicators?.opinion),
                indicators: detail.indicators,
                aiAnalysis: detail.ai_summary || '',
                priceHistory: historyRes?.history || [],
                analysisHistory: analysisHistory || [] // 과거 분석 이력 추가
            };
        }
        return null;
    }

    /**
     * 전략 목록 조회
     * @returns {Promise<Array>}
     */
    async function fetchStrategies() {
        return request('/strategies');
    }

    // Mock 데이터 (백엔드 미연결 시 사용)
    const mockStocks = [
        {
            symbol: 'AAPL',
            name: 'Apple Inc.',
            price: 178.52,
            change: 2.34,
            changePercent: 1.33,
            score: 82,
            opinion: 'strong_buy',
            aiSummary: 'RSI 과매도 구간 탈출, MACD 골든크로스 임박. 단기 상승 모멘텀 유효.',
            sparkline: [165, 168, 170, 172, 169, 171, 174, 176, 175, 178],
            rsi: 42,
            confidence: 4
        },
        {
            symbol: 'MSFT',
            name: 'Microsoft Corp.',
            price: 378.91,
            change: -1.23,
            changePercent: -0.32,
            score: 65,
            opinion: 'buy',
            aiSummary: '클라우드 성장 지속. 볼린저 밴드 중심선 지지 확인.',
            sparkline: [370, 375, 380, 382, 379, 381, 378, 376, 380, 379],
            rsi: 55,
            confidence: 3
        },
        {
            symbol: 'GOOGL',
            name: 'Alphabet Inc.',
            price: 141.80,
            change: 0.45,
            changePercent: 0.32,
            score: 50,
            opinion: 'neutral',
            aiSummary: '횡보 구간 진입. 거래량 감소로 관망 권고.',
            sparkline: [140, 141, 139, 142, 140, 141, 142, 141, 140, 142],
            rsi: 50,
            confidence: 2
        },
        {
            symbol: 'NVDA',
            name: 'NVIDIA Corp.',
            price: 875.28,
            change: 15.67,
            changePercent: 1.82,
            score: 91,
            opinion: 'strong_buy',
            aiSummary: 'AI 수혜주 강세 지속. 모든 기술지표 강세 신호.',
            sparkline: [820, 835, 850, 845, 860, 855, 870, 865, 880, 875],
            rsi: 72,
            confidence: 5
        },
        {
            symbol: 'TSLA',
            name: 'Tesla Inc.',
            price: 245.30,
            change: -8.45,
            changePercent: -3.33,
            score: 28,
            opinion: 'sell',
            aiSummary: 'RSI 과매수 후 하락 전환. 지지선 테스트 중.',
            sparkline: [270, 265, 260, 258, 255, 250, 252, 248, 246, 245],
            rsi: 28,
            confidence: 3
        }
    ];

    const mockDetail = {
        symbol: 'AAPL',
        name: 'Apple Inc.',
        price: 178.52,
        change: 2.34,
        changePercent: 1.33,
        score: 82,
        opinion: 'strong_buy',
        indicators: {
            rsi: { value: 42.5, signal: 'neutral' },
            macd: { value: 1.23, signal: 'bullish' },
            bb: { position: 'middle', signal: 'neutral' },
            ma20: { value: 175.30, signal: 'bullish' },
            volume: { ratio: 1.25, signal: 'bullish' }
        },
        aiAnalysis: 'Apple은 현재 RSI 42.5로 과매도 구간을 벗어났으며, MACD가 시그널선 상향 돌파를 앞두고 있습니다. 20일 이동평균선(175.30) 위에서 안정적으로 지지받고 있어 단기 상승 모멘텀이 유효합니다. 거래량도 평균 대비 25% 증가하여 매수세 유입이 확인됩니다. 목표가 185달러, 손절가 170달러를 제안합니다.'
    };

    /**
     * Mock 주식 목록 반환 (개발용)
     */
    async function fetchStocksMock(market = 'US') {
        await new Promise(resolve => setTimeout(resolve, 500));
        return mockStocks;
    }

    /**
     * 가격 추이 Mock 데이터 생성
     * @param {number} currentPrice - 현재가
     * @param {number} days - 일수
     * @returns {Array} [{date, close}, ...]
     */
    function generatePriceHistory(currentPrice, days) {
        const history = [];
        const today = new Date();
        let price = currentPrice * (0.85 + Math.random() * 0.1);

        for (let i = days - 1; i >= 0; i--) {
            const date = new Date(today);
            date.setDate(date.getDate() - i);
            const dateStr = `${date.getMonth() + 1}/${date.getDate()}`;
            
            const change = 1 + (Math.random() - 0.48) * 0.06;
            price = price * change;
            
            if (i === 0) {
                price = currentPrice;
            }

            history.push({
                date: dateStr,
                close: Math.round(price * 100) / 100
            });
        }

        return history;
    }

    /**
     * Mock 상세 정보 반환 (개발용)
     */
    async function fetchStockDetailMock(symbol) {
        await new Promise(resolve => setTimeout(resolve, 300));
        
        const stockInfo = mockStocks.find(s => s.symbol === symbol) || {
            symbol,
            name: '테스트 종목',
            price: 100.00,
            changePercent: 0
        };

        const priceHistory = generatePriceHistory(stockInfo.price, 30);

        return { 
            ...mockDetail, 
            ...stockInfo,
            symbol,
            priceHistory
        };
    }

    /**
     * 전략 저장
     * @param {object} strategy - 전략 설정 객체
     * @returns {Promise<object>}
     */
    async function saveStrategy(strategy) {
        return request('/strategies', {
            method: 'POST',
            body: JSON.stringify(strategy)
        });
    }

    /**
     * Mock 전략 저장 (개발용)
     * @param {object} strategy - 전략 설정 객체
     * @returns {Promise<object>}
     */
    async function saveStrategyMock(strategy) {
        await new Promise(resolve => setTimeout(resolve, 300));
        console.log('[Mock] 전략 저장:', strategy);
        return { success: true, message: '전략이 저장되었습니다.' };
    }

    return {
        fetchStocks,
        fetchStockDetail,
        fetchStrategies,
        // 개발용 Mock API
        fetchStocksMock,
        fetchStockDetailMock,
        saveStrategy,
        saveStrategyMock,
        // 설정
        setBaseUrl: (url) => { /* BASE_URL = url; */ }
    };
})();