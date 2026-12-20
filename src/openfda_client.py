import logging
import time
from typing import Any, Dict, List, Optional

import requests

from src.config import OPENFDA_BASE_URL

logger = logging.getLogger(__name__)

OPENFDA_MAX_LIMIT = 1000
OPENFDA_MAX_SKIP = 25000
RETRYABLE_STATUS_CODES = {429, 500, 502, 503, 504}


def build_request_params(
    query: str,
    limit: int = OPENFDA_MAX_LIMIT,
    skip: int = 0,
    api_key: Optional[str] = None,
) -> Dict[str, Any]:
    clamped_limit = max(1, min(limit, OPENFDA_MAX_LIMIT))
    params: Dict[str, Any] = {
        "search": query,
        "limit": clamped_limit,
        "skip": max(0, skip),
    }
    if api_key and api_key.strip():
        params["api_key"] = api_key.strip()
    return params


def fetch_page(
    query: str,
    limit: int = OPENFDA_MAX_LIMIT,
    skip: int = 0,
    api_key: Optional[str] = None,
    timeout: int = 15,
    max_retries: int = 3,
    backoff_seconds: float = 1.0,
    session: Optional[requests.Session] = None,
) -> Dict[str, Any]:
    client = session or requests.Session()
    params = build_request_params(query=query, limit=limit, skip=skip, api_key=api_key)

    for attempt in range(max_retries + 1):
        try:
            response = client.get(OPENFDA_BASE_URL, params=params, timeout=timeout)
            if response.status_code == 404:
                return {"results": []}
            if response.status_code in RETRYABLE_STATUS_CODES and attempt < max_retries:
                delay = backoff_seconds * (2 ** attempt)
                logger.warning(
                    "openFDA returned HTTP %s on attempt %s/%s; retrying in %.1fs",
                    response.status_code,
                    attempt + 1,
                    max_retries + 1,
                    delay,
                )
                time.sleep(delay)
                continue
            response.raise_for_status()
            return response.json()
        except requests.exceptions.RequestException as exc:
            if attempt >= max_retries:
                logger.error("openFDA request failed after %s attempts: %s", max_retries + 1, exc)
                raise
            delay = backoff_seconds * (2 ** attempt)
            logger.warning(
                "openFDA request error on attempt %s/%s (%s); retrying in %.1fs",
                attempt + 1,
                max_retries + 1,
                exc,
                delay,
            )
            time.sleep(delay)

    return {"results": []}


def fetch_all_records(
    query: str,
    max_records: int = OPENFDA_MAX_LIMIT,
    api_key: Optional[str] = None,
    page_size: int = OPENFDA_MAX_LIMIT,
    timeout: int = 15,
    max_retries: int = 3,
    backoff_seconds: float = 1.0,
    session: Optional[requests.Session] = None,
) -> List[Dict[str, Any]]:
    if max_records <= 0:
        return []

    client = session or requests.Session()
    step = max(1, min(page_size, OPENFDA_MAX_LIMIT))
    collected: List[Dict[str, Any]] = []
    skip = 0

    while len(collected) < max_records and skip <= OPENFDA_MAX_SKIP:
        remaining = max_records - len(collected)
        request_limit = min(step, remaining)
        payload = fetch_page(
            query=query,
            limit=request_limit,
            skip=skip,
            api_key=api_key,
            timeout=timeout,
            max_retries=max_retries,
            backoff_seconds=backoff_seconds,
            session=client,
        )
        results = payload.get("results", [])
        if not results:
            break
        collected.extend(results)
        if len(results) < request_limit:
            break
        skip += len(results)

    return collected[:max_records]
