import pytest
import pandas as pd
import numpy as np
from datetime import datetime
from unittest.mock import AsyncMock, patch, MagicMock

from app.services.data_collector import DataCollector
from app.models.schemas import StockData, IndicatorResult, InvestmentOpinion


class TestDataCollectorSymbols:
    """기본 종목 리스트 테스트"""
    
    def test_get_default_us_symbols(self):
        """미국 기본 종목 리스트"""
        collector = DataCollector()
        symbols = collector.get_default_symbols("US")
        
        assert len(symbols) == 10
        assert "AAPL" in symbols
        assert "MSFT" in symbols
        assert "NVDA" in symbols
    
    def test_get_default_kr_symbols(self):
        """한국 기본 종목 리스트"""
        collector = DataCollector()
        symbols = collector.get_default_symbols("KR")
        
        assert len(symbols) == 10
        assert "005930" in symbols  # 삼성전자
        assert "000660" in symbols  # SK하이닉스
    
    def test_get_default_symbols_case_insensitive(self):
        """시장 구분 대소문자 무관"""
        collector = DataCollector()
        
        assert collector.get_default_symbols("us") == collector.get_default_symbols("US")
        assert collector.get_default_symbols("kr") == collector.get_default_symbols("KR")


class TestDataCollectorCleanData:
    """데이터 정제 테스트"""
    
    @pytest.fixture
    def collector(self):
        return DataCollector()
    
    @pytest.fixture
    def raw_df(self):
        """정제 전 원시 데이터"""
        dates = pd.date_range(end=datetime.now(), periods=10, freq='D')
        return pd.DataFrame({
            'Open': [100, 101, 102, 103, 104, 105, 106, 107, 108, 109],
            'High': [101, 102, 103, 104, 105, 106, 107, 108, 109, 110],
            'Low': [99, 100, 101, 102, 103, 104, 105, 106, 107, 108],
            'Close': [100.5, 101.5, 102.5, 103.5, 104.5, 105.5, 106.5, 107.5, 108.5, 109.5],
            'Volume': [1000000] * 10
        }, index=dates)
    
    def test_clean_data_column_normalization(self, collector, raw_df):
        """컬럼명 정규화"""
        # 소문자 컬럼명으로 변경
        raw_df.columns = ['open', 'high', 'low', 'close', 'volume']
        
        cleaned = collector._clean_data(raw_df, "US")
        
        assert 'Open' in cleaned.columns
        assert 'Close' in cleaned.columns
    
    def test_clean_data_nan_handling(self, collector):
        """NaN 값 처리"""
        dates = pd.date_range(end=datetime.now(), periods=5, freq='D')
        df_with_nan = pd.DataFrame({
            'Open': [100, np.nan, 102, 103, 104],
            'High': [101, 102, np.nan, 104, 105],
            'Low': [99, 100, 101, np.nan, 103],
            'Close': [100.5, 101.5, 102.5, 103.5, 104.5],
            'Volume': [1000000] * 5
        }, index=dates)
        
        cleaned = collector._clean_data(df_with_nan, "US")
        
        # NaN이 채워졌는지 확인
        assert not cleaned['Open'].isna().any()
        assert not cleaned['High'].isna().any()
    
    def test_remove_outliers_kr_market(self, collector):
        """한국 시장 이상치 제거 (±35%)"""
        dates = pd.date_range(end=datetime.now(), periods=5, freq='D')
        df = pd.DataFrame({
            'Open': [100, 100, 100, 100, 100],
            'High': [100, 100, 100, 100, 100],
            'Low': [100, 100, 100, 100, 100],
            'Close': [100, 150, 100, 100, 100],  # 50% 급등 (이상치)
            'Volume': [1000000] * 5
        }, index=dates)
        
        cleaned = collector._remove_outliers(df, "KR")
        
        # 50% 변동은 35% 임계값 초과이므로 제거됨
        assert len(cleaned) < 5
    
    def test_remove_outliers_us_market(self, collector):
        """미국 시장 이상치 제거 (±55%)"""
        dates = pd.date_range(end=datetime.now(), periods=5, freq='D')
        df = pd.DataFrame({
            'Open': [100, 100, 100, 100, 100],
            'High': [100, 100, 100, 100, 100],
            'Low': [100, 100, 100, 100, 100],
            'Close': [100, 140, 100, 100, 100],  # 40% 급등
            'Volume': [1000000] * 5
        }, index=dates)
        
        cleaned = collector._remove_outliers(df, "US")
        
        # 40%는 55% 임계값 이내이므로 유지됨
        assert len(cleaned) == 5


class TestDataCollectorStockName:
    """종목명 조회 테스트"""
    
    def test_get_stock_name_us(self):
        """미국 종목명 조회"""
        collector = DataCollector()
        
        assert collector._get_stock_name("AAPL", "US") == "Apple"
        assert collector._get_stock_name("MSFT", "US") == "Microsoft"
    
    def test_get_stock_name_kr(self):
        """한국 종목명 조회"""
        collector = DataCollector()
        
        assert collector._get_stock_name("005930", "KR") == "삼성전자"
        assert collector._get_stock_name("000660", "KR") == "SK하이닉스"
    
    def test_get_stock_name_unknown(self):
        """알 수 없는 종목 = 심볼 반환"""
        collector = DataCollector()
        
        assert collector._get_stock_name("UNKNOWN", "US") == "UNKNOWN"


class TestInvestmentOpinionLogic:
    """투자의견 생성 로직 테스트"""
    
    def test_opinion_from_high_score(self):
        """높은 점수 → 강매수"""
        from app.utils.indicators import ScoreCalculator
        
        opinion = ScoreCalculator.get_opinion(85)
        assert opinion == InvestmentOpinion.STRONG_BUY
    
    def test_opinion_from_low_score(self):
        """낮은 점수 → 강매도"""
        from app.utils.indicators import ScoreCalculator
        
        opinion = ScoreCalculator.get_opinion(10)
        assert opinion == InvestmentOpinion.STRONG_SELL
    
    def test_opinion_boundary_values(self):
        """경계값 테스트"""
        from app.utils.indicators import ScoreCalculator
        
        # 경계값 정확히 테스트
        assert ScoreCalculator.get_opinion(80) == InvestmentOpinion.STRONG_BUY
        assert ScoreCalculator.get_opinion(79.9) == InvestmentOpinion.BUY
        assert ScoreCalculator.get_opinion(60) == InvestmentOpinion.BUY
        assert ScoreCalculator.get_opinion(59.9) == InvestmentOpinion.HOLD
        assert ScoreCalculator.get_opinion(40) == InvestmentOpinion.HOLD
        assert ScoreCalculator.get_opinion(39.9) == InvestmentOpinion.SELL
        assert ScoreCalculator.get_opinion(20) == InvestmentOpinion.SELL
        assert ScoreCalculator.get_opinion(19.9) == InvestmentOpinion.STRONG_SELL


class TestSignalStrengthCalculation:
    """신호 강도 계산 테스트"""
    
    def test_rsi_signal_strength(self):
        """RSI 신호 강도"""
        from app.utils.indicators import _get_rsi_signal
        
        assert _get_rsi_signal(75) == "과매수"
        assert _get_rsi_signal(25) == "과매도"
        assert _get_rsi_signal(50) == "중립"
    
    def test_bollinger_position_signal(self):
        """볼린저 밴드 위치 신호"""
        from app.utils.indicators import _get_bb_position
        
        assert _get_bb_position(110, 105, 95) == "상단돌파"
        assert _get_bb_position(90, 105, 95) == "하단돌파"
        assert _get_bb_position(100, 105, 95) == "밴드내"
    
    def test_ma_trend_signal(self):
        """이동평균 추세 신호"""
        from app.utils.indicators import _get_ma_trend
        
        assert _get_ma_trend(110, 100, 90) == "정배열"
        assert _get_ma_trend(90, 100, 110) == "역배열"
        assert _get_ma_trend(100, 110, 90) == "혼조"


class TestDataCollectorAsync:
    """비동기 데이터 수집 테스트 (Mock 사용)"""
    
    @pytest.fixture
    def mock_df(self):
        """Mock DataFrame"""
        dates = pd.date_range(end=datetime.now(), periods=50, freq='D')
        np.random.seed(42)
        close = 100 + np.cumsum(np.random.randn(50))
        
        return pd.DataFrame({
            'Open': close - 0.5,
            'High': close + 1,
            'Low': close - 1,
            'Close': close,
            'Volume': [1000000] * 50
        }, index=dates)
    
    @pytest.mark.asyncio
    async def test_fetch_stock_data_returns_dataframe(self, mock_df):
        """fetch_stock_data 반환 타입 테스트"""
        collector = DataCollector()
        
        with patch.object(collector, '_fetch_stock_data_sync', return_value=mock_df):
            result = await collector.fetch_stock_data("AAPL", "US", 50)
            
            assert result is not None
            assert isinstance(result, pd.DataFrame)
    
    @pytest.mark.asyncio
    async def test_get_stock_data_returns_stock_data(self, mock_df):
        """get_stock_data StockData 객체 반환"""
        collector = DataCollector()
        
        with patch.object(collector, 'fetch_stock_data', new_callable=AsyncMock) as mock_fetch:
            mock_fetch.return_value = mock_df
            
            result = await collector.get_stock_data("AAPL", "US")
            
            assert result is not None
            assert isinstance(result, StockData)
            assert result.symbol == "AAPL"
    
    @pytest.mark.asyncio
    async def test_get_stock_data_none_on_empty(self):
        """빈 데이터 시 None 반환"""
        collector = DataCollector()
        
        with patch.object(collector, 'fetch_stock_data', new_callable=AsyncMock) as mock_fetch:
            mock_fetch.return_value = None
            
            result = await collector.get_stock_data("INVALID", "US")
            
            assert result is None