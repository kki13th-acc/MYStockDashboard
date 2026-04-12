import pandas as pd
import numpy as np
from datetime import datetime
from typing import Optional, Dict, Any

from app.models.schemas import IndicatorResult, InvestmentOpinion


class TechnicalIndicators:
    """기술지표 계산 클래스"""
    
    @staticmethod
    def calculate_rsi(df: pd.DataFrame, period: int = 14) -> pd.Series:
        """
        RSI (Relative Strength Index) 계산 - Wilder Smoothing 방식
        
        Wilder의 원래 공식:
        - 첫 번째 평균: 단순이동평균(SMA)
        - 이후: 지수이동평균(EMA) with alpha = 1/period (Wilder smoothing)
        
        - 30 이하: 과매도 (매수 신호)
        - 70 이상: 과매수 (매도 신호)
        """
        # 데이터 부족 시 빈 Series 반환
        if df is None or len(df) < period + 1:
            return pd.Series(dtype=float)
        
        try:
            import pandas_ta as ta
            # pandas_ta의 RSI는 이미 Wilder smoothing 사용
            result = ta.rsi(df["close"], length=period)
            return result if result is not None else pd.Series(dtype=float)
        except ImportError:
            pass
        except Exception:
            return pd.Series(dtype=float)
        
        # pandas_ta 없을 경우 Wilder smoothing 수동 계산
        try:
            delta = df["close"].diff()
            gain = delta.where(delta > 0, 0)
            loss = -delta.where(delta < 0, 0)
            
            # Wilder smoothing: ewm with alpha=1/period
            # 이는 SMMA (Smoothed Moving Average)와 동일
            avg_gain = gain.ewm(alpha=1/period, min_periods=period, adjust=False).mean()
            avg_loss = loss.ewm(alpha=1/period, min_periods=period, adjust=False).mean()
            
            # RS 계산 (0으로 나누기 방지)
            rs = avg_gain / avg_loss.replace(0, np.nan)
            rsi = 100 - (100 / (1 + rs))
            
            return rsi
        except Exception:
            return pd.Series(dtype=float)
    
    @staticmethod
    def calculate_macd(
        df: pd.DataFrame, 
        fast: int = 12, 
        slow: int = 26, 
        signal: int = 9
    ) -> Dict[str, pd.Series]:
        """
        MACD (Moving Average Convergence Divergence) 계산
        Returns: {"macd": Series, "signal": Series, "histogram": Series}
        """
        empty_result = {
            "macd": pd.Series(dtype=float),
            "signal": pd.Series(dtype=float),
            "histogram": pd.Series(dtype=float)
        }
        
        # 데이터 부족 시 빈 결과 반환
        if df is None or len(df) < slow + signal:
            return empty_result
        
        try:
            import pandas_ta as ta
            macd_df = ta.macd(df["close"], fast=fast, slow=slow, signal=signal)
            if macd_df is not None and not macd_df.empty:
                return {
                    "macd": macd_df.iloc[:, 0],
                    "signal": macd_df.iloc[:, 2],
                    "histogram": macd_df.iloc[:, 1]
                }
        except ImportError:
            pass
        except Exception:
            return empty_result
        
        # 수동 계산
        try:
            ema_fast = df["close"].ewm(span=fast, adjust=False).mean()
            ema_slow = df["close"].ewm(span=slow, adjust=False).mean()
            macd_line = ema_fast - ema_slow
            signal_line = macd_line.ewm(span=signal, adjust=False).mean()
            histogram = macd_line - signal_line
            
            return {
                "macd": macd_line,
                "signal": signal_line,
                "histogram": histogram
            }
        except Exception:
            return empty_result
    
    @staticmethod
    def calculate_bollinger_bands(
        df: pd.DataFrame, 
        period: int = 20, 
        std: float = 2.0
    ) -> Dict[str, pd.Series]:
        """
        Bollinger Bands 계산
        Returns: {"upper": Series, "middle": Series, "lower": Series, "bandwidth": Series, "percent_b": Series}
        """
        empty_result = {
            "upper": pd.Series(dtype=float),
            "middle": pd.Series(dtype=float),
            "lower": pd.Series(dtype=float),
            "bandwidth": pd.Series(dtype=float),
            "percent_b": pd.Series(dtype=float)
        }
        
        # 데이터 부족 시 빈 결과 반환
        if df is None or len(df) < period:
            return empty_result
        
        try:
            import pandas_ta as ta
            bbands = ta.bbands(df["close"], length=period, std=std)
            if bbands is not None and not bbands.empty:
                middle = bbands.iloc[:, 1]
                upper = bbands.iloc[:, 2]
                lower = bbands.iloc[:, 0]
                bandwidth = (upper - lower) / middle * 100
                percent_b = (df["close"] - lower) / (upper - lower) * 100
                return {
                    "upper": upper,
                    "middle": middle,
                    "lower": lower,
                    "bandwidth": bandwidth,
                    "percent_b": percent_b
                }
        except ImportError:
            pass
        except Exception:
            return empty_result
        
        # 수동 계산
        try:
            middle = df["close"].rolling(window=period).mean()
            std_dev = df["close"].rolling(window=period).std()
            upper = middle + (std_dev * std)
            lower = middle - (std_dev * std)
            bandwidth = (upper - lower) / middle * 100
            percent_b = (df["close"] - lower) / (upper - lower) * 100
            
            return {
                "upper": upper,
                "middle": middle,
                "lower": lower,
                "bandwidth": bandwidth,
                "percent_b": percent_b
            }
        except Exception:
            return empty_result
    
    @staticmethod
    def calculate_moving_averages(df: pd.DataFrame) -> Dict[str, pd.Series]:
        """
        이동평균선 계산 (MA5, MA20, MA60, MA120)
        Returns: {"ma_5": Series, "ma_20": Series, "ma_60": Series, "ma_120": Series}
        """
        empty_result = {
            "ma_5": pd.Series(dtype=float),
            "ma_20": pd.Series(dtype=float),
            "ma_60": pd.Series(dtype=float),
            "ma_120": pd.Series(dtype=float)
        }
        
        if df is None or df.empty:
            return empty_result
        
        try:
            result = {}
            # 각 MA는 데이터 길이에 따라 계산 가능 여부 결정
            result["ma_5"] = df["close"].rolling(window=5).mean() if len(df) >= 5 else pd.Series(dtype=float)
            result["ma_20"] = df["close"].rolling(window=20).mean() if len(df) >= 20 else pd.Series(dtype=float)
            result["ma_60"] = df["close"].rolling(window=60).mean() if len(df) >= 60 else pd.Series(dtype=float)
            result["ma_120"] = df["close"].rolling(window=120).mean() if len(df) >= 120 else pd.Series(dtype=float)
            return result
        except Exception:
            return empty_result
    
    @staticmethod
    def calculate_volume_analysis(df: pd.DataFrame, period: int = 20) -> Dict[str, Any]:
        """
        거래량 분석
        Returns: {"volume_ma": Series, "volume_ratio": Series, "obv": Series}
        """
        empty_result = {
            "volume_ma": pd.Series(dtype=float),
            "volume_ratio": pd.Series(dtype=float),
            "obv": pd.Series(dtype=float)
        }
        
        if df is None or df.empty or "volume" not in df.columns:
            return empty_result
        
        try:
            volume_ma = df["volume"].rolling(window=period).mean() if len(df) >= period else pd.Series(dtype=float)
            
            # volume_ratio 계산 (0으로 나누기 방지)
            if len(volume_ma) > 0 and volume_ma.iloc[-1] != 0:
                volume_ratio = df["volume"] / volume_ma
            else:
                volume_ratio = pd.Series(index=df.index, dtype=float)
            
            # OBV (On-Balance Volume) 계산
            if len(df) < 2:
                return {
                    "volume_ma": volume_ma,
                    "volume_ratio": volume_ratio,
                    "obv": pd.Series(dtype=float)
                }
            
            obv = pd.Series(index=df.index, dtype=float)
            obv.iloc[0] = df["volume"].iloc[0]
            
            for i in range(1, len(df)):
                if df["close"].iloc[i] > df["close"].iloc[i - 1]:
                    obv.iloc[i] = obv.iloc[i - 1] + df["volume"].iloc[i]
                elif df["close"].iloc[i] < df["close"].iloc[i - 1]:
                    obv.iloc[i] = obv.iloc[i - 1] - df["volume"].iloc[i]
                else:
                    obv.iloc[i] = obv.iloc[i - 1]
            
            return {
                "volume_ma": volume_ma,
                "volume_ratio": volume_ratio,
                "obv": obv
            }
        except Exception:
            return empty_result
    
    @staticmethod
    def calculate_all(df: pd.DataFrame) -> Dict[str, Any]:
        """
        모든 기술지표 한번에 계산
        """
        # 컬럼명 소문자 정규화
        df = df.copy()
        df.columns = [c.lower() for c in df.columns]
        
        return {
            "rsi": TechnicalIndicators.calculate_rsi(df),
            "macd": TechnicalIndicators.calculate_macd(df),
            "bollinger": TechnicalIndicators.calculate_bollinger_bands(df),
            "ma": TechnicalIndicators.calculate_moving_averages(df),
            "volume": TechnicalIndicators.calculate_volume_analysis(df)
        }


class ScoreCalculator:
    """지표별 점수화 및 종합점수 계산"""
    
    # 가중치 설정
    WEIGHTS = {
        "rsi": 0.20,        # RSI: 20%
        "macd": 0.25,       # MACD: 25%
        "bollinger": 0.20,  # Bollinger Bands: 20%
        "ma": 0.20,         # 이동평균: 20%
        "volume": 0.15      # 거래량: 15%
    }
    
    @staticmethod
    def score_rsi(rsi_value: Optional[float]) -> Optional[float]:
        """
        RSI 점수화 (0-100)
        - RSI 30 이하: 100점 (강한 매수 신호)
        - RSI 50: 50점 (중립)
        - RSI 70 이상: 0점 (강한 매도 신호)
        """
        if rsi_value is None or np.isnan(rsi_value):
            return None
        
        if rsi_value <= 30:
            return 100.0
        elif rsi_value >= 70:
            return 0.0
        elif rsi_value <= 50:
            # 30~50: 100~50점 선형 보간
            return 100 - (rsi_value - 30) * (50 / 20)
        else:
            # 50~70: 50~0점 선형 보간
            return 50 - (rsi_value - 50) * (50 / 20)
    
    @staticmethod
    def score_macd(histogram: Optional[float], prev_histogram: Optional[float] = None) -> Optional[float]:
        """
        MACD 점수화 (0-100)
        - Histogram 양수 & 증가: 100점
        - Histogram 양수 & 감소: 70점
        - Histogram 0 근처: 50점
        - Histogram 음수 & 감소: 30점
        - Histogram 음수 & 증가: 70점 (반전 신호)
        """
        if histogram is None or np.isnan(histogram):
            return None
        
        is_increasing = prev_histogram is not None and histogram > prev_histogram
        
        if histogram > 0:
            if is_increasing:
                return min(100, 70 + abs(histogram) * 10)
            else:
                return max(50, 70 - abs(histogram) * 5)
        elif histogram < 0:
            if is_increasing:  # 음수에서 증가 = 반전 가능성
                return min(70, 30 + abs(histogram) * 10)
            else:
                return max(0, 30 - abs(histogram) * 10)
        else:
            return 50.0
    
    @staticmethod
    def score_bollinger(percent_b: Optional[float], bandwidth: Optional[float] = None) -> Optional[float]:
        """
        Bollinger Bands 점수화 (0-100)
        - %B < 0 (하단 이탈): 100점 (과매도, 매수 신호)
        - %B = 50 (중앙선): 50점
        - %B > 100 (상단 이탈): 0점 (과매수, 매도 신호)
        """
        if percent_b is None or np.isnan(percent_b):
            return None
        
        # %B를 0-100 점수로 역변환
        if percent_b <= 0:
            return 100.0
        elif percent_b >= 100:
            return 0.0
        else:
            return 100 - percent_b
    
    @staticmethod
    def score_moving_averages(
        current_price: float,
        ma_5: Optional[float],
        ma_20: Optional[float],
        ma_60: Optional[float]
    ) -> Optional[float]:
        """
        이동평균 점수화 (0-100)
        - 정배열 (가격 > MA5 > MA20 > MA60): 100점
        - 역배열 (가격 < MA5 < MA20 < MA60): 0점
        """
        valid_mas = [ma for ma in [ma_5, ma_20, ma_60] if ma is not None and not np.isnan(ma)]
        if not valid_mas:
            return None
        
        score = 50.0  # 기본 점수
        
        # 가격과 MA 위치 관계
        if ma_5 is not None and not np.isnan(ma_5):
            if current_price > ma_5:
                score += 15
            else:
                score -= 15
        
        if ma_20 is not None and not np.isnan(ma_20):
            if current_price > ma_20:
                score += 10
            else:
                score -= 10
        
        if ma_60 is not None and not np.isnan(ma_60):
            if current_price > ma_60:
                score += 10
            else:
                score -= 10
        
        # 정배열/역배열 보너스
        if ma_5 and ma_20 and ma_60:
            if not any(np.isnan(x) for x in [ma_5, ma_20, ma_60]):
                if ma_5 > ma_20 > ma_60:  # 정배열
                    score += 15
                elif ma_5 < ma_20 < ma_60:  # 역배열
                    score -= 15
        
        return max(0, min(100, score))
    
    @staticmethod
    def score_volume(volume_ratio: Optional[float]) -> Optional[float]:
        """
        거래량 점수화 (0-100)
        - 거래량 비율 2.0 이상: 100점 (강한 관심)
        - 거래량 비율 1.0: 50점 (평균)
        - 거래량 비율 0.5 이하: 20점 (관심 부족)
        """
        if volume_ratio is None or np.isnan(volume_ratio):
            return None
        
        if volume_ratio >= 2.0:
            return 100.0
        elif volume_ratio >= 1.0:
            return 50 + (volume_ratio - 1.0) * 50
        elif volume_ratio >= 0.5:
            return 20 + (volume_ratio - 0.5) * 60
        else:
            return max(0, volume_ratio * 40)
    
    @classmethod
    def calculate_total_score(
        cls,
        rsi_score: Optional[float],
        macd_score: Optional[float],
        bb_score: Optional[float],
        ma_score: Optional[float],
        volume_score: Optional[float]
    ) -> Optional[float]:
        """
        가중치 적용 종합점수 계산
        """
        scores = {
            "rsi": rsi_score,
            "macd": macd_score,
            "bollinger": bb_score,
            "ma": ma_score,
            "volume": volume_score
        }
        
        total_weight = 0.0
        weighted_sum = 0.0
        
        for key, score in scores.items():
            if score is not None:
                weighted_sum += score * cls.WEIGHTS[key]
                total_weight += cls.WEIGHTS[key]
        
        if total_weight == 0:
            return None
        
        # 가중 평균을 100점 만점으로 정규화
        return round((weighted_sum / total_weight), 1)
    
    @staticmethod
    def get_opinion(score: Optional[float]) -> Optional[InvestmentOpinion]:
        """
        종합점수 기반 투자의견 매핑
        - 80 이상: 강매수
        - 60-79: 매수
        - 40-59: 중립
        - 20-39: 매도
        - 20 미만: 강매도
        """
        if score is None:
            return None
        
        if score >= 80:
            return InvestmentOpinion.STRONG_BUY
        elif score >= 60:
            return InvestmentOpinion.BUY
        elif score >= 40:
            return InvestmentOpinion.HOLD
        elif score >= 20:
            return InvestmentOpinion.SELL
        else:
            return InvestmentOpinion.STRONG_SELL


def calculate_indicators(symbol: str, df: pd.DataFrame) -> IndicatorResult:
    """
    기술지표 계산 및 점수화 통합 함수
    
    Args:
        symbol: 종목 심볼
        df: OHLCV 데이터프레임
    
    Returns:
        IndicatorResult: 모든 지표와 종합점수가 포함된 결과
    """
    if df is None or df.empty:
        return IndicatorResult(symbol=symbol)
    
    # 데이터 정제
    df = df.copy()
    df.columns = [c.lower() for c in df.columns]
    
    # 모든 지표 계산
    indicators = TechnicalIndicators.calculate_all(df)
    
    # 최신값 추출
    current_price = float(df["close"].iloc[-1])
    
    # RSI
    rsi_series = indicators["rsi"]
    rsi_value = float(rsi_series.iloc[-1]) if rsi_series is not None and not rsi_series.empty and not pd.isna(rsi_series.iloc[-1]) else None
    rsi_signal = _get_rsi_signal(rsi_value) if rsi_value else None
    
    # MACD
    macd_data = indicators["macd"]
    macd_value = float(macd_data["macd"].iloc[-1]) if not pd.isna(macd_data["macd"].iloc[-1]) else None
    macd_signal_value = float(macd_data["signal"].iloc[-1]) if not pd.isna(macd_data["signal"].iloc[-1]) else None
    macd_hist = float(macd_data["histogram"].iloc[-1]) if not pd.isna(macd_data["histogram"].iloc[-1]) else None
    macd_hist_prev = float(macd_data["histogram"].iloc[-2]) if len(macd_data["histogram"]) > 1 and not pd.isna(macd_data["histogram"].iloc[-2]) else None
    macd_trend = "상승" if macd_hist and macd_hist > 0 else "하락" if macd_hist else None
    
    # Bollinger Bands
    bb_data = indicators["bollinger"]
    bb_upper = float(bb_data["upper"].iloc[-1]) if not pd.isna(bb_data["upper"].iloc[-1]) else None
    bb_middle = float(bb_data["middle"].iloc[-1]) if not pd.isna(bb_data["middle"].iloc[-1]) else None
    bb_lower = float(bb_data["lower"].iloc[-1]) if not pd.isna(bb_data["lower"].iloc[-1]) else None
    bb_percent_b = float(bb_data["percent_b"].iloc[-1]) if not pd.isna(bb_data["percent_b"].iloc[-1]) else None
    bb_bandwidth = float(bb_data["bandwidth"].iloc[-1]) if not pd.isna(bb_data["bandwidth"].iloc[-1]) else None
    bb_position = _get_bb_position(current_price, bb_upper, bb_lower)
    
    # Moving Averages
    ma_data = indicators["ma"]
    ma_5 = float(ma_data["ma_5"].iloc[-1]) if not pd.isna(ma_data["ma_5"].iloc[-1]) else None
    ma_20 = float(ma_data["ma_20"].iloc[-1]) if not pd.isna(ma_data["ma_20"].iloc[-1]) else None
    ma_60 = float(ma_data["ma_60"].iloc[-1]) if not pd.isna(ma_data["ma_60"].iloc[-1]) else None
    ma_trend = _get_ma_trend(ma_5, ma_20, ma_60)
    
    # Volume
    vol_data = indicators["volume"]
    volume_ratio = float(vol_data["volume_ratio"].iloc[-1]) if not pd.isna(vol_data["volume_ratio"].iloc[-1]) else None
    
    # 지표별 점수 계산
    rsi_score = ScoreCalculator.score_rsi(rsi_value)
    macd_score = ScoreCalculator.score_macd(macd_hist, macd_hist_prev)
    bb_score = ScoreCalculator.score_bollinger(bb_percent_b, bb_bandwidth)
    ma_score = ScoreCalculator.score_moving_averages(current_price, ma_5, ma_20, ma_60)
    volume_score = ScoreCalculator.score_volume(volume_ratio)
    
    # 종합 점수 계산
    total_score = ScoreCalculator.calculate_total_score(
        rsi_score=rsi_score,
        macd_score=macd_score,
        bb_score=bb_score,
        ma_score=ma_score,
        volume_score=volume_score
    )
    
    opinion = ScoreCalculator.get_opinion(total_score)
    
    return IndicatorResult(
        symbol=symbol,
        rsi_14=rsi_value,
        rsi_signal=rsi_signal,
        macd=macd_value,
        macd_signal=macd_signal_value,
        macd_histogram=macd_hist,
        macd_trend=macd_trend,
        bb_upper=bb_upper,
        bb_middle=bb_middle,
        bb_lower=bb_lower,
        bb_position=bb_position,
        ma_5=ma_5,
        ma_20=ma_20,
        ma_60=ma_60,
        ma_trend=ma_trend,
        volume_ratio=volume_ratio,
        total_score=total_score,
        opinion=opinion,
        calculated_at=datetime.now()
    )


def _get_rsi_signal(rsi: float) -> str:
    if rsi >= 70:
        return "과매수"
    elif rsi <= 30:
        return "과매도"
    return "중립"


def _get_bb_position(price: float, upper: Optional[float], lower: Optional[float]) -> str:
    if upper and price > upper:
        return "상단돌파"
    elif lower and price < lower:
        return "하단돌파"
    return "밴드내"


def _get_ma_trend(ma_5: Optional[float], ma_20: Optional[float], ma_60: Optional[float]) -> str:
    if ma_5 and ma_20 and ma_60:
        if ma_5 > ma_20 > ma_60:
            return "정배열"
        elif ma_5 < ma_20 < ma_60:
            return "역배열"
    return "혼조"


def calculate_indicators_batch(symbols: list, data_dict: Dict[str, pd.DataFrame]) -> Dict[str, IndicatorResult]:
    """
    여러 종목의 기술지표를 일괄 계산
    
    Args:
        symbols: 종목 심볼 리스트
        data_dict: {symbol: DataFrame} 형태의 데이터
    
    Returns:
        {symbol: IndicatorResult} 형태의 결과
    """
    results = {}
    for symbol in symbols:
        if symbol in data_dict and data_dict[symbol] is not None:
            results[symbol] = calculate_indicators(symbol, data_dict[symbol])
        else:
            results[symbol] = IndicatorResult(symbol=symbol)
    return results


class ConfidenceCalculator:
    """신뢰도 점수 계산 클래스
    
    신뢰도 점수는 분석 결과의 신뢰성을 0~100 사이로 표현합니다.
    - 데이터 충분성 (30%): 거래일 수 기반
    - 지표 일치성 (40%): RSI, MACD, MA가 같은 방향 신호 시 높음
    - 거래량 확인 (15%): 평균 거래량 대비 현재
    - 변동성 (15%): 낮을수록 신뢰도 높음
    """
    
    # 가중치 설정
    WEIGHTS = {
        "data_sufficiency": 0.30,
        "indicator_agreement": 0.40,
        "volume_confirmation": 0.15,
        "volatility": 0.15
    }
    
    # 데이터 충분성 기준 (거래일 수)
    MIN_DAYS = 20
    IDEAL_DAYS = 60
    MAX_DAYS = 120
    
    @classmethod
    def calculate(cls, df: pd.DataFrame, indicators: IndicatorResult) -> int:
        """
        신뢰도 점수 계산
        
        Args:
            df: OHLCV DataFrame
            indicators: 계산된 기술지표 결과
            
        Returns:
            0~100 사이 정수
        """
        if df is None or df.empty or indicators is None:
            return 0
        
        # 각 요소별 점수 계산
        data_score = cls._score_data_sufficiency(df)
        agreement_score = cls._score_indicator_agreement(indicators)
        volume_score = cls._score_volume_confirmation(indicators)
        volatility_score = cls._score_volatility(df)
        
        # 가중 평균 계산
        total_score = (
            data_score * cls.WEIGHTS["data_sufficiency"] +
            agreement_score * cls.WEIGHTS["indicator_agreement"] +
            volume_score * cls.WEIGHTS["volume_confirmation"] +
            volatility_score * cls.WEIGHTS["volatility"]
        )
        
        return int(round(total_score))
    
    @classmethod
    def _score_data_sufficiency(cls, df: pd.DataFrame) -> float:
        """
        데이터 충분성 점수 (0-100)
        
        - 20일 미만: 0~50점 (선형)
        - 20~60일: 50~100점 (선형)
        - 60일 이상: 100점
        """
        days = len(df)
        
        if days < cls.MIN_DAYS:
            return (days / cls.MIN_DAYS) * 50
        elif days < cls.IDEAL_DAYS:
            return 50 + ((days - cls.MIN_DAYS) / (cls.IDEAL_DAYS - cls.MIN_DAYS)) * 50
        else:
            return 100.0
    
    @classmethod
    def _score_indicator_agreement(cls, indicators: IndicatorResult) -> float:
        """
        지표 일치성 점수 (0-100)
        
        RSI, MACD, MA 신호가 같은 방향을 가리키면 높은 점수
        - 3개 일치: 100점
        - 2개 일치: 70점
        - 모두 불일치: 40점
        """
        signals = []
        
        # RSI 신호 판단
        if indicators.rsi_signal:
            if indicators.rsi_signal == "과매도":
                signals.append("bullish")
            elif indicators.rsi_signal == "과매수":
                signals.append("bearish")
            else:
                signals.append("neutral")
        
        # MACD 신호 판단
        if indicators.macd_trend:
            if indicators.macd_trend == "상승":
                signals.append("bullish")
            elif indicators.macd_trend == "하락":
                signals.append("bearish")
            else:
                signals.append("neutral")
        
        # MA 신호 판단
        if indicators.ma_trend:
            if indicators.ma_trend == "정배열":
                signals.append("bullish")
            elif indicators.ma_trend == "역배열":
                signals.append("bearish")
            else:
                signals.append("neutral")
        
        if not signals:
            return 50.0  # 지표 없으면 중립 점수
        
        # 일치도 계산
        bullish_count = signals.count("bullish")
        bearish_count = signals.count("bearish")
        neutral_count = signals.count("neutral")
        
        total = len(signals)
        max_agreement = max(bullish_count, bearish_count, neutral_count)
        
        if total == 3:
            if max_agreement == 3:
                return 100.0
            elif max_agreement == 2:
                return 70.0
            else:
                return 40.0
        elif total == 2:
            if max_agreement == 2:
                return 90.0
            else:
                return 50.0
        else:
            return 60.0  # 단일 지표만 있는 경우
    
    @classmethod
    def _score_volume_confirmation(cls, indicators: IndicatorResult) -> float:
        """
        거래량 확인 점수 (0-100)
        
        거래량 비율이 1.0(평균) 이상이면 신호 확인으로 점수 상승
        - 2.0 이상: 100점 (강한 확인)
        - 1.0~2.0: 70~100점 (선형)
        - 0.5~1.0: 40~70점 (선형)
        - 0.5 미만: 20~40점 (선형)
        """
        if indicators.volume_ratio is None or np.isnan(indicators.volume_ratio):
            return 50.0  # 데이터 없으면 중립
        
        ratio = indicators.volume_ratio
        
        if ratio >= 2.0:
            return 100.0
        elif ratio >= 1.0:
            return 70 + (ratio - 1.0) * 30
        elif ratio >= 0.5:
            return 40 + (ratio - 0.5) * 60
        else:
            return max(20, ratio * 40)
    
    @classmethod
    def _score_volatility(cls, df: pd.DataFrame) -> float:
        """
        변동성 점수 (0-100)
        
        최근 20일 일간 수익률의 표준편차 기반
        - 변동성 낮음 (< 1%): 100점
        - 변동성 중간 (1~3%): 60~100점
        - 변동성 높음 (> 3%): 0~60점
        """
        if len(df) < 5:
            return 50.0
        
        # 컬럼명 정규화
        close_col = None
        for col in ['close', 'Close']:
            if col in df.columns:
                close_col = col
                break
        
        if close_col is None:
            return 50.0
        
        # 최근 20일 (또는 가용 데이터) 수익률
        period = min(20, len(df))
        returns = df[close_col].iloc[-period:].pct_change().dropna()
        
        if len(returns) < 2:
            return 50.0
        
        volatility = returns.std() * 100  # 백분율로 변환
        
        if volatility < 1.0:
            return 100.0
        elif volatility < 3.0:
            # 1~3% -> 60~100점 (역방향 선형)
            return 100 - (volatility - 1.0) * 20
        elif volatility < 5.0:
            # 3~5% -> 30~60점
            return 60 - (volatility - 3.0) * 15
        else:
            # 5% 이상 -> 최대 30점
            return max(0, 30 - (volatility - 5.0) * 5)


def calculate_confidence_score(df: pd.DataFrame, indicators: IndicatorResult) -> int:
    """
    신뢰도 점수 계산 통합 함수
    
    Args:
        df: OHLCV DataFrame
        indicators: 계산된 IndicatorResult
        
    Returns:
        0~100 사이 정수
    """
    return ConfidenceCalculator.calculate(df, indicators)