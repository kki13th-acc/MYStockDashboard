from typing import List, Optional, Dict
from datetime import datetime, timedelta
import asyncio
from concurrent.futures import ThreadPoolExecutor
import logging

import pandas as pd

from app.models.schemas import StockData, IndicatorResult, MarketType, InvestmentOpinion
from app.utils.indicators import calculate_indicators, calculate_confidence_score
from app.utils.cache import (
    stock_cache, list_cache, analysis_cache,
    make_stock_cache_key, make_list_cache_key
)
from app.db.database import SessionLocal
from app.models.db_models import AnalysisHistory

logger = logging.getLogger(__name__)


class DataCollector:
    """FinanceDataReader 기반 데이터 수집 서비스
    
    한국/미국 주식 데이터를 수집하고 정제하는 서비스.
    - 이상치 제거: 한국 ±35%, 미국 ±55%
    - NaN 처리 및 날짜 인덱스 정규화
    """
    
    # 기본 종목 목록
    DEFAULT_US_SYMBOLS = [
        "AAPL", "MSFT", "GOOGL", "NVDA", "TSLA",
        "AMZN", "META", "JPM", "V", "WMT"
    ]
    DEFAULT_KR_SYMBOLS = [
        "005930",  # 삼성전자
        "000660",  # SK하이닉스
        "035420",  # NAVER
        "005380",  # 현대차
        "051910",  # LG화학
        "006400",  # 삼성SDI
        "035720",  # 카카오
        "003670",  # 포스코퓨처엠
        "105560",  # KB금융
        "055550",  # 신한지주
    ]
    
    # 시장별 이상치 제거 임계값
    OUTLIER_THRESHOLD = {
        "US": 0.55,  # ±55%
        "KR": 0.35,  # ±35%
    }
    
    # 종목명 매핑
    STOCK_NAMES = {
        # 미국
        "AAPL": "Apple",
        "MSFT": "Microsoft",
        "GOOGL": "Alphabet",
        "NVDA": "NVIDIA",
        "TSLA": "Tesla",
        "AMZN": "Amazon",
        "META": "Meta",
        "JPM": "JPMorgan",
        "V": "Visa",
        "WMT": "Walmart",
        # 한국
        "005930": "삼성전자",
        "000660": "SK하이닉스",
        "035420": "NAVER",
        "005380": "현대차",
        "051910": "LG화학",
        "006400": "삼성SDI",
        "035720": "카카오",
        "003670": "포스코퓨처엠",
        "105560": "KB금융",
        "055550": "신한지주",
    }
    
    def __init__(self, max_workers: int = 5):
        """
        Args:
            max_workers: 병렬 처리 시 최대 워커 수
        """
        self._fdr = None
        self._max_workers = max_workers
        self._executor: Optional[ThreadPoolExecutor] = None
    
    @property
    def executor(self) -> ThreadPoolExecutor:
        """ThreadPoolExecutor 지연 초기화"""
        if self._executor is None or self._executor._shutdown:
            self._executor = ThreadPoolExecutor(max_workers=self._max_workers)
        return self._executor
    
    @property
    def fdr(self):
        """FinanceDataReader 지연 로딩"""
        if self._fdr is None:
            try:
                import FinanceDataReader as fdr
                self._fdr = fdr
            except ImportError:
                raise ImportError(
                    "FinanceDataReader not installed. Run: pip install finance-datareader"
                )
        return self._fdr
    
    def get_default_symbols(self, market: str) -> List[str]:
        """시장별 기본 종목 리스트 반환
        
        Args:
            market: 'US' 또는 'KR'
            
        Returns:
            기본 종목 심볼 리스트
        """
        if market.upper() == "KR":
            return self.DEFAULT_KR_SYMBOLS.copy()
        return self.DEFAULT_US_SYMBOLS.copy()
    
    async def fetch_stock_data(
        self, 
        symbol: str, 
        market: str = "US", 
        days: int = 100,
        use_cache: bool = True
    ) -> Optional[pd.DataFrame]:
        """일봉 데이터 수집 (OHLCV)
        
        Args:
            symbol: 종목 심볼 (예: 'AAPL', '005930')
            market: 시장 구분 ('US' 또는 'KR')
            days: 수집할 일수 (기본 100일, MA 계산 위해 충분한 데이터)
            use_cache: 캐시 사용 여부 (기본 True)
            
        Returns:
            정제된 OHLCV DataFrame 또는 None
        """
        cache_key = make_stock_cache_key(symbol, market, f"df:{days}")
        
        # 캐시 확인
        if use_cache:
            cached = stock_cache.get(cache_key)
            if cached is not None:
                logger.debug(f"Cache hit for {symbol} DataFrame")
                return cached
        
        loop = asyncio.get_event_loop()
        try:
            df = await loop.run_in_executor(
                self.executor,
                self._fetch_stock_data_sync,
                symbol,
                market,
                days
            )
            
            # 캐시 저장 (TTL 5분)
            if df is not None and use_cache:
                stock_cache.set(cache_key, df, ttl=300)
            
            return df
        except Exception as e:
            logger.error(f"Failed to fetch {symbol}: {e}")
            return None
    
    def _fetch_stock_data_sync(
        self, 
        symbol: str, 
        market: str, 
        days: int
    ) -> Optional[pd.DataFrame]:
        """FinanceDataReader로 데이터 조회 (동기)"""
        end_date = datetime.now()
        # 주말/휴일 고려하여 여유있게 조회
        start_date = end_date - timedelta(days=int(days * 1.5))
        
        try:
            df = self.fdr.DataReader(symbol, start_date, end_date)
            
            if df is None or df.empty:
                logger.warning(f"No data returned for {symbol}")
                return None
            
            # 데이터 정제
            df = self._clean_data(df, market)
            
            # 최근 days일만 반환
            if len(df) > days:
                df = df.iloc[-days:]
            
            return df
            
        except Exception as e:
            logger.error(f"Error fetching {symbol} from FDR: {e}")
            return None
    
    def _clean_data(self, df: pd.DataFrame, market: str) -> pd.DataFrame:
        """데이터 정제
        
        1. 컬럼명 정규화
        2. NaN 값 처리
        3. 날짜 인덱스 정규화
        4. 등락률 이상치 제거
        
        Args:
            df: 원본 DataFrame
            market: 시장 구분
            
        Returns:
            정제된 DataFrame
        """
        df = df.copy()
        
        # 1. 컬럼명 정규화 (대소문자 통일)
        column_mapping = {
            'open': 'Open', 'high': 'High', 'low': 'Low',
            'close': 'Close', 'volume': 'Volume',
            'adj close': 'Adj Close', 'change': 'Change'
        }
        df.columns = [column_mapping.get(col.lower(), col) for col in df.columns]
        
        # 2. 필수 컬럼 확인
        required_cols = ['Open', 'High', 'Low', 'Close', 'Volume']
        missing_cols = [col for col in required_cols if col not in df.columns]
        if missing_cols:
            logger.warning(f"Missing columns: {missing_cols}")
            # 누락된 컬럼을 Close 값으로 대체 (임시)
            for col in missing_cols:
                if col == 'Volume':
                    df[col] = 0
                elif 'Close' in df.columns:
                    df[col] = df['Close']
        
        # 3. NaN 처리 - 전일 값으로 채움
        df = df.ffill()
        # 첫 행의 NaN은 이후 값으로 채움
        df = df.bfill()
        # 그래도 남은 NaN은 해당 행 제거
        df = df.dropna(subset=['Close'])
        
        # 4. 날짜 인덱스 정규화
        if not isinstance(df.index, pd.DatetimeIndex):
            df.index = pd.to_datetime(df.index)
        df.index.name = 'Date'
        df = df.sort_index()
        
        # 5. 등락률 이상치 제거
        df = self._remove_outliers(df, market)
        
        # 6. 숫자 타입 강제
        numeric_cols = ['Open', 'High', 'Low', 'Close', 'Volume']
        for col in numeric_cols:
            if col in df.columns:
                df[col] = pd.to_numeric(df[col], errors='coerce')
        
        return df
    
    def _remove_outliers(self, df: pd.DataFrame, market: str) -> pd.DataFrame:
        """등락률 이상치 제거
        
        한국 시장: ±35% 초과 변동 제거
        미국 시장: ±55% 초과 변동 제거
        
        Args:
            df: OHLCV DataFrame
            market: 시장 구분
            
        Returns:
            이상치가 제거된 DataFrame
        """
        if len(df) < 2:
            return df
        
        threshold = self.OUTLIER_THRESHOLD.get(market.upper(), 0.55)
        
        # 일별 수익률 계산
        returns = df['Close'].pct_change()
        
        # 이상치 마스크 (첫 행은 NaN이므로 제외)
        outlier_mask = returns.abs() > threshold
        outlier_count = outlier_mask.sum()
        
        if outlier_count > 0:
            logger.info(f"Removed {outlier_count} outlier(s) with >{threshold*100}% change")
            # 이상치 행 제거
            df = df[~outlier_mask]
        
        return df
    
    async def fetch_multiple_stocks(
        self, 
        symbols: List[str], 
        market: str = "US",
        days: int = 100
    ) -> Dict[str, pd.DataFrame]:
        """여러 종목 병렬 수집
        
        Args:
            symbols: 종목 심볼 리스트
            market: 시장 구분
            days: 수집할 일수
            
        Returns:
            {symbol: DataFrame} 딕셔너리
        """
        tasks = [
            self.fetch_stock_data(symbol, market, days) 
            for symbol in symbols
        ]
        results = await asyncio.gather(*tasks, return_exceptions=True)
        
        stock_data = {}
        for symbol, result in zip(symbols, results):
            if isinstance(result, Exception):
                logger.error(f"Exception for {symbol}: {result}")
                continue
            if result is not None and not result.empty:
                stock_data[symbol] = result
        
        logger.info(f"Fetched {len(stock_data)}/{len(symbols)} stocks successfully")
        return stock_data
    
    async def get_stock_list(
        self, 
        market: str = "US", 
        limit: int = 10,
        use_cache: bool = True
    ) -> List[StockData]:
        """주식 목록 조회 (StockData 객체 리스트)
        
        Args:
            market: 시장 구분
            limit: 최대 종목 수
            use_cache: 캐시 사용 여부 (기본 True)
            
        Returns:
            StockData 객체 리스트
        """
        cache_key = make_list_cache_key(market, limit)
        
        # 목록 캐시 확인 (TTL 1분)
        if use_cache:
            cached = list_cache.get(cache_key)
            if cached is not None:
                logger.debug(f"Cache hit for stock list {market}:{limit}")
                return cached
        
        symbols = self.get_default_symbols(market)[:limit]
        stock_data_dict = await self.fetch_multiple_stocks(symbols, market)
        
        stocks = []
        for symbol, df in stock_data_dict.items():
            try:
                stock = await self._create_stock_data(symbol, market, df)
                if stock:
                    stocks.append(stock)
            except Exception as e:
                logger.error(f"Error creating StockData for {symbol}: {e}")
                continue
        
        # 종합점수 기준 정렬
        stocks.sort(
            key=lambda x: x.indicators.total_score if x.indicators else 0, 
            reverse=True
        )
        
        # 캐시 저장 (TTL 1분)
        if stocks and use_cache:
            list_cache.set(cache_key, stocks, ttl=60)
        
        return stocks
    
    async def get_stock_data(
        self, 
        symbol: str, 
        market: str = "US"
    ) -> Optional[StockData]:
        """개별 종목 데이터 조회
        
        Args:
            symbol: 종목 심볼
            market: 시장 구분
            
        Returns:
            StockData 객체 또는 None
        """
        df = await self.fetch_stock_data(symbol, market)
        if df is None or df.empty:
            return None
        
        return await self._create_stock_data(symbol, market, df)
    
    async def _create_stock_data(
        self, 
        symbol: str, 
        market: str, 
        df: pd.DataFrame
    ) -> Optional[StockData]:
        """DataFrame에서 StockData 객체 생성"""
        if df is None or len(df) < 2:
            return None
        
        latest = df.iloc[-1]
        prev = df.iloc[-2]
        
        change = float(latest["Close"] - prev["Close"])
        change_pct = (change / prev["Close"]) * 100 if prev["Close"] != 0 else 0
        
        # 기술지표 계산
        indicators = await self.get_indicators(symbol, market, df)
        
        return StockData(
            symbol=symbol,
            name=self._get_stock_name(symbol, market),
            market=MarketType(market.upper()),
            current_price=float(latest["Close"]),
            change=change,
            change_percent=float(change_pct),
            open=float(latest["Open"]),
            high=float(latest["High"]),
            low=float(latest["Low"]),
            close=float(latest["Close"]),
            volume=int(latest["Volume"]),
            indicators=indicators,
            ai_summary=self._generate_ai_summary(indicators) if indicators else None,
            updated_at=datetime.now()
        )
    
    def _get_stock_name(self, symbol: str, market: str) -> str:
        """종목명 조회"""
        return self.STOCK_NAMES.get(symbol, symbol)
    
    async def get_indicators(
        self, 
        symbol: str, 
        market: str = "US", 
        df: pd.DataFrame = None,
        use_cache: bool = True
    ) -> Optional[IndicatorResult]:
        """기술지표 계산
        
        Args:
            symbol: 종목 심볼
            market: 시장 구분
            df: OHLCV DataFrame (None이면 새로 조회)
            use_cache: 캐시 사용 여부 (기본 True)
            
        Returns:
            IndicatorResult 객체 또는 None
        """
        cache_key = make_stock_cache_key(symbol, market, "indicators")
        
        # 분석 결과 캐시 확인 (TTL 10분)
        if use_cache and df is None:
            cached = analysis_cache.get(cache_key)
            if cached is not None:
                logger.debug(f"Cache hit for indicators {symbol}")
                return cached
        
        try:
            if df is None:
                df = await self.fetch_stock_data(symbol, market)
            
            if df is None or df.empty:
                return None
            
            # 기술지표 계산
            indicators = calculate_indicators(symbol, df)
            
            # 신뢰도 점수 계산 및 추가
            if indicators:
                indicators.confidence = calculate_confidence_score(df, indicators)
            
            # 캐시 저장 (TTL 10분)
            if indicators and use_cache:
                analysis_cache.set(cache_key, indicators, ttl=600)
            
            # DB에 분석 이력 저장 (비동기로 진행하지 않고 직접 호출)
            if indicators:
                self._save_analysis_to_db(symbol, market, indicators)
            
            return indicators
        except Exception as e:
            logger.error(f"Error calculating indicators for {symbol}: {e}")
            return None

    def _generate_ai_summary(self, ind: IndicatorResult) -> str:
        """룰 기반의 간단한 AI 분석 요약 (단순 구현 수준)"""
        if not ind:
            return ""
        
        parts = []
        if ind.rsi_14 is not None and ind.rsi_signal:
            parts.append(f"현재 RSI는 {ind.rsi_14:.1f}로 {ind.rsi_signal} 구간입니다.")
        if ind.macd_trend:
            parts.append(f"MACD 추세는 {ind.macd_trend}입니다.")
        if ind.ma_trend:
            parts.append(f"단기 이동평균선이 {ind.ma_trend} 배열이고,")
        if ind.bb_position:
            parts.append(f"주가는 볼린저 밴드 {ind.bb_position} 상태입니다.")
        if ind.volume_ratio is not None and ind.volume_ratio >= 1.5:
            parts.append(f"이와 더불어 거래량이 평균 대비 {ind.volume_ratio:.1f}배 증가하며 유의미한 흐름을 보이고 있습니다.")
            
        if ind.total_score is not None and ind.opinion:
            opinion_str = ind.opinion.value if hasattr(ind.opinion, 'value') else str(ind.opinion)
            parts.append(f"이 지표들을 바탕으로 도출된 종합 점수는 {ind.total_score}점이며, 최종 투자의견은 '{opinion_str}'입니다.")
            
        return " ".join(parts)

    def _save_analysis_to_db(self, symbol: str, market: str, indicators: IndicatorResult):
        """분석 결과를 데이터베이스에 저장"""
        db = SessionLocal()
        try:
            # IndicatorResult를 JSON으로 변환할 딕셔너리 생성
            indicators_data = indicators.model_dump()
            # datetime 객체는 JSON 직렬화가 안 되므로 제거하거나 변환
            if "calculated_at" in indicators_data:
                del indicators_data["calculated_at"]
            
            history_entry = AnalysisHistory(
                symbol=symbol,
                name=self.STOCK_NAMES.get(symbol, symbol),
                market=market.upper(),
                total_score=indicators.total_score,
                opinion=indicators.opinion.value if hasattr(indicators.opinion, 'value') else str(indicators.opinion),
                confidence=indicators.confidence,
                indicators_json=indicators_data,
                ai_summary=self._generate_ai_summary(indicators),
                created_at=datetime.now()
            )
            db.add(history_entry)
            db.commit()
            logger.info(f"Saved analysis history for {symbol}")
        except Exception as e:
            db.rollback()
            logger.error(f"Failed to save analysis history for {symbol}: {e}")
        finally:
            db.close()
    
    def clear_cache(self, symbol: str = None, market: str = None) -> Dict[str, int]:
        """캐시 무효화
        
        Args:
            symbol: 특정 종목만 무효화 (None이면 전체)
            market: 특정 시장만 무효화 (None이면 전체)
            
        Returns:
            삭제된 캐시 항목 수
        """
        deleted = {"stock": 0, "list": 0, "analysis": 0}
        
        if symbol and market:
            # 특정 종목 캐시만 삭제
            pattern = f"stock:{market}:{symbol}"
            deleted["stock"] = stock_cache.delete_pattern(pattern)
            deleted["analysis"] = analysis_cache.delete_pattern(pattern)
        elif market:
            # 특정 시장 캐시 삭제
            deleted["stock"] = stock_cache.delete_pattern(f"stock:{market}:")
            deleted["list"] = list_cache.delete_pattern(f"stock_list:{market}:")
            deleted["analysis"] = analysis_cache.delete_pattern(f"stock:{market}:")
        else:
            # 전체 캐시 삭제
            stock_cache.clear()
            list_cache.clear()
            analysis_cache.clear()
            deleted = {"stock": -1, "list": -1, "analysis": -1}  # -1 = all cleared
        
        logger.info(f"Cache cleared: {deleted}")
        return deleted
    
    def get_cache_stats(self) -> Dict[str, Dict]:
        """캐시 통계 조회"""
        return {
            "stock_cache": stock_cache.stats(),
            "list_cache": list_cache.stats(),
            "analysis_cache": analysis_cache.stats(),
        }
    
    def shutdown(self):
        """ThreadPoolExecutor 명시적 종료"""
        if self._executor is not None:
            self._executor.shutdown(wait=True)
            self._executor = None
    
    def __del__(self):
        """리소스 정리"""
        self.shutdown()
    
    def __enter__(self):
        """Context manager 지원"""
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager 종료 시 리소스 정리"""
        self.shutdown()
        return False