from pydantic import BaseModel, Field, field_validator
from typing import List, Optional
from datetime import datetime
from enum import Enum
import re


class MarketType(str, Enum):
    US = "US"
    KR = "KR"


# 심볼 패턴: 영문 대소문자, 숫자, 점(.), 하이픈(-), 1~10자
SYMBOL_PATTERN = re.compile(r'^[A-Za-z0-9.\-]{1,10}$')


class InvestmentOpinion(str, Enum):
    STRONG_BUY = "강력매수"
    BUY = "매수"
    HOLD = "중립"
    SELL = "매도"
    STRONG_SELL = "강력매도"


class IndicatorResult(BaseModel):
    """기술지표 결과"""
    symbol: str
    
    # RSI (0-100)
    rsi_14: Optional[float] = Field(None, description="14일 RSI")
    rsi_signal: Optional[str] = Field(None, description="RSI 신호 (과매수/과매도/중립)")
    
    # MACD
    macd: Optional[float] = Field(None, description="MACD 값")
    macd_signal: Optional[float] = Field(None, description="MACD 시그널")
    macd_histogram: Optional[float] = Field(None, description="MACD 히스토그램")
    macd_trend: Optional[str] = Field(None, description="MACD 추세 (상승/하락)")
    
    # Bollinger Bands
    bb_upper: Optional[float] = Field(None, description="볼린저밴드 상단")
    bb_middle: Optional[float] = Field(None, description="볼린저밴드 중단")
    bb_lower: Optional[float] = Field(None, description="볼린저밴드 하단")
    bb_position: Optional[str] = Field(None, description="BB 위치 (상단돌파/하단돌파/밴드내)")
    
    # Moving Averages
    ma_5: Optional[float] = Field(None, description="5일 이동평균")
    ma_20: Optional[float] = Field(None, description="20일 이동평균")
    ma_60: Optional[float] = Field(None, description="60일 이동평균")
    ma_trend: Optional[str] = Field(None, description="이평선 정배열/역배열")
    
    # Volume
    volume_ratio: Optional[float] = Field(None, description="거래량 비율 (현재/20일평균)")
    
    # 종합 점수
    total_score: Optional[float] = Field(None, ge=0, le=100, description="종합 점수 (0-100)")
    opinion: Optional[InvestmentOpinion] = Field(None, description="투자의견")
    
    # 신뢰도 점수
    confidence: Optional[int] = Field(None, ge=0, le=100, description="분석 신뢰도 점수 (0-100)")
    
    calculated_at: datetime = Field(default_factory=datetime.now)


class StockData(BaseModel):
    """주식 데이터"""
    symbol: str = Field(..., description="종목 코드", min_length=1, max_length=10)
    name: Optional[str] = Field(None, description="종목명", max_length=100)
    market: MarketType = Field(..., description="시장 (US/KR)")
    
    @field_validator('symbol')
    @classmethod
    def validate_symbol(cls, v: str) -> str:
        if not v or not v.strip():
            raise ValueError('심볼은 필수입니다')
        v = v.strip()
        if not SYMBOL_PATTERN.match(v):
            raise ValueError('심볼은 1~10자의 영문, 숫자, 점(.), 하이픈(-)만 허용됩니다')
        return v.upper()
    
    @field_validator('name')
    @classmethod
    def sanitize_name(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        # 기본적인 XSS 방지
        import html
        return html.escape(v.strip())[:100]
    
    # 가격 정보
    current_price: Optional[float] = Field(None, description="현재가")
    change: Optional[float] = Field(None, description="변동액")
    change_percent: Optional[float] = Field(None, description="변동률 (%)")
    
    # OHLCV
    open: Optional[float] = Field(None, description="시가")
    high: Optional[float] = Field(None, description="고가")
    low: Optional[float] = Field(None, description="저가")
    close: Optional[float] = Field(None, description="종가")
    volume: Optional[int] = Field(None, description="거래량")
    
    # 기술지표
    indicators: Optional[IndicatorResult] = Field(None, description="기술지표")
    
    # AI 분석 요약
    ai_summary: Optional[str] = Field(None, description="AI 분석 요약")
    
    updated_at: datetime = Field(default_factory=datetime.now)


class StockListResponse(BaseModel):
    """주식 목록 응답"""
    market: str = Field(..., description="시장 구분")
    count: int = Field(..., ge=0, description="종목 수")
    stocks: List[StockData]
    disclaimer: Optional[str] = Field(
        None, 
        description="투자 면책조항"
    )
    
    @field_validator('market')
    @classmethod
    def validate_market(cls, v: str) -> str:
        v_upper = v.strip().upper()
        if v_upper not in ['US', 'KR']:
            raise ValueError('허용된 마켓: US, KR')
        return v_upper
    
    @field_validator('count')
    @classmethod
    def validate_count(cls, v: int) -> int:
        if v < 0:
            raise ValueError('count는 0 이상이어야 합니다')
        return v