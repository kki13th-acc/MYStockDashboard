"""메모리 기반 TTL 캐시 유틸리티"""

import time
import threading
from typing import Any, Optional, Dict, Tuple
import hashlib
import json
import logging

logger = logging.getLogger(__name__)


class TTLCache:
    """Thread-safe 메모리 기반 TTL 캐시
    
    특징:
    - 만료 시간(TTL) 기반 자동 무효화
    - Thread-safe (Lock 사용)
    - Lazy expiration (조회 시 만료 확인)
    """
    
    DEFAULT_TTL = 300  # 5분
    
    def __init__(self, default_ttl: int = DEFAULT_TTL, max_size: int = 1000):
        """
        Args:
            default_ttl: 기본 TTL (초)
            max_size: 최대 캐시 항목 수
        """
        self._cache: Dict[str, Tuple[Any, float]] = {}  # {key: (value, expire_time)}
        self._lock = threading.RLock()
        self._default_ttl = default_ttl
        self._max_size = max_size
    
    def get(self, key: str) -> Optional[Any]:
        """캐시에서 값 조회
        
        Args:
            key: 캐시 키
            
        Returns:
            캐시된 값 또는 None (캐시 미스 또는 만료)
        """
        with self._lock:
            if key not in self._cache:
                return None
            
            value, expire_time = self._cache[key]
            
            # 만료 확인
            if time.time() > expire_time:
                del self._cache[key]
                logger.debug(f"Cache expired: {key}")
                return None
            
            logger.debug(f"Cache hit: {key}")
            return value
    
    def set(self, key: str, value: Any, ttl: Optional[int] = None) -> None:
        """캐시에 값 저장
        
        Args:
            key: 캐시 키
            value: 저장할 값
            ttl: TTL (초), None이면 기본값 사용
        """
        with self._lock:
            # 최대 크기 초과 시 만료된 항목 정리
            if len(self._cache) >= self._max_size:
                self._cleanup_expired()
            
            # 여전히 초과 시 가장 오래된 항목 제거
            if len(self._cache) >= self._max_size:
                oldest_key = min(self._cache, key=lambda k: self._cache[k][1])
                del self._cache[oldest_key]
                logger.debug(f"Cache evicted (max size): {oldest_key}")
            
            expire_time = time.time() + (ttl if ttl is not None else self._default_ttl)
            self._cache[key] = (value, expire_time)
            logger.debug(f"Cache set: {key} (TTL: {ttl or self._default_ttl}s)")
    
    def delete(self, key: str) -> bool:
        """캐시에서 특정 키 삭제
        
        Args:
            key: 삭제할 캐시 키
            
        Returns:
            삭제 성공 여부
        """
        with self._lock:
            if key in self._cache:
                del self._cache[key]
                logger.debug(f"Cache deleted: {key}")
                return True
            return False
    
    def delete_pattern(self, pattern: str) -> int:
        """패턴과 일치하는 모든 키 삭제
        
        Args:
            pattern: 키 패턴 (부분 문자열 매칭)
            
        Returns:
            삭제된 항목 수
        """
        with self._lock:
            keys_to_delete = [k for k in self._cache if pattern in k]
            for key in keys_to_delete:
                del self._cache[key]
            
            if keys_to_delete:
                logger.debug(f"Cache pattern delete '{pattern}': {len(keys_to_delete)} items")
            return len(keys_to_delete)
    
    def clear(self) -> None:
        """전체 캐시 초기화"""
        with self._lock:
            count = len(self._cache)
            self._cache.clear()
            logger.info(f"Cache cleared: {count} items removed")
    
    def _cleanup_expired(self) -> int:
        """만료된 항목 정리 (내부용, Lock 내에서 호출)
        
        Returns:
            정리된 항목 수
        """
        current_time = time.time()
        expired_keys = [
            k for k, (_, expire_time) in self._cache.items() 
            if current_time > expire_time
        ]
        
        for key in expired_keys:
            del self._cache[key]
        
        if expired_keys:
            logger.debug(f"Cleanup expired: {len(expired_keys)} items")
        
        return len(expired_keys)
    
    def stats(self) -> Dict[str, Any]:
        """캐시 통계 정보"""
        with self._lock:
            current_time = time.time()
            active_count = sum(
                1 for _, expire_time in self._cache.values() 
                if current_time <= expire_time
            )
            
            return {
                "total_items": len(self._cache),
                "active_items": active_count,
                "expired_items": len(self._cache) - active_count,
                "max_size": self._max_size,
                "default_ttl": self._default_ttl,
            }


# 캐시 키 생성 헬퍼 함수
def make_cache_key(*args, **kwargs) -> str:
    """인자 기반 캐시 키 생성
    
    Args:
        *args: 위치 인자
        **kwargs: 키워드 인자
        
    Returns:
        MD5 해시 기반 캐시 키
        
    Example:
        >>> make_cache_key("stocks", market="US", limit=10)
        'stocks:market=US:limit=10:a1b2c3d4'
    """
    parts = [str(a) for a in args]
    parts.extend(f"{k}={v}" for k, v in sorted(kwargs.items()))
    
    key_base = ":".join(parts)
    
    # 키가 너무 길면 해시 추가
    if len(key_base) > 100:
        hash_suffix = hashlib.md5(key_base.encode()).hexdigest()[:8]
        return f"{key_base[:90]}:{hash_suffix}"
    
    return key_base


def make_stock_cache_key(symbol: str, market: str, data_type: str = "data") -> str:
    """주식 데이터 캐시 키 생성
    
    Args:
        symbol: 종목 심볼
        market: 시장 구분
        data_type: 데이터 타입 (data, indicators, history)
        
    Returns:
        캐시 키
    """
    return f"stock:{market}:{symbol}:{data_type}"


def make_list_cache_key(market: str, limit: int) -> str:
    """주식 목록 캐시 키 생성"""
    return f"stock_list:{market}:{limit}"


# 전역 캐시 인스턴스
# 데이터 캐시: 기본 TTL 5분
stock_cache = TTLCache(default_ttl=300, max_size=500)

# 목록 캐시: 더 짧은 TTL (1분)
list_cache = TTLCache(default_ttl=60, max_size=50)

# 분석 결과 캐시: 더 긴 TTL (10분)
analysis_cache = TTLCache(default_ttl=600, max_size=200)