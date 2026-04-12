from fastapi import APIRouter, HTTPException, Query
from typing import List, Optional
from datetime import datetime
import logging

from app.models.schemas import (
    StockData, 
    StockListResponse, 
    IndicatorResult,
    MarketType
)
from app.models.db_models import AnalysisHistory
from app.db.database import get_db
from sqlalchemy.orm import Session
from fastapi import APIRouter, HTTPException, Query, Depends
from app.services.data_collector import DataCollector
from app.utils.error_handler import ErrorHandler, ErrorCode
from app.utils.validators import (
    validate_symbol,
    validate_market,
    validate_limit,
    validate_days,
    validate_strategy,
    sanitize_input,
    ValidationError
)
from app.config import settings

logger = logging.getLogger(__name__)

router = APIRouter()
collector = DataCollector()
error_handler = ErrorHandler(debug=settings.debug)


def raise_api_error(code: ErrorCode, internal_detail: str = None):
    """표준화된 API 에러 발생"""
    error_response = error_handler.create_error(
        code=code,
        internal_detail=internal_detail,
        log_error=True
    )
    raise HTTPException(
        status_code=error_handler.get_status_code(code),
        detail=error_response.to_dict(include_detail=settings.debug)
    )


def handle_validation_error(e: ValidationError):
    """ValidationError를 API 에러로 변환"""
    raise_api_error(
        ErrorCode.API_001,
        f"Validation failed - {e.field}: {e.message} (value: {e.value})"
    )


# ============================================================
# 주식 목록 조회
# ============================================================
@router.get("", response_model=StockListResponse)
async def get_stocks(
    market: str = Query("US", description="시장 구분 (US/KR)"),
    limit: int = Query(10, ge=1, le=50, description="반환할 종목 수")
):
    """
    주식 목록 조회 (종합점수 포함)
    
    - **market**: US (미국) 또는 KR (한국)
    - **limit**: 반환할 종목 수 (최대 50)
    
    종합점수 기준 내림차순 정렬하여 반환합니다.
    """
    # 입력 검증
    try:
        market_upper = validate_market(market)
        limit = validate_limit(limit, min_val=1, max_val=50)
    except ValidationError as e:
        handle_validation_error(e)
    
    try:
        # DataCollector를 통해 종목 데이터 및 지표 일괄 조회
        stocks = await collector.get_stock_list(market=market_upper, limit=limit)
        
        if not stocks:
            logger.warning(f"No stocks returned for market={market_upper}")
            return StockListResponse(
                market=market_upper,
                count=0,
                stocks=[]
            )
        
        return StockListResponse(
            market=market_upper,
            count=len(stocks),
            stocks=stocks,
            disclaimer="This analysis is for informational purposes only and does not constitute investment advice."
        )
        
    except HTTPException:
        raise
    except Exception as e:
        raise_api_error(
            ErrorCode.STOCK_002,
            f"get_stock_list failed for market={market_upper}: {e}"
        )


# ============================================================
# 시장별 기본 종목 리스트 조회
# ============================================================
@router.get("/markets/symbols")
async def get_market_symbols(
    market: str = Query("US", description="시장 구분 (US/KR)")
):
    """
    시장별 기본 종목 리스트 조회
    
    현재 지원하는 종목 심볼과 종목명을 반환합니다.
    """
    # 입력 검증
    try:
        market_upper = validate_market(market)
    except ValidationError as e:
        handle_validation_error(e)
    
    symbols = collector.get_default_symbols(market_upper)
    
    return {
        "market": market_upper,
        "count": len(symbols),
        "symbols": [
            {
                "symbol": sym,
                "name": collector.STOCK_NAMES.get(sym, sym)
            }
            for sym in symbols
        ]
    }


# ============================================================
# 개별 종목 상세 조회
# ============================================================
@router.get("/{symbol}", response_model=StockData)
async def get_stock_detail(
    symbol: str,
    market: str = Query("US", description="시장 구분 (US/KR)"),
    strategy: str = Query("swing_trading", description="분석 전략 (swing_trading/day_trading/long_term)")
):
    """
    개별 종목 상세 조회
    
    - **symbol**: 종목 코드 (예: AAPL, 005930)
    - **market**: 시장 구분 (US/KR)
    - **strategy**: 분석 전략 (기본값: swing_trading)
    
    모든 기술지표 상세값과 투자의견을 포함합니다.
    """
    # 입력 검증
    try:
        market_upper = validate_market(market)
        symbol_upper = validate_symbol(symbol)
        strategy = validate_strategy(strategy)
        
        # 한국 시장은 숫자 코드이므로 대문자 변환 안 함
        if market_upper == "KR":
            symbol_upper = symbol.strip()
    except ValidationError as e:
        handle_validation_error(e)
    
    try:
        stock_data = await collector.get_stock_data(
            symbol=symbol_upper, 
            market=market_upper
        )
        
        if not stock_data:
            raise_api_error(
                ErrorCode.STOCK_001,
                f"Symbol not found: {symbol_upper} in {market_upper}"
            )
        
        return stock_data
        
    except HTTPException:
        raise
    except Exception as e:
        raise_api_error(
            ErrorCode.STOCK_002,
            f"get_stock_data failed for {symbol_upper}: {e}"
        )


# ============================================================
# 개별 종목 기술지표 조회
# ============================================================
@router.get("/{symbol}/indicators", response_model=IndicatorResult)
async def get_stock_indicators(
    symbol: str,
    market: str = Query("US", description="시장 구분 (US/KR)")
):
    """
    개별 종목 기술지표 조회
    
    RSI, MACD, 볼린저밴드, 이동평균, 거래량 분석 결과와
    종합점수 및 투자의견을 반환합니다.
    """
    # 입력 검증
    try:
        market_upper = validate_market(market)
        symbol_upper = validate_symbol(symbol)
        
        if market_upper == "KR":
            symbol_upper = symbol.strip()
    except ValidationError as e:
        handle_validation_error(e)
    
    try:
        indicators = await collector.get_indicators(
            symbol=symbol_upper, 
            market=market_upper
        )
        
        if not indicators:
            raise_api_error(
                ErrorCode.STOCK_001,
                f"No data available for indicators: {symbol_upper}"
            )
        
        return indicators
        
    except HTTPException:
        raise
    except Exception as e:
        raise_api_error(
            ErrorCode.STOCK_003,
            f"get_indicators failed for {symbol_upper}: {e}"
        )


# ============================================================
# 캐시 관리 엔드포인트
# ============================================================
@router.post("/cache/clear")
async def clear_cache(
    market: Optional[str] = Query(None, description="시장 구분 (US/KR), None이면 전체"),
    symbol: Optional[str] = Query(None, description="종목 심볼, None이면 전체")
):
    """
    캐시 무효화
    
    - **market**: 특정 시장만 무효화 (선택)
    - **symbol**: 특정 종목만 무효화 (market과 함께 사용)
    
    캐시를 수동으로 갱신해야 할 때 사용합니다.
    """
    # 입력 검증
    try:
        if symbol and not market:
            raise ValidationError("symbol", "market 파라미터가 필요합니다")
        
        if market:
            market = validate_market(market)
        
        if symbol:
            symbol = validate_symbol(symbol)
    except ValidationError as e:
        handle_validation_error(e)
    
    deleted = collector.clear_cache(symbol=symbol, market=market)
    
    return {
        "status": "success",
        "cleared": deleted,
        "market": market,
        "symbol": symbol
    }


@router.get("/cache/stats")
async def get_cache_stats():
    """
    캐시 통계 조회
    
    현재 캐시 상태 및 항목 수를 반환합니다.
    """
    return collector.get_cache_stats()


# ============================================================
# 차트용 히스토리 데이터
# ============================================================
@router.get("/{symbol}/history")
async def get_stock_history(
    symbol: str,
    market: str = Query("US", description="시장 구분 (US/KR)"),
    days: int = Query(30, ge=5, le=365, description="조회 일수")
):
    """
    차트용 히스토리 데이터 조회
    
    - **symbol**: 종목 코드
    - **market**: 시장 구분 (US/KR)
    - **days**: 조회 일수 (5~365일)
    
    OHLCV 일봉 데이터를 날짜순으로 반환합니다.
    """
    # 입력 검증
    try:
        market_upper = validate_market(market)
        symbol_upper = validate_symbol(symbol)
        days = validate_days(days, min_val=5, max_val=365)
        
        if market_upper == "KR":
            symbol_upper = symbol.strip()
    except ValidationError as e:
        handle_validation_error(e)
    
    try:
        # DataFrame으로 원시 데이터 조회
        df = await collector.fetch_stock_data(
            symbol=symbol_upper, 
            market=market_upper, 
            days=days
        )
        
        if df is None or df.empty:
            raise_api_error(
                ErrorCode.STOCK_001,
                f"No history data available: {symbol_upper}"
            )
        
        # DataFrame을 JSON 직렬화 가능한 형태로 변환
        history = []
        for date, row in df.iterrows():
            history.append({
                "date": date.strftime("%Y-%m-%d"),
                "open": round(float(row["Open"]), 2) if "Open" in row else None,
                "high": round(float(row["High"]), 2) if "High" in row else None,
                "low": round(float(row["Low"]), 2) if "Low" in row else None,
                "close": round(float(row["Close"]), 2) if "Close" in row else None,
                "volume": int(row["Volume"]) if "Volume" in row else None,
            })
        
        return {
            "symbol": symbol_upper,
            "market": market_upper,
            "days": len(history),
            "history": history,
            "disclaimer": "This analysis is for informational purposes only and does not constitute investment advice."
        }
        
    except HTTPException:
        raise
    except Exception as e:
        raise_api_error(
            ErrorCode.STOCK_004,
            f"fetch_stock_data failed for {symbol_upper}: {e}"
        )


# ============================================================
# 분석 히스토리 조회
# ============================================================
@router.get("/{symbol}/analysis-history")
async def get_analysis_history(
    symbol: str,
    limit: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db)
):
    """
    특정 종목의 과거 분석 이력 조회
    """
    symbol_upper = symbol.strip().upper()
    
    # 최근 기록부터 조회
    history = db.query(AnalysisHistory)\
        .filter(AnalysisHistory.symbol == symbol_upper)\
        .order_by(AnalysisHistory.created_at.desc())\
        .limit(limit)\
        .all()
    
    return [item.to_dict() for item in history]

