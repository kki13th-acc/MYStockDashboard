/**
 * 메인 앱 로직
 * 이벤트 핸들링 및 상태 관리
 */

const App = (() => {
    // 상태
    let state = {
        market: 'US',
        strategy: 'default',
        stocks: [],
        filteredStocks: [],
        selectedSymbol: null,
        isLoading: false,
        useMock: false,  // 개발 모드: 실제 API 사용
        searchQuery: '',
        opinionFilter: 'all',
        sortKey: null,
        sortDirection: 'asc',
        customStrategy: null  // 사용자 정의 전략
    };

    // DOM 요소 캐시
    const elements = {};

    /**
     * 초기화
     */
    function init() {
        cacheElements();
        bindEvents();
        loadStocks();
    }

    /**
     * DOM 요소 캐싱
     */
    function cacheElements() {
        elements.summaryCards = document.getElementById('summary-cards');
        elements.tbody = document.getElementById('stocks-tbody');
        elements.thead = document.querySelector('#stocks-table thead');
        elements.loading = document.getElementById('loading');
        elements.emptyState = document.getElementById('empty-state');
        elements.drawer = document.getElementById('drawer');
        elements.drawerTitle = document.getElementById('drawer-title');
        elements.drawerContent = document.getElementById('drawer-content');
        elements.drawerClose = document.getElementById('drawer-close');
        elements.strategySelect = document.getElementById('strategy');
        elements.refreshBtn = document.getElementById('refresh-btn');
        elements.marketBtns = document.querySelectorAll('.market-btn');
        elements.updateTime = document.querySelector('.update-time');
        elements.searchInput = document.getElementById('search-input');
        elements.filterBtns = document.querySelectorAll('.filter-btn');
        elements.sortHeaders = document.querySelectorAll('#stocks-table th[data-sort]');
        // Modal 관련
        elements.strategyEditBtn = document.getElementById('strategy-edit-btn');
        elements.strategyModal = document.getElementById('strategy-modal');
        elements.strategyJson = document.getElementById('strategy-json');
        elements.jsonError = document.getElementById('json-error');
        elements.modalCloseBtn = document.getElementById('modal-close-btn');
        elements.modalCancelBtn = document.getElementById('modal-cancel-btn');
        elements.modalSaveBtn = document.getElementById('modal-save-btn');
    }

    /**
     * 이벤트 바인딩
     */
    function bindEvents() {
        // 시장 선택
        elements.marketBtns.forEach(btn => {
            btn.addEventListener('click', () => {
                const market = btn.dataset.market;
                if (market !== state.market) {
                    state.market = market;
                    updateMarketButtons();
                    loadStocks();
                }
            });
        });

        // 전략 선택
        elements.strategySelect.addEventListener('change', (e) => {
            state.strategy = e.target.value;
            loadStocks();
        });

        // 새로고침
        elements.refreshBtn.addEventListener('click', () => {
            loadStocks();
        });

        // 테이블 행 클릭 (이벤트 위임)
        elements.tbody.addEventListener('click', (e) => {
            const row = e.target.closest('tr');
            if (row && row.dataset.symbol) {
                selectStock(row.dataset.symbol);
            }
        });

        // 드로어 닫기
        elements.drawerClose.addEventListener('click', closeDrawer);

        // ESC 키로 드로어 닫기
        document.addEventListener('keydown', (e) => {
            if (e.key === 'Escape' && elements.drawer.classList.contains('open')) {
                closeDrawer();
            }
        });

        // 검색 입력
        if (elements.searchInput) {
            elements.searchInput.addEventListener('input', (e) => {
                state.searchQuery = e.target.value;
                applyFilters();
            });
        }

        // 필터 버튼
        elements.filterBtns.forEach(btn => {
            btn.addEventListener('click', () => {
                state.opinionFilter = btn.dataset.filter;
                updateFilterButtons();
                applyFilters();
            });
        });

        // 정렬 헤더 클릭
        elements.sortHeaders.forEach(th => {
            th.addEventListener('click', () => {
                const key = th.dataset.sort;
                handleSort(key);
            });
        });

        // 전략 편집 모달 이벤트
        if (elements.strategyEditBtn) {
            elements.strategyEditBtn.addEventListener('click', openStrategyModal);
        }
        if (elements.modalCloseBtn) {
            elements.modalCloseBtn.addEventListener('click', closeStrategyModal);
        }
        if (elements.modalCancelBtn) {
            elements.modalCancelBtn.addEventListener('click', closeStrategyModal);
        }
        if (elements.modalSaveBtn) {
            elements.modalSaveBtn.addEventListener('click', saveStrategy);
        }
        // 모달 오버레이 클릭 시 닫기
        if (elements.strategyModal) {
            elements.strategyModal.addEventListener('click', (e) => {
                if (e.target === elements.strategyModal) {
                    closeStrategyModal();
                }
            });
        }
        // JSON 입력 실시간 유효성 검사
        if (elements.strategyJson) {
            elements.strategyJson.addEventListener('input', validateJsonInput);
        }
    }

    /**
     * 전략 Modal 열기
     */
    function openStrategyModal() {
        // 저장된 전략 또는 기본 템플릿 로드
        const savedStrategy = loadStrategyFromStorage();
        Components.openStrategyModal(savedStrategy || state.customStrategy);
    }

    /**
     * 전략 Modal 닫기
     */
    function closeStrategyModal() {
        Components.closeStrategyModal();
        clearJsonError();
    }

    /**
     * JSON 입력 실시간 유효성 검사
     */
    function validateJsonInput() {
        const result = Components.validateStrategyJson(elements.strategyJson.value);
        if (result.valid) {
            clearJsonError();
        } else {
            showJsonError(result.error);
        }
    }

    /**
     * JSON 에러 표시
     */
    function showJsonError(message) {
        if (elements.jsonError) {
            elements.jsonError.textContent = `⚠️ ${message}`;
            elements.jsonError.classList.remove('hidden');
        }
        if (elements.modalSaveBtn) {
            elements.modalSaveBtn.disabled = true;
        }
    }

    /**
     * JSON 에러 제거
     */
    function clearJsonError() {
        if (elements.jsonError) {
            elements.jsonError.classList.add('hidden');
            elements.jsonError.textContent = '';
        }
        if (elements.modalSaveBtn) {
            elements.modalSaveBtn.disabled = false;
        }
    }

    /**
     * 전략 저장
     */
    async function saveStrategy() {
        const jsonValue = elements.strategyJson.value;
        const result = Components.validateStrategyJson(jsonValue);
        
        if (!result.valid) {
            showJsonError(result.error);
            return;
        }

        state.customStrategy = result.data;
        
        // 로컬 스토리지에 저장
        saveStrategyToStorage(result.data);
        
        // API 호출 (Mock 모드에서는 스킵)
        if (!state.useMock) {
            try {
                await API.saveStrategy(result.data);
            } catch (error) {
                console.error('Failed to save strategy to server:', error);
            }
        }

        closeStrategyModal();
        
        // 전략 변경 후 데이터 리로드
        loadStocks();
    }

    /**
     * 로컬 스토리지에 전략 저장
     */
    function saveStrategyToStorage(strategy) {
        try {
            localStorage.setItem('stockl_custom_strategy', JSON.stringify(strategy));
        } catch (e) {
            console.warn('Failed to save strategy to localStorage:', e);
        }
    }

    /**
     * 로컬 스토리지에서 전략 로드
     */
    function loadStrategyFromStorage() {
        try {
            const saved = localStorage.getItem('stockl_custom_strategy');
            return saved ? JSON.parse(saved) : null;
        } catch (e) {
            console.warn('Failed to load strategy from localStorage:', e);
            return null;
        }
    }

    /**
     * 시장 버튼 상태 업데이트
     */
    function updateMarketButtons() {
        elements.marketBtns.forEach(btn => {
            btn.classList.toggle('active', btn.dataset.market === state.market);
        });
    }

    /**
     * 필터 버튼 상태 업데이트
     */
    function updateFilterButtons() {
        elements.filterBtns.forEach(btn => {
            btn.classList.toggle('active', btn.dataset.filter === state.opinionFilter);
        });
    }

    /**
     * 필터 적용 및 테이블 갱신
     */
    function applyFilters() {
        state.filteredStocks = Components.filterStocks(
            state.stocks,
            state.searchQuery,
            state.opinionFilter
        );
        // 정렬이 활성화되어 있으면 적용
        if (state.sortKey) {
            sortStocks();
        }
        renderTable();
    }

    /**
     * 정렬 처리
     */
    function handleSort(key) {
        // 같은 키 클릭 시 방향 토글
        if (state.sortKey === key) {
            state.sortDirection = state.sortDirection === 'asc' ? 'desc' : 'asc';
        } else {
            state.sortKey = key;
            state.sortDirection = 'asc';
        }
        updateSortHeaders();
        sortStocks();
        renderTable();
    }

    /**
     * 정렬 헤더 UI 업데이트
     */
    function updateSortHeaders() {
        elements.sortHeaders.forEach(th => {
            th.classList.remove('sort-asc', 'sort-desc');
            if (th.dataset.sort === state.sortKey) {
                th.classList.add(state.sortDirection === 'asc' ? 'sort-asc' : 'sort-desc');
            }
        });
    }

    /**
     * 주식 목록 정렬
     */
    function sortStocks() {
        if (!state.sortKey) return;

        const key = state.sortKey;
        const dir = state.sortDirection === 'asc' ? 1 : -1;

        // 유효한 정렬 키 목록 (실제 데이터 필드명)
        const validSortKeys = ['symbol', 'name', 'price', 'change', 'changePercent', 'score', 'opinion'];
        
        // 정렬 키가 유효하지 않으면 무시
        if (!validSortKeys.includes(key)) {
            console.warn(`Invalid sort key: ${key}`);
            return;
        }

        // opinion 정렬 순서 맵
        const opinionOrder = {
            'strong_buy': 5, '강력매수': 5,
            'buy': 4, '매수': 4,
            'neutral': 3, '중립': 3, 'hold': 3,
            'sell': 2, '매도': 2,
            'strong_sell': 1, '강력매도': 1
        };

        state.filteredStocks.sort((a, b) => {
            let valA = a[key];
            let valB = b[key];

            // opinion 특수 처리
            if (key === 'opinion') {
                valA = opinionOrder[valA] || 0;
                valB = opinionOrder[valB] || 0;
            }

            // 문자열 비교
            if (typeof valA === 'string' && typeof valB === 'string') {
                return dir * valA.localeCompare(valB, 'ko');
            }

            // 숫자 비교 (null/undefined 처리)
            valA = valA ?? -Infinity;
            valB = valB ?? -Infinity;
            return dir * (valA - valB);
        });
    }

    /**
     * 주식 목록 로드
     */
    async function loadStocks() {
        if (state.isLoading) return;

        state.isLoading = true;
        showLoading(true);

        try {
            // Mock 또는 실제 API 호출
            const fetchFn = state.useMock ? API.fetchStocksMock : API.fetchStocks;
            state.stocks = await fetchFn(state.market, state.strategy);
            state.filteredStocks = Components.filterStocks(
                state.stocks,
                state.searchQuery,
                state.opinionFilter
            );
            renderSummaryCards();
            renderTable();
            updateTimestamp();
        } catch (error) {
            console.error('Failed to load stocks:', error);
            showError(error.message);
        } finally {
            state.isLoading = false;
            showLoading(false);
        }
    }

    /**
     * 통계 카드 렌더링
     */
    function renderSummaryCards() {
        if (elements.summaryCards) {
            elements.summaryCards.innerHTML = Components.renderSummaryCards(state.stocks);
        }
    }

    /**
     * 테이블 렌더링
     */
    function renderTable() {
        if (state.filteredStocks.length === 0) {
            elements.tbody.innerHTML = '';
            elements.emptyState.textContent = state.stocks.length === 0 
                ? '데이터가 없습니다.' 
                : '검색 결과가 없습니다.';
            elements.emptyState.classList.remove('hidden');
            return;
        }

        elements.emptyState.classList.add('hidden');
        elements.tbody.innerHTML = state.filteredStocks
            .map(stock => Components.renderTableRow(stock))
            .join('');

        // 선택된 행 복원
        if (state.selectedSymbol) {
            const selectedRow = elements.tbody.querySelector(`tr[data-symbol="${state.selectedSymbol}"]`);
            if (selectedRow) {
                selectedRow.classList.add('selected');
            }
        }
    }

    /**
     * 종목 선택
     */
    async function selectStock(symbol) {
        // 이전 선택 해제
        const prevSelected = elements.tbody.querySelector('tr.selected');
        if (prevSelected) {
            prevSelected.classList.remove('selected');
        }

        // 새 선택
        state.selectedSymbol = symbol;
        const row = elements.tbody.querySelector(`tr[data-symbol="${symbol}"]`);
        if (row) {
            row.classList.add('selected');
        }

        // 드로어 열기 및 상세 정보 로드
        openDrawer();
        elements.drawerContent.innerHTML = '<p class="placeholder">로딩 중...</p>';
        Components.destroyPriceChart();

        try {
            const fetchFn = state.useMock ? API.fetchStockDetailMock : API.fetchStockDetail;
            const detail = await fetchFn(symbol, state.market);
            elements.drawerTitle.textContent = `${detail.symbol} - ${detail.name}`;
            elements.drawerContent.innerHTML = Components.renderDrawerContent(detail);
            
            // 가격 추이 차트 렌더링
            if (detail.priceHistory && detail.priceHistory.length > 0) {
                Components.renderPriceChart('price-chart', detail.priceHistory);
            }
        } catch (error) {
            console.error('Failed to load stock detail:', error);
            elements.drawerContent.innerHTML = `<p class="placeholder">상세 정보를 불러올 수 없습니다.</p>`;
        }
    }

    /**
     * 드로어 열기
     */
    function openDrawer() {
        elements.drawer.classList.add('open');
    }

    /**
     * 드로어 닫기
     */
    function closeDrawer() {
        elements.drawer.classList.remove('open');
        state.selectedSymbol = null;
        Components.destroyPriceChart();
        
        const selectedRow = elements.tbody.querySelector('tr.selected');
        if (selectedRow) {
            selectedRow.classList.remove('selected');
        }
    }

    /**
     * 로딩 표시
     */
    function showLoading(show) {
        elements.loading.classList.toggle('hidden', !show);
        if (show) {
            elements.emptyState.classList.add('hidden');
        }
    }

    /**
     * 에러 표시
     */
    function showError(message) {
        elements.tbody.innerHTML = '';
        elements.emptyState.textContent = `오류: ${message}`;
        elements.emptyState.classList.remove('hidden');
    }

    /**
     * 업데이트 시각 표시
     */
    function updateTimestamp() {
        const now = new Date();
        const timeStr = now.toLocaleTimeString('ko-KR', { hour: '2-digit', minute: '2-digit' });
        if (elements.updateTime) {
            elements.updateTime.textContent = `최종 업데이트: ${timeStr}`;
        }
    }

    // DOM 로드 완료 시 초기화
    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', init);
    } else {
        init();
    }

    // Public API
    return {
        getState: () => ({ ...state }),
        refresh: loadStocks,
        setMockMode: (useMock) => { state.useMock = useMock; }
    };
})();