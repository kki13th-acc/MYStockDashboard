from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException as StarletteHTTPException
import logging

from app.api.routes import stocks
from app.config import settings
from app.db.database import engine, Base
from app.models import db_models  # 테이블 생성을 위해 임포트 필수
from app.utils.error_handler import (
    ErrorHandler, 
    ErrorCode, 
    ERROR_STATUS_CODES
)

# 데이터베이스 테이블 생성 (간단한 SQLite용)
Base.metadata.create_all(bind=engine)

logger = logging.getLogger(__name__)

# 전역 에러 핸들러 인스턴스
error_handler = ErrorHandler(debug=settings.debug)

app = FastAPI(
    title="Stockl API",
    description="주식 분석 대시보드 백엔드 API",
    version="0.1.0",
)

# CORS 설정
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 라우터 등록
app.include_router(stocks.router, prefix="/api/stocks", tags=["stocks"])


# ============================================================
# 전역 예외 핸들러
# ============================================================
@app.exception_handler(StarletteHTTPException)
async def http_exception_handler(request: Request, exc: StarletteHTTPException):
    """HTTPException 처리"""
    # 이미 정형화된 에러 코드가 있는 경우 그대로 사용
    if isinstance(exc.detail, dict) and "error" in exc.detail:
        return JSONResponse(
            status_code=exc.status_code,
            content=exc.detail
        )
    
    # 일반 HTTPException은 정형화된 응답으로 변환
    error_response = error_handler.create_error(
        code=ErrorCode.API_001 if exc.status_code == 400 else ErrorCode.SYS_001,
        internal_detail=str(exc.detail),
        log_error=True
    )
    
    return JSONResponse(
        status_code=exc.status_code,
        content=error_response.to_dict(include_detail=settings.debug)
    )


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    """요청 유효성 검사 에러 처리"""
    # 상세 정보는 로깅만 하고 사용자에게는 일반화된 메시지 반환
    error_details = str(exc.errors()) if settings.debug else None
    logger.warning(f"Validation error: {exc.errors()}")
    
    error_response = error_handler.create_error(
        code=ErrorCode.API_001,
        internal_detail=error_details,
        log_error=False
    )
    
    return JSONResponse(
        status_code=400,
        content=error_response.to_dict(include_detail=settings.debug)
    )


@app.exception_handler(ValueError)
async def value_error_handler(request: Request, exc: ValueError):
    """ValueError 처리"""
    error_response = error_handler.create_error(
        code=ErrorCode.API_001,
        internal_detail=str(exc),
        log_error=True
    )
    
    return JSONResponse(
        status_code=400,
        content=error_response.to_dict(include_detail=settings.debug)
    )


@app.exception_handler(Exception)
async def general_exception_handler(request: Request, exc: Exception):
    """일반 예외 처리 (catch-all)"""
    error_response = error_handler.handle_exception(exc)
    
    return JSONResponse(
        status_code=500,
        content=error_response.to_dict(include_detail=settings.debug)
    )


@app.get("/health")
async def health_check():
    return {"status": "healthy"}