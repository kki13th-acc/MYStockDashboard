/**
 * UI 컴포넌트 모듈
 * 재사용 가능한 UI 요소 렌더링 함수
 */

const Components = (() => {
    /**
     * 투자의견 코드를 한글 텍스트로 변환
     * 영문/한글 모두 지원
     */
    const opinionMap = {
        // 영문 키
        strong_buy: '강력매수',
        buy: '매수',
        neutral: '중립',
        sell: '매도',
        strong_sell: '강력매도',
        // 한글 키 (백엔드에서 한글로 올 경우)
        '강력매수': '강력매수',
        '매수': '매수',
        '중립': '중립',
        '매도': '매도',
        '강력매도': '강력매도'
    };

    /**
     * 한글 opinion을 영문 키로 정규화
     */
    function normalizeOpinion(opinion) {
        const korToEng = {
            '강력매수': 'strong_buy',
            '매수': 'buy',
            '중립': 'neutral',
            '매도': 'sell',
            '강력매도': 'strong_sell'
        };
        return korToEng[opinion] || opinion;
    }

    /**
     * 투자의견에 따른 CSS 클래스 반환
     * 영문/한글 모두 지원
     */
    function getOpinionClass(opinion) {
        const normalized = normalizeOpinion(opinion);
        const classMap = {
            strong_buy: 'opinion-strong-buy',
            buy: 'opinion-buy',
            neutral: 'opinion-neutral',
            sell: 'opinion-sell',
            strong_sell: 'opinion-strong-sell'
        };
        return classMap[normalized] || 'opinion-neutral';
    }

    /**
     * 점수에 따른 색상 반환
     */
    function getScoreColor(score) {
        if (score >= 80) return 'var(--color-strong-buy)';
        if (score >= 60) return 'var(--color-buy)';
        if (score >= 40) return 'var(--color-neutral)';
        if (score >= 20) return 'var(--color-sell)';
        return 'var(--color-strong-sell)';
    }

    /**
     * 등락률에 따른 CSS 클래스 반환
     */
    function getChangeClass(change) {
        if (change > 0) return 'change-positive';
        if (change < 0) return 'change-negative';
        return 'change-neutral';
    }

    /**
     * 숫자 포맷팅 (천 단위 구분)
     */
    function formatNumber(num, decimals = 2) {
        return num.toLocaleString('ko-KR', {
            minimumFractionDigits: decimals,
            maximumFractionDigits: decimals
        });
    }

    /**
     * 퍼센트 포맷팅
     */
    function formatPercent(num) {
        const sign = num > 0 ? '+' : '';
        return `${sign}${num.toFixed(2)}%`;
    }

    /**
     * Sparkline SVG 렌더링
     * @param {Array<number>} data - 가격 데이터 배열
     * @param {number} width - SVG 너비
     * @param {number} height - SVG 높이
     * @returns {string} SVG HTML 문자열
     */
    function renderSparkline(data, width = 80, height = 24) {
        if (!data || data.length < 2) {
            return `<svg class="sparkline" width="${width}" height="${height}"></svg>`;
        }

        const min = Math.min(...data);
        const max = Math.max(...data);
        const range = max - min || 1;
        const padding = 2;
        const innerHeight = height - padding * 2;
        const stepX = (width - padding * 2) / (data.length - 1);

        const points = data.map((val, i) => {
            const x = padding + i * stepX;
            const y = padding + innerHeight - ((val - min) / range) * innerHeight;
            return `${x},${y}`;
        }).join(' ');

        // 추세에 따른 색상 결정
        const trend = data[data.length - 1] >= data[0] ? 'up' : 'down';
        const strokeColor = trend === 'up' ? 'var(--color-strong-buy)' : 'var(--color-sell)';

        return `
            <svg class="sparkline" width="${width}" height="${height}" viewBox="0 0 ${width} ${height}">
                <polyline 
                    fill="none" 
                    stroke="${strokeColor}" 
                    stroke-width="1.5" 
                    stroke-linecap="round"
                    stroke-linejoin="round"
                    points="${points}"
                />
            </svg>
        `;
    }

    /**
     * RSI 프로그레스 바 렌더링
     * @param {number} rsi - RSI 값 (0-100)
     * @returns {string} HTML 문자열
     */
    function renderRsiBar(rsi) {
        if (rsi === undefined || rsi === null) {
            return '<span class="rsi-na">-</span>';
        }

        // RSI 구간별 색상
        let colorClass = 'rsi-neutral';
        if (rsi <= 30) colorClass = 'rsi-oversold';
        else if (rsi >= 70) colorClass = 'rsi-overbought';

        return `
            <div class="rsi-bar-container">
                <div class="rsi-bar">
                    <div class="rsi-bar-fill ${colorClass}" style="width: ${rsi}%;"></div>
                    <div class="rsi-marker" style="left: ${rsi}%;"></div>
                </div>
                <span class="rsi-value">${rsi}</span>
            </div>
        `;
    }

    /**
     * 신뢰도 도트 렌더링
     * @param {number} confidence - 신뢰도 (1-5)
     * @returns {string} HTML 문자열
     */
    function renderConfidenceDots(confidence) {
        const level = Math.max(1, Math.min(5, confidence || 0));
        let dots = '';
        for (let i = 1; i <= 5; i++) {
            const activeClass = i <= level ? 'active' : '';
            dots += `<span class="confidence-dot ${activeClass}"></span>`;
        }
        return `<div class="confidence-dots">${dots}</div>`;
    }

    /**
     * 테이블 행 렌더링
     * @param {object} stock - 주식 데이터
     * @returns {string} HTML 문자열
     */
    function renderTableRow(stock) {
        const changeClass = getChangeClass(stock.changePercent);
        const opinionClass = getOpinionClass(stock.opinion);
        const opinionText = opinionMap[stock.opinion] || stock.opinion;
        const scoreColor = getScoreColor(stock.score);
        // ai_summary 필드 처리 (snake_case/camelCase 모두 지원)
        const aiSummaryText = stock.aiSummary || stock.ai_summary || '-';

        return `
            <tr data-symbol="${stock.symbol}">
                <td><strong>${stock.symbol}</strong></td>
                <td>${stock.name}</td>
                <td class="cell-sparkline">${renderSparkline(stock.sparkline)}</td>
                <td>${formatNumber(stock.price)}</td>
                <td class="${changeClass}">${formatPercent(stock.changePercent)}</td>
                <td>
                    <div class="score-bar">
                        <span>${stock.score}</span>
                        <div class="score-bar-inner">
                            <div class="score-bar-fill" style="width: ${stock.score}%; background-color: ${scoreColor};"></div>
                        </div>
                    </div>
                </td>
                <td>${renderRsiBar(stock.rsi)}</td>
                <td><span class="opinion-badge ${opinionClass}">${opinionText}</span></td>
                <td>${renderConfidenceDots(stock.confidence)}</td>
                <td class="ai-summary">${aiSummaryText}</td>
            </tr>
        `;
    }

    /**
     * 주식 카드 렌더링 (그리드 뷰용)
     * @param {object} stock - 주식 데이터
     * @returns {string} HTML 문자열
     */
    function renderStockCard(stock) {
        const changeClass = getChangeClass(stock.changePercent);
        const opinionClass = getOpinionClass(stock.opinion);
        const opinionText = opinionMap[stock.opinion] || stock.opinion;
        const scoreColor = getScoreColor(stock.score);
        // ai_summary 필드 처리 (snake_case/camelCase 모두 지원)
        const aiSummaryText = stock.aiSummary || stock.ai_summary || '';

        return `
            <div class="stock-card" data-symbol="${stock.symbol}">
                <div class="stock-card-header">
                    <span class="stock-symbol">${stock.symbol}</span>
                    <span class="opinion-badge ${opinionClass}">${opinionText}</span>
                </div>
                <div class="stock-card-name">${stock.name}</div>
                <div class="stock-card-price">
                    <span class="price">${formatNumber(stock.price)}</span>
                    <span class="${changeClass}">${formatPercent(stock.changePercent)}</span>
                </div>
                <div class="stock-card-score">
                    <div class="score-bar">
                        <span>${stock.score}점</span>
                        <div class="score-bar-inner">
                            <div class="score-bar-fill" style="width: ${stock.score}%; background-color: ${scoreColor};"></div>
                        </div>
                    </div>
                </div>
                ${aiSummaryText ? `<div class="stock-card-summary">${aiSummaryText}</div>` : ''}
            </div>
        `;
    }

    /**
     * 드로어 상세 내용 렌더링
     * @param {object} detail - 상세 데이터
     * @returns {string} HTML 문자열
     */
    function renderDrawerContent(detail) {
        const changeClass = getChangeClass(detail.changePercent);
        const opinionClass = getOpinionClass(detail.opinion);
        const opinionText = opinionMap[detail.opinion] || detail.opinion;

        // 백엔드 평탄한 구조(rsi_14, macd 등)에 맞게 지표 렌더링
        const ind = detail.indicators || {};
        const indicatorsHtml = detail.indicators ? `
            <div class="detail-section">
                <h4>기술지표</h4>
                <div class="indicator-grid">
                    ${renderIndicatorFlat('RSI', ind.rsi_14, ind.rsi_signal)}
                    ${renderIndicatorFlat('MACD', ind.macd, ind.macd_trend)}
                    ${renderIndicatorFlat('볼린저', ind.bb_position, null)}
                    ${renderIndicatorFlat('MA20', ind.ma_20, ind.ma_trend)}
                    ${renderIndicatorFlat('거래량', ind.volume_ratio, null, true)}
                </div>
            </div>
        ` : '';

        // 면책조항 (API 응답 또는 기본값)
        const disclaimerText = detail.disclaimer || 
            '본 분석은 투자 참고용 정보이며, 투자 권유가 아닙니다. 투자 결정은 본인 책임입니다.';

        console.log('[DEBUG] Rendering drawer with detail:', detail);
        
        return `
            <div class="detail-section">
                <h4>기본 정보</h4>
                <div class="detail-row">
                    <span class="detail-label">현재가</span>
                    <span class="detail-value">${formatNumber(detail.price || 0)}</span>
                </div>
                <div class="detail-row">
                    <span class="detail-label">등락률</span>
                    <span class="detail-value ${changeClass}">${formatPercent(detail.changePercent || 0)}</span>
                </div>
                <div class="detail-row">
                    <span class="detail-label">종합점수</span>
                    <span class="detail-value">${detail.score || 0}점</span>
                </div>
                <div class="detail-row">
                    <span class="detail-label">투자의견</span>
                    <span class="opinion-badge ${opinionClass}">${opinionText}</span>
                </div>
            </div>

            ${indicatorsHtml}

            <!-- 과거 분석 이력 섹션 -->
            <div class="detail-section history-section">
                <h4>과거 분석 이력</h4>
                <div class="analysis-history-list">
                    ${detail.analysisHistory ? renderAnalysisHistory(detail.analysisHistory) : '<div class="empty-history">데이터를 불러올 수 없습니다.</div>'}
                </div>
            </div>
            
            ${detail.aiAnalysis ? `
                <div class="detail-section ai-section">
                    <h4>AI 분석</h4>
                    <div class="ai-analysis">${detail.aiAnalysis}</div>
                </div>
            ` : ''}
            <div class="detail-section disclaimer-section">
                <p class="analysis-disclaimer">⚠️ ${disclaimerText}</p>
            </div>
        `;
    }

    /**
     * 개별 지표 카드 렌더링 (평탄한 구조용)
     * @param {string} name - 지표 이름
     * @param {number|string} value - 지표 값
     * @param {string} signal - 신호 (과매수/과매도/상승/하락 등)
     * @param {boolean} isRatio - 비율 값 여부 (거래량 등)
     */
    function renderIndicatorFlat(name, value, signal, isRatio = false) {
        if (value === undefined || value === null) {
            return `
                <div class="indicator-item">
                    <div class="indicator-name">${name}</div>
                    <div class="indicator-value">-</div>
                </div>
            `;
        }
        
        // 값 포맷팅
        let displayValue;
        if (typeof value === 'number') {
            displayValue = isRatio ? `${formatNumber(value)}x` : formatNumber(value);
        } else {
            displayValue = value;
        }
        
        // 신호에 따른 색상 결정
        const signalColorMap = {
            // RSI 신호
            '과매수': 'var(--color-sell)',
            '과매도': 'var(--color-strong-buy)',
            '중립': 'var(--color-neutral)',
            // MACD/MA 추세
            '상승': 'var(--color-strong-buy)',
            '하락': 'var(--color-sell)',
            '정배열': 'var(--color-strong-buy)',
            '역배열': 'var(--color-sell)',
            // BB 위치
            '상단돌파': 'var(--color-sell)',
            '하단돌파': 'var(--color-strong-buy)',
            '밴드내': 'var(--color-neutral)'
        };
        const color = signal ? (signalColorMap[signal] || 'var(--text-primary)') : 'var(--text-primary)';

        return `
            <div class="indicator-item">
                <div class="indicator-name">${name}</div>
                <div class="indicator-value" style="color: ${color};">${displayValue}</div>
            </div>
        `;
    }

    /**
     * 개별 지표 카드 렌더링 (레거시 중첩 구조용 - 하위 호환)
     */
    function renderIndicator(name, data) {
        if (!data) return '';
        
        const value = data.value !== undefined 
            ? (typeof data.value === 'number' ? formatNumber(data.value) : data.value)
            : (data.position || data.ratio || '-');
        
        const signalColors = {
            bullish: 'var(--color-strong-buy)',
            neutral: 'var(--color-neutral)',
            bearish: 'var(--color-sell)'
        };
        const color = signalColors[data.signal] || 'var(--text-primary)';

        return `
            <div class="indicator-item">
                <div class="indicator-name">${name}</div>
                <div class="indicator-value" style="color: ${color};">${value}</div>
            </div>
        `;
    }

    /**
     * 투자의견 분포 통계 카드 렌더링
     * @param {Array} stocks - 주식 데이터 배열
     * @returns {string} HTML 문자열
     */
    function renderSummaryCards(stocks) {
        // 투자의견별 카운트 집계
        const counts = {
            strong_buy: 0,
            buy: 0,
            neutral: 0,
            sell: 0,
            strong_sell: 0
        };

        stocks.forEach(stock => {
            const normalized = normalizeOpinion(stock.opinion);
            if (counts.hasOwnProperty(normalized)) {
                counts[normalized]++;
            }
        });

        const cards = [
            { key: 'strong_buy', label: '강력매수', cssClass: 'strong-buy' },
            { key: 'buy', label: '매수', cssClass: 'buy' },
            { key: 'neutral', label: '중립', cssClass: 'neutral' },
            { key: 'sell', label: '매도', cssClass: 'sell' },
            { key: 'strong_sell', label: '강력매도', cssClass: 'strong-sell' }
        ];

        return cards.map(card => `
            <div class="summary-card ${card.cssClass}">
                <span class="summary-card-count">${counts[card.key]}</span>
                <span class="summary-card-label">${card.label}</span>
            </div>
        `).join('');
    }

    /**
     * 주식 목록 필터링
     * @param {Array} stocks - 전체 주식 데이터 배열
     * @param {string} searchQuery - 검색어 (종목명/코드)
     * @param {string} opinionFilter - 투자의견 필터 ('all' 또는 특정 의견)
     * @returns {Array} 필터링된 주식 배열
     */
    function filterStocks(stocks, searchQuery = '', opinionFilter = 'all') {
        let filtered = stocks;

        // 검색어 필터링
        if (searchQuery.trim()) {
            const query = searchQuery.toLowerCase().trim();
            filtered = filtered.filter(stock => 
                stock.symbol.toLowerCase().includes(query) ||
                stock.name.toLowerCase().includes(query)
            );
        }

        // 투자의견 필터링
        if (opinionFilter !== 'all') {
            filtered = filtered.filter(stock => {
                const normalized = normalizeOpinion(stock.opinion);
                return normalized === opinionFilter;
            });
        }

        return filtered;
    }

    // Chart.js 인스턴스 저장
    let priceChartInstance = null;

    /**
     * 가격 추이 차트 렌더링
     * @param {string} canvasId - 캔버스 요소 ID
     * @param {Array} priceHistory - 가격 데이터 배열 [{date, close}, ...]
     * @returns {Chart|null} Chart.js 인스턴스
     */
    function renderPriceChart(canvasId, priceHistory) {
        const canvas = document.getElementById(canvasId);
        if (!canvas) return null;

        // 기존 차트 인스턴스 파괴
        if (priceChartInstance) {
            priceChartInstance.destroy();
            priceChartInstance = null;
        }

        if (!priceHistory || priceHistory.length === 0) {
            return null;
        }

        const ctx = canvas.getContext('2d');

        // 추세 판단 (상승/하락)
        const firstPrice = priceHistory[0].close;
        const lastPrice = priceHistory[priceHistory.length - 1].close;
        const isUptrend = lastPrice >= firstPrice;
        const lineColor = isUptrend ? 'rgb(0, 210, 106)' : 'rgb(255, 107, 107)';
        const gradientUp = ctx.createLinearGradient(0, 0, 0, 180);
        gradientUp.addColorStop(0, isUptrend ? 'rgba(0, 210, 106, 0.3)' : 'rgba(255, 107, 107, 0.3)');
        gradientUp.addColorStop(1, 'rgba(0, 0, 0, 0)');

        const labels = priceHistory.map(d => d.date);
        const data = priceHistory.map(d => d.close);

        priceChartInstance = new Chart(ctx, {
            type: 'line',
            data: {
                labels: labels,
                datasets: [{
                    label: '종가',
                    data: data,
                    borderColor: lineColor,
                    borderWidth: 2,
                    backgroundColor: gradientUp,
                    fill: true,
                    tension: 0.3,
                    pointRadius: 0,
                    pointHoverRadius: 4,
                    pointHoverBackgroundColor: lineColor,
                    pointHoverBorderColor: '#fff',
                    pointHoverBorderWidth: 2
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                interaction: {
                    intersect: false,
                    mode: 'index'
                },
                plugins: {
                    legend: {
                        display: false
                    },
                    tooltip: {
                        backgroundColor: 'rgba(26, 26, 46, 0.95)',
                        titleColor: '#e8e8e8',
                        bodyColor: '#e8e8e8',
                        borderColor: 'rgba(74, 144, 217, 0.5)',
                        borderWidth: 1,
                        padding: 10,
                        displayColors: false,
                        callbacks: {
                            label: function(context) {
                                return `₩${context.parsed.y.toLocaleString()}`;
                            }
                        }
                    }
                },
                scales: {
                    x: {
                        display: true,
                        grid: {
                            display: false
                        },
                        ticks: {
                            color: '#6c6c6c',
                            font: { size: 10 },
                            maxTicksLimit: 6
                        }
                    },
                    y: {
                        display: true,
                        position: 'right',
                        grid: {
                            color: 'rgba(42, 42, 64, 0.5)',
                            drawBorder: false
                        },
                        ticks: {
                            color: '#6c6c6c',
                            font: { size: 10 },
                            callback: function(value) {
                                return value.toLocaleString();
                            }
                        }
                    }
                }
            }
        });

        return priceChartInstance;
    }

    /**
     * 차트 인스턴스 파괴
     */
    function destroyPriceChart() {
        if (priceChartInstance) {
            priceChartInstance.destroy();
            priceChartInstance = null;
        }
    }

    /**
     * 기본 전략 템플릿
     */
    const defaultStrategyTemplate = {
        name: "custom_strategy",
        description: "사용자 정의 전략",
        weights: {
            technical: 0.4,
            fundamental: 0.3,
            sentiment: 0.3
        },
        thresholds: {
            rsi_oversold: 30,
            rsi_overbought: 70,
            score_strong_buy: 80,
            score_buy: 60,
            score_neutral: 40,
            score_sell: 20
        },
        filters: {
            min_volume: 100000,
            min_market_cap: 1000000000,
            exclude_sectors: []
        }
    };

    /**
     * 전략 Modal 열기
     * @param {object} currentStrategy - 현재 전략 설정
     */
    function openStrategyModal(currentStrategy = null) {
        const modal = document.getElementById('strategy-modal');
        const textarea = document.getElementById('strategy-json');
        const errorDiv = document.getElementById('json-error');
        
        if (!modal || !textarea) return;

        // 현재 전략 또는 기본 템플릿으로 초기화
        const strategy = currentStrategy || defaultStrategyTemplate;
        textarea.value = JSON.stringify(strategy, null, 2);
        
        // 에러 초기화
        if (errorDiv) {
            errorDiv.classList.add('hidden');
            errorDiv.textContent = '';
        }

        modal.classList.remove('hidden');
    }

    /**
     * 전략 Modal 닫기
     */
    function closeStrategyModal() {
        const modal = document.getElementById('strategy-modal');
        if (modal) {
            modal.classList.add('hidden');
        }
    }

    /**
     * 전략 JSON 유효성 검사
     * @param {string} jsonString - JSON 문자열
     * @returns {object|null} 파싱된 객체 또는 null
     */
    function validateStrategyJson(jsonString) {
        try {
            const parsed = JSON.parse(jsonString);
            // 기본 구조 검증
            if (typeof parsed !== 'object' || parsed === null) {
                throw new Error('전략은 객체 형식이어야 합니다.');
            }
            return { valid: true, data: parsed };
        } catch (e) {
            return { valid: false, error: e.message };
        }
    }

    /**
     * 기본 전략 템플릿 반환
     */
    function getDefaultStrategyTemplate() {
        return JSON.parse(JSON.stringify(defaultStrategyTemplate));
    }

    /**
     * 과거 분석 이력 리스트 렌더링
     * @param {Array} history - 분석 이력 배열
     * @returns {string} HTML
     */
    function renderAnalysisHistory(history) {
        if (!history || history.length === 0) {
            return '<div class="empty-history">이전 분석 기록이 없습니다.</div>';
        }

        return history.map(item => {
            const date = new Date(item.created_at).toLocaleString('ko-KR', {
                month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit'
            });
            const scoreClass = item.total_score >= 70 ? 'positive' : (item.total_score <= 40 ? 'negative' : '');
            
            return `
                <div class="history-item">
                    <div class="history-time">${date}</div>
                    <div class="history-info">
                        <span class="history-score ${scoreClass}">${item.total_score}점</span>
                        <span class="history-opinion">${item.opinion}</span>
                    </div>
                </div>
            `;
        }).join('');
    }

    return {
        renderTableRow,
        renderStockCard,
        renderDrawerContent,
        renderSummaryCards,
        filterStocks,
        normalizeOpinion,
        formatNumber,
        formatPercent,
        getChangeClass,
        getOpinionClass,
        getScoreColor,
        renderSparkline,
        renderRsiBar,
        renderConfidenceDots,
        renderPriceChart,
        destroyPriceChart,
        openStrategyModal,
        closeStrategyModal,
        validateStrategyJson,
        getDefaultStrategyTemplate
    };
})();