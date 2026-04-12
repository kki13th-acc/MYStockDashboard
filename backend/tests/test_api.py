import pytest
from fastapi.testclient import TestClient
from unittest.mock import AsyncMock, patch, MagicMock
import pandas as pd
import numpy as np
from datetime import datetime

from app.main import app
from app.models.schemas import (
    StockData, 
    IndicatorResult, 
    MarketType, 
    InvestmentOpinion
)


@pytest.fixture
def client():
    """FastAPI TestClient"""
    return TestClient(app)


@pytest.fixture
def mock_stock_data():
    """Mock StockData 객체"""
    return StockData(
        symbol="AAPL",
        name="Apple",
        market=MarketType.US,
        current_price=150.0,
        change=2.5,
        change_percent=1.69,
        open=148.0,
        high=151.0,
        low=147.5,
        close=150.0,
        volume=50000000,
        indicators=IndicatorResult(
            symbol="AAPL",
            rsi_14=55.0,
            rsi_signal="중립",
            total_score=65.0,
            opinion=InvestmentOpinion.BUY,
            calculated_at=datetime.now()
        ),
        updated_at=datetime.now()
    )


@pytest.fixture
def mock_stock_list(mock_stock_data):
    """Mock 종목 리스트"""
    return [mock_stock_data]


class TestGetStocksEndpoint:
    """/stocks 엔드포인트 테스트"""
    
    def test_get_stocks_success(self, client, mock_stock_list):
        """정상 응답 테스트"""
        with patch('app.api.routes.stocks.collector.get_stock_list', new_callable=AsyncMock) as mock:
            mock.return_value = mock_stock_list
            
            response = client.get("/api/stocks?market=US&limit=10")
            
            assert response.status_code == 200
            data = response.json()
            assert "market" in data
            assert "count" in data
            assert "stocks" in data
            assert data["market"] == "US"
    
    def test_get_stocks_response_format(self, client, mock_stock_list):
        """응답 형식 검증"""
        with patch('app.api.routes.stocks.collector.get_stock_list', new_callable=AsyncMock) as mock:
            mock.return_value = mock_stock_list
            
            response = client.get("/api/stocks?market=US")
            data = response.json()
            
            assert isinstance(data["stocks"], list)
            if data["stocks"]:
                stock = data["stocks"][0]
                assert "symbol" in stock
                assert "name" in stock
                assert "current_price" in stock
                assert "indicators" in stock
    
    def test_get_stocks_has_disclaimer(self, client, mock_stock_list):
        """면책조항 포함 확인"""
        with patch('app.api.routes.stocks.collector.get_stock_list', new_callable=AsyncMock) as mock:
            mock.return_value = mock_stock_list
            
            response = client.get("/api/stocks?market=US")
            data = response.json()
            
            assert "disclaimer" in data
            assert "informational purposes" in data["disclaimer"].lower()
    
    def test_get_stocks_invalid_market(self, client):
        """잘못된 시장 구분"""
        response = client.get("/api/stocks?market=INVALID")
        
        assert response.status_code == 400
        assert "Invalid market" in response.json()["detail"]
    
    def test_get_stocks_kr_market(self, client, mock_stock_list):
        """한국 시장 조회"""
        with patch('app.api.routes.stocks.collector.get_stock_list', new_callable=AsyncMock) as mock:
            mock.return_value = mock_stock_list
            
            response = client.get("/api/stocks?market=KR")
            
            assert response.status_code == 200
            assert response.json()["market"] == "KR"
    
    def test_get_stocks_limit_parameter(self, client, mock_stock_list):
        """limit 파라미터 테스트"""
        with patch('app.api.routes.stocks.collector.get_stock_list', new_callable=AsyncMock) as mock:
            mock.return_value = mock_stock_list
            
            response = client.get("/api/stocks?market=US&limit=5")
            
            assert response.status_code == 200
            mock.assert_called_with(market="US", limit=5)
    
    def test_get_stocks_empty_result(self, client):
        """빈 결과 처리"""
        with patch('app.api.routes.stocks.collector.get_stock_list', new_callable=AsyncMock) as mock:
            mock.return_value = []
            
            response = client.get("/api/stocks?market=US")
            
            assert response.status_code == 200
            data = response.json()
            assert data["count"] == 0
            assert data["stocks"] == []


class TestGetStockDetailEndpoint:
    """/stocks/{symbol} 엔드포인트 테스트"""
    
    def test_get_stock_detail_success(self, client, mock_stock_data):
        """개별 종목 조회 성공"""
        with patch('app.api.routes.stocks.collector.get_stock_data', new_callable=AsyncMock) as mock:
            mock.return_value = mock_stock_data
            
            response = client.get("/api/stocks/AAPL?market=US")
            
            assert response.status_code == 200
            data = response.json()
            assert data["symbol"] == "AAPL"
    
    def test_get_stock_detail_not_found(self, client):
        """존재하지 않는 종목"""
        with patch('app.api.routes.stocks.collector.get_stock_data', new_callable=AsyncMock) as mock:
            mock.return_value = None
            
            response = client.get("/api/stocks/INVALID?market=US")
            
            assert response.status_code == 404
            assert "not found" in response.json()["detail"].lower()
    
    def test_get_stock_detail_invalid_market(self, client):
        """잘못된 시장 구분"""
        response = client.get("/api/stocks/AAPL?market=INVALID")
        
        assert response.status_code == 400


class TestGetStockIndicatorsEndpoint:
    """/stocks/{symbol}/indicators 엔드포인트 테스트"""
    
    def test_get_indicators_success(self, client):
        """지표 조회 성공"""
        mock_indicators = IndicatorResult(
            symbol="AAPL",
            rsi_14=55.0,
            rsi_signal="중립",
            macd=0.5,
            macd_signal=0.3,
            macd_histogram=0.2,
            total_score=65.0,
            opinion=InvestmentOpinion.BUY,
            calculated_at=datetime.now()
        )
        
        with patch('app.api.routes.stocks.collector.get_indicators', new_callable=AsyncMock) as mock:
            mock.return_value = mock_indicators
            
            response = client.get("/api/stocks/AAPL/indicators?market=US")
            
            assert response.status_code == 200
            data = response.json()
            assert "rsi_14" in data
            assert "macd" in data
            assert "total_score" in data
            assert "opinion" in data
    
    def test_get_indicators_not_found(self, client):
        """지표 계산 실패"""
        with patch('app.api.routes.stocks.collector.get_indicators', new_callable=AsyncMock) as mock:
            mock.return_value = None
            
            response = client.get("/api/stocks/INVALID/indicators?market=US")
            
            assert response.status_code == 404


class TestGetStockHistoryEndpoint:
    """/stocks/{symbol}/history 엔드포인트 테스트"""
    
    @pytest.fixture
    def mock_history_df(self):
        """Mock 히스토리 DataFrame"""
        dates = pd.date_range(end=datetime.now(), periods=30, freq='D')
        return pd.DataFrame({
            'Open': np.random.uniform(145, 155, 30),
            'High': np.random.uniform(150, 160, 30),
            'Low': np.random.uniform(140, 150, 30),
            'Close': np.random.uniform(145, 155, 30),
            'Volume': np.random.randint(40000000, 60000000, 30)
        }, index=dates)
    
    def test_get_history_success(self, client, mock_history_df):
        """히스토리 조회 성공"""
        with patch('app.api.routes.stocks.collector.fetch_stock_data', new_callable=AsyncMock) as mock:
            mock.return_value = mock_history_df
            
            response = client.get("/api/stocks/AAPL/history?market=US&days=30")
            
            assert response.status_code == 200
            data = response.json()
            assert "symbol" in data
            assert "history" in data
            assert isinstance(data["history"], list)
    
    def test_get_history_has_disclaimer(self, client, mock_history_df):
        """히스토리 응답에 면책조항 포함"""
        with patch('app.api.routes.stocks.collector.fetch_stock_data', new_callable=AsyncMock) as mock:
            mock.return_value = mock_history_df
            
            response = client.get("/api/stocks/AAPL/history?market=US")
            data = response.json()
            
            assert "disclaimer" in data
    
    def test_get_history_ohlcv_format(self, client, mock_history_df):
        """OHLCV 데이터 형식 검증"""
        with patch('app.api.routes.stocks.collector.fetch_stock_data', new_callable=AsyncMock) as mock:
            mock.return_value = mock_history_df
            
            response = client.get("/api/stocks/AAPL/history?market=US")
            data = response.json()
            
            if data["history"]:
                item = data["history"][0]
                assert "date" in item
                assert "open" in item
                assert "high" in item
                assert "low" in item
                assert "close" in item
                assert "volume" in item
    
    def test_get_history_not_found(self, client):
        """히스토리 없음"""
        with patch('app.api.routes.stocks.collector.fetch_stock_data', new_callable=AsyncMock) as mock:
            mock.return_value = None
            
            response = client.get("/api/stocks/INVALID/history?market=US")
            
            assert response.status_code == 404
    
    def test_get_history_days_parameter(self, client, mock_history_df):
        """days 파라미터 테스트"""
        with patch('app.api.routes.stocks.collector.fetch_stock_data', new_callable=AsyncMock) as mock:
            mock.return_value = mock_history_df
            
            response = client.get("/api/stocks/AAPL/history?market=US&days=60")
            
            assert response.status_code == 200
            mock.assert_called_with(symbol="AAPL", market="US", days=60)


class TestMarketSymbolsEndpoint:
    """/stocks/markets/symbols 엔드포인트 테스트"""
    
    def test_get_market_symbols_us(self, client):
        """미국 시장 심볼 조회"""
        response = client.get("/api/stocks/markets/symbols?market=US")
        
        assert response.status_code == 200
        data = response.json()
        assert data["market"] == "US"
        assert "symbols" in data
        assert len(data["symbols"]) > 0
    
    def test_get_market_symbols_kr(self, client):
        """한국 시장 심볼 조회"""
        response = client.get("/api/stocks/markets/symbols?market=KR")
        
        assert response.status_code == 200
        data = response.json()
        assert data["market"] == "KR"
    
    def test_get_market_symbols_format(self, client):
        """심볼 응답 형식 검증"""
        response = client.get("/api/stocks/markets/symbols?market=US")
        data = response.json()
        
        if data["symbols"]:
            symbol_item = data["symbols"][0]
            assert "symbol" in symbol_item
            assert "name" in symbol_item
    
    def test_get_market_symbols_invalid(self, client):
        """잘못된 시장 구분"""
        response = client.get("/api/stocks/markets/symbols?market=INVALID")
        
        assert response.status_code == 400


class TestErrorHandling:
    """에러 처리 테스트"""
    
    def test_internal_server_error(self, client):
        """내부 서버 에러 처리"""
        with patch('app.api.routes.stocks.collector.get_stock_list', new_callable=AsyncMock) as mock:
            mock.side_effect = Exception("Database connection failed")
            
            response = client.get("/api/stocks?market=US")
            
            assert response.status_code == 500
            assert "Failed to fetch" in response.json()["detail"]
    
    def test_invalid_limit_parameter(self, client):
        """잘못된 limit 파라미터"""
        response = client.get("/api/stocks?market=US&limit=100")
        
        # limit은 1~50 범위
        assert response.status_code == 422  # Validation error
    
    def test_invalid_days_parameter(self, client):
        """잘못된 days 파라미터"""
        with patch('app.api.routes.stocks.collector.fetch_stock_data', new_callable=AsyncMock) as mock:
            mock.return_value = pd.DataFrame()
            
            response = client.get("/api/stocks/AAPL/history?market=US&days=1000")
            
            # days는 5~365 범위
            assert response.status_code == 422