"""
에러 핸들링 유틸리티

사용자 친화적 에러 메시지 제공 및 내부 정보 노출 방지
"""
from enum import Enum
from typing import Optional, Dict, Any
from dataclasses import dataclass
import logging

logger = logging.getLogger(__name__)


class ErrorCode(str, Enum):
    """에러 코드 체계"""
    # 주식 관련 에러 (STOCK_XXX)
    STOCK_001 = "STOCK_001"  # 종목을 찾을 수 없음
    STOCK_002 = "STOCK_002"  # 데이터 조회 실패
    STOCK_003 = "STOCK_003"  # 지표 계산 실패
    STOCK_004 = "STOCK_004"  # 히스토리 조회 실패
    
    # API 관련 에러 (API_XXX)
    API_001 = "API_001"      # 잘못된 요청 파라미터
    API_002 = "API_002"      # 인증 실패
    API_003 = "API_003"      # 권한 없음
    API_004 = "API_004"      # 요청 제한 초과
    
    # 시스템 에러 (SYS_XXX)
    SYS_001 = "SYS_001"      # 내부 서버 오류
    SYS_002 = "SYS_002"      # 외부 서비스 연결 실패
    SYS_003 = "SYS_003"      # 데이터베이스 오류


@dataclass
class ErrorResponse:
    """표준화된 에러 응답"""
    code: str
    message: str
    detail: Optional[str] = None
    
    def to_dict(self, include_detail: bool = False) -> Dict[str, Any]:
        result = {
            "error": {
                "code": self.code,
                "message": self.message
            }
        }
        if include_detail and self.detail:
            result["error"]["detail"] = self.detail
        return result


# 사용자 친화적 에러 메시지 매핑
ERROR_MESSAGES: Dict[ErrorCode, str] = {
    # 주식 관련
    ErrorCode.STOCK_001: "요청하신 종목을 찾을 수 없습니다.",
    ErrorCode.STOCK_002: "주식 데이터를 불러올 수 없습니다. 잠시 후 다시 시도해주세요.",
    ErrorCode.STOCK_003: "기술지표 계산에 실패했습니다. 잠시 후 다시 시도해주세요.",
    ErrorCode.STOCK_004: "차트 데이터를 불러올 수 없습니다. 잠시 후 다시 시도해주세요.",
    
    # API 관련
    ErrorCode.API_001: "잘못된 요청입니다. 입력값을 확인해주세요.",
    ErrorCode.API_002: "인증에 실패했습니다.",
    ErrorCode.API_003: "접근 권한이 없습니다.",
    ErrorCode.API_004: "요청이 너무 많습니다. 잠시 후 다시 시도해주세요.",
    
    # 시스템 관련
    ErrorCode.SYS_001: "서비스에 일시적인 문제가 발생했습니다. 잠시 후 다시 시도해주세요.",
    ErrorCode.SYS_002: "외부 서비스 연결에 실패했습니다. 잠시 후 다시 시도해주세요.",
    ErrorCode.SYS_003: "데이터 처리 중 문제가 발생했습니다. 잠시 후 다시 시도해주세요.",
}

# HTTP 상태 코드 매핑
ERROR_STATUS_CODES: Dict[ErrorCode, int] = {
    ErrorCode.STOCK_001: 404,
    ErrorCode.STOCK_002: 503,
    ErrorCode.STOCK_003: 500,
    ErrorCode.STOCK_004: 503,
    ErrorCode.API_001: 400,
    ErrorCode.API_002: 401,
    ErrorCode.API_003: 403,
    ErrorCode.API_004: 429,
    ErrorCode.SYS_001: 500,
    ErrorCode.SYS_002: 503,
    ErrorCode.SYS_003: 500,
}


class ErrorHandler:
    """에러 핸들러 클래스"""
    
    def __init__(self, debug: bool = False):
        self.debug = debug
    
    def create_error(
        self, 
        code: ErrorCode, 
        internal_detail: Optional[str] = None,
        log_error: bool = True
    ) -> ErrorResponse:
        """
        표준화된 에러 응답 생성
        
        Args:
            code: 에러 코드
            internal_detail: 내부 상세 정보 (로깅용, production에서는 응답에 미포함)
            log_error: 로깅 여부
        """
        message = ERROR_MESSAGES.get(code, "알 수 없는 오류가 발생했습니다.")
        
        if log_error and internal_detail:
            logger.error(f"[{code.value}] {internal_detail}")
        
        return ErrorResponse(
            code=code.value,
            message=message,
            detail=internal_detail if self.debug else None
        )
    
    def get_status_code(self, code: ErrorCode) -> int:
        """에러 코드에 해당하는 HTTP 상태 코드 반환"""
        return ERROR_STATUS_CODES.get(code, 500)
    
    def handle_exception(
        self, 
        exception: Exception,
        default_code: ErrorCode = ErrorCode.SYS_001
    ) -> ErrorResponse:
        """
        일반 예외를 표준화된 에러 응답으로 변환
        
        Args:
            exception: 발생한 예외
            default_code: 기본 에러 코드
        """
        internal_detail = f"{type(exception).__name__}: {str(exception)}"
        logger.exception(f"Unhandled exception: {internal_detail}")
        
        return self.create_error(
            code=default_code,
            internal_detail=internal_detail,
            log_error=False  # 이미 위에서 로깅함
        )


# 전역 에러 핸들러 인스턴스 (settings에서 debug 값 사용)
def get_error_handler(debug: bool = False) -> ErrorHandler:
    return ErrorHandler(debug=debug)