from sqlalchemy import Column, Integer, String, Float, DateTime, JSON, Enum
from datetime import datetime
from app.db.database import Base
from app.models.schemas import MarketType, InvestmentOpinion

class AnalysisHistory(Base):
    """주식 분석 이력 모델"""
    __tablename__ = "analysis_history"

    id = Column(Integer, primary_key=True, index=True)
    symbol = Column(String(20), index=True, nullable=False)
    name = Column(String(100), nullable=True)
    market = Column(String(10), index=True, nullable=False) # US/KR
    
    # 분석 결과 요약
    total_score = Column(Float, nullable=False)
    opinion = Column(String(20), nullable=False) # 강력매수/매수 등
    confidence = Column(Integer, nullable=True)
    
    # 기술지표 상세 (JSON 형태로 저장)
    # {rsi: 42.5, macd: 1.23, ...}
    indicators_json = Column(JSON, nullable=True)
    
    # AI 분석 요약
    ai_summary = Column(String(1000), nullable=True)
    
    # 생성 시각
    created_at = Column(DateTime, default=datetime.now, index=True)

    def to_dict(self):
        """딕셔너리 변환 (JSON 응답용)"""
        return {
            "id": self.id,
            "symbol": self.symbol,
            "name": self.name,
            "market": self.market,
            "total_score": self.total_score,
            "opinion": self.opinion,
            "confidence": self.confidence,
            "indicators": self.indicators_json,
            "ai_summary": self.ai_summary,
            "created_at": self.created_at.isoformat() if self.created_at else None
        }
