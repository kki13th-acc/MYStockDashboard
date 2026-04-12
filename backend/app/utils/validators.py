"""
입력 검증 유틸리티
- 주식 심볼, 마켓, 기간, 인터벌 등의 검증
- XSS/인젝션 방지용 문자열 정제
"""
import re
import html
from typing import Optional, Set
from enum import Enum


class ValidationError(Exception):
    """검증 실패 예외"""
    def __init__(self, field: str, message: str, value: str = None):
        self.field = field
        self.message = message
        self.value = value
        super().__init__(f"{field}: {message}")


class AllowedMarket(str, Enum):
    US = "US"
    KR = "KR"


class AllowedPeriod(str, Enum):
    ONE_MONTH = "1mo"
    THREE_MONTHS = "3mo"
    SIX_MONTHS = "6mo"
    ONE_YEAR = "1y"
    TWO_YEARS = "2y"
    FIVE_YEARS = "5y"


class AllowedInterval(str, Enum):
    DAILY = "1d"
    WEEKLY = "1wk"
    MONTHLY = "1mo"


# 심볼 패턴: 영문 대소문자, 숫자, 점(.), 하이픈(-), 1~10자
SYMBOL_PATTERN = re.compile(r'^[A-Za-z0-9.\-]{1,10}$')

# 위험한 문자 패턴 (SQL 인젝션, XSS 등)
DANGEROUS_PATTERNS = [
    r'<script',
    r'javascript:',
    r'on\w+\s*=',
    r'--',
    r';.*drop',
    r';.*delete',
    r';.*insert',
    r';.*update',
    r'union\s+select',
]
DANGEROUS_REGEX = re.compile('|'.join(DANGEROUS_PATTERNS), re.IGNORECASE)


def validate_symbol(symbol: str) -> str:
    """
    주식 심볼 검증
    
    Args:
        symbol: 검증할 심볼
        
    Returns:
        검증된 심볼 (대문자 변환됨)
        
    Raises:
        ValidationError: 검증 실패 시
    """
    if not symbol:
        raise ValidationError("symbol", "심볼은 필수입니다")
    
    symbol = symbol.strip()
    
    if not SYMBOL_PATTERN.match(symbol):
        raise ValidationError(
            "symbol", 
            "심볼은 1~10자의 영문, 숫자, 점(.), 하이픈(-)만 허용됩니다",
            symbol
        )
    
    # 위험한 패턴 검사
    if DANGEROUS_REGEX.search(symbol):
        raise ValidationError("symbol", "허용되지 않는 문자가 포함되어 있습니다", symbol)
    
    return symbol.upper()


def validate_market(market: str) -> str:
    """
    마켓 검증
    
    Args:
        market: 검증할 마켓 코드
        
    Returns:
        검증된 마켓 (대문자)
        
    Raises:
        ValidationError: 검증 실패 시
    """
    if not market:
        raise ValidationError("market", "마켓은 필수입니다")
    
    market_upper = market.strip().upper()
    
    allowed = {m.value for m in AllowedMarket}
    if market_upper not in allowed:
        raise ValidationError(
            "market",
            f"허용된 마켓: {', '.join(sorted(allowed))}",
            market
        )
    
    return market_upper


def validate_period(period: str) -> str:
    """
    기간 검증
    
    Args:
        period: 검증할 기간
        
    Returns:
        검증된 기간
        
    Raises:
        ValidationError: 검증 실패 시
    """
    if not period:
        raise ValidationError("period", "기간은 필수입니다")
    
    period_lower = period.strip().lower()
    
    allowed = {p.value for p in AllowedPeriod}
    if period_lower not in allowed:
        raise ValidationError(
            "period",
            f"허용된 기간: {', '.join(sorted(allowed))}",
            period
        )
    
    return period_lower


def validate_interval(interval: str) -> str:
    """
    인터벌 검증
    
    Args:
        interval: 검증할 인터벌
        
    Returns:
        검증된 인터벌
        
    Raises:
        ValidationError: 검증 실패 시
    """
    if not interval:
        raise ValidationError("interval", "인터벌은 필수입니다")
    
    interval_lower = interval.strip().lower()
    
    allowed = {i.value for i in AllowedInterval}
    if interval_lower not in allowed:
        raise ValidationError(
            "interval",
            f"허용된 인터벌: {', '.join(sorted(allowed))}",
            interval
        )
    
    return interval_lower


def validate_limit(limit: int, min_val: int = 1, max_val: int = 50) -> int:
    """
    limit 파라미터 검증
    
    Args:
        limit: 검증할 limit 값
        min_val: 최소값
        max_val: 최대값
        
    Returns:
        검증된 limit
        
    Raises:
        ValidationError: 검증 실패 시
    """
    if not isinstance(limit, int):
        raise ValidationError("limit", "limit은 정수여야 합니다")
    
    if limit < min_val or limit > max_val:
        raise ValidationError(
            "limit",
            f"limit은 {min_val}~{max_val} 범위여야 합니다",
            str(limit)
        )
    
    return limit


def validate_days(days: int, min_val: int = 5, max_val: int = 365) -> int:
    """
    days 파라미터 검증
    
    Args:
        days: 검증할 일수
        min_val: 최소값
        max_val: 최대값
        
    Returns:
        검증된 days
        
    Raises:
        ValidationError: 검증 실패 시
    """
    if not isinstance(days, int):
        raise ValidationError("days", "days는 정수여야 합니다")
    
    if days < min_val or days > max_val:
        raise ValidationError(
            "days",
            f"days는 {min_val}~{max_val} 범위여야 합니다",
            str(days)
        )
    
    return days


def sanitize_input(value: str) -> str:
    """
    XSS/인젝션 방지용 문자열 정제
    
    Args:
        value: 정제할 문자열
        
    Returns:
        정제된 문자열
    """
    if not value:
        return ""
    
    # HTML 엔티티 이스케이프
    sanitized = html.escape(value.strip())
    
    # 위험한 패턴 제거
    sanitized = DANGEROUS_REGEX.sub('', sanitized)
    
    # 널 바이트 제거
    sanitized = sanitized.replace('\x00', '')
    
    # 연속 공백 정리
    sanitized = ' '.join(sanitized.split())
    
    return sanitized


def validate_strategy(strategy: str) -> str:
    """
    분석 전략 검증
    
    Args:
        strategy: 검증할 전략
        
    Returns:
        검증된 전략
        
    Raises:
        ValidationError: 검증 실패 시
    """
    allowed = {"swing_trading", "day_trading", "long_term"}
    
    if not strategy:
        return "swing_trading"  # 기본값
    
    strategy_lower = strategy.strip().lower()
    
    if strategy_lower not in allowed:
        raise ValidationError(
            "strategy",
            f"허용된 전략: {', '.join(sorted(allowed))}",
            strategy
        )
    
    return strategy_lower