"""
Used to log request and response times with proper error handling.
"""

import logging
import time
from typing import Tuple, Optional
from fastapi.middleware.cors import CORSMiddleware
from jose import JWTError, ExpiredSignatureError
from fastapi import FastAPI, Request, HTTPException, Header
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from starlette import status

from src.core.config import config

logger = logging.getLogger("uvicorn_access")


def register_middleware(app: FastAPI):
    """
    Register middleware for logging and token validation.
    :param app: FastAPI instance
    :return: None
    """

    @app.middleware("http")
    async def custom_logging(request: Request, call_next):
        start_time = time.time()
        response = await call_next(request)
        processing_time = time.time() - start_time
        log_message = (
            f'{request.client.host}:{request.client.port} - "{request.method} {request.url.path}" '
            f'{response.status_code} | Process Time: {processing_time:.4f}s'
        )
        print(log_message)
        return response

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["http://localhost:4200", "https://stage-cw.neon-ai.co.uk"],
        allow_origin_regex=config.STAG_ORIGN_URL_REGEX,# or ["http://localhost:4200"]
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )


class AccessTokenBearer(HTTPBearer):
    def __init__(self, auto_error: bool = False):
        super().__init__(auto_error=auto_error)

    async def __call__(self, request: Request, subdomain: Optional[str] = Header(None, alias="subdomain")) -> Optional[Tuple[HTTPAuthorizationCredentials, Optional[str]]]:
        creds = await super().__call__(request)
        if not creds or not creds.credentials:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail={
                    "message": "Authentication token is missing, please sign in",
                    "error_code": "token_missing"
                },
                headers={"WWW-Authenticate": "Bearer"},
            )

        if not subdomain:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail={
                    "message": "Subdomain is required for authentication",
                    "error_code": "subdomain_missing"
                },
                headers={"WWW-Authenticate": "Bearer"},
            )

        try:
            return creds, subdomain
        except JWTError as e:
            if e is ExpiredSignatureError:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail={"error": "Token has expired"},
                    headers={"WWW-Authenticate": "Bearer"},
                )
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail={"error": str(e)},
                headers={"WWW-Authenticate": "Bearer"},
            )
