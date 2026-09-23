"""FastMCP server factory and environment inspection helpers."""

from __future__ import annotations

import logging
import os
from typing import Any, Callable, Dict, Iterable, List, Optional


class _FallbackFastMCP:
    """Lightweight FastMCP-compatible fallback for testing without `mcp` installed."""

    def __init__(self, name: str, instructions: Optional[str] = None) -> None:
        self.name = name
        self.instructions = instructions or ""
        self._tools: Dict[str, Callable[..., Any]] = {}
        self._resources: Dict[str, Callable[..., Any]] = {}
        self._prompts: Dict[str, Callable[..., Any]] = {}

    def tool(self, name: Optional[str] = None, **_kwargs: Any) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
        def decorator(fn: Callable[..., Any]) -> Callable[..., Any]:
            self._tools[name or fn.__name__] = fn
            return fn

        return decorator

    def resource(self, uri: str, **_kwargs: Any) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
        def decorator(fn: Callable[..., Any]) -> Callable[..., Any]:
            self._resources[uri] = fn
            return fn

        return decorator

    def prompt(self, name: Optional[str] = None, **_kwargs: Any) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
        def decorator(fn: Callable[..., Any]) -> Callable[..., Any]:
            self._prompts[name or fn.__name__] = fn
            return fn

        return decorator

    def run(self, transport: str = "stdio") -> None:
        raise RuntimeError(
            f"Cannot start live transport '{transport}' for {self.name}: "
            "install the 'mcp' package (`pip install mcp>=1.2.0`)."
        )


def configure_logging(name: str, level: int = logging.INFO) -> logging.Logger:
    """Configure a consistent logger writing to stderr (safe for stdio MCP transport)."""
    logging.basicConfig(
        level=level,
        format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    )
    return logging.getLogger(name)


def create_mcp_server(name: str, instructions: Optional[str] = None) -> Any:
    """Create a FastMCP instance with graceful fallback when `mcp` is unavailable."""
    try:
        from mcp.server.fastmcp import FastMCP  # type: ignore

        try:
            return FastMCP(name, instructions=instructions) if instructions else FastMCP(name)
        except TypeError:
            return FastMCP(name)
    except ImportError:
        return _FallbackFastMCP(name, instructions=instructions)


def get_missing_env_vars(required_keys: Iterable[str]) -> List[str]:
    """Return a list of environment variable names that are unset or blank."""
    return [key for key in required_keys if not os.environ.get(key, "").strip()]
