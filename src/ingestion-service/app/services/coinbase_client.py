import asyncio
import json
import ssl
from datetime import datetime, timezone
from typing import Callable
import websockets
from websockets.exceptions import ConnectionClosed

from app.config import settings


class CoinbaseWebSocketClient:

    def __init__(self, on_message: Callable[[dict], None]):
        self._on_message = on_message
        self._websocket = None
        self._is_running = False
        self._reconnect_delay = settings.WS_RECONNECT_DELAY

    async def connect(self) -> None:
        self._is_running = True

        while self._is_running:
            try:
                await self._run_connection()
            except ConnectionClosed as e:
                print(f"WebSocket connection closed: {e}")
                await self._handle_reconnect()
            except Exception as e:
                print(f"WebSocket error: {e}")
                await self._handle_reconnect()

    async def _run_connection(self) -> None:
        ssl_context = None
        if settings.COINBASE_WS_URL.startswith("wss://"):
            ssl_context = ssl.create_default_context()
            if not settings.SSL_VERIFY:
                ssl_context.check_hostname = False
                ssl_context.verify_mode = ssl.CERT_NONE
                print("WARNING: SSL verification disabled - for development only!")

        async with websockets.connect(
            settings.COINBASE_WS_URL,
            ping_interval=settings.WS_PING_INTERVAL,
            ping_timeout=settings.WS_PING_TIMEOUT,
            ssl=ssl_context,
        ) as ws:
            self._websocket = ws
            self._reconnect_delay = settings.WS_RECONNECT_DELAY

            print(f"Connected to {settings.COINBASE_WS_URL}")

            await self._subscribe(ws)

            async for message in ws:
                if not self._is_running:
                    break
                await self._process_message(message)

    async def _subscribe(self, ws) -> None:
        subscribe_msg: dict[str, list[str] | str] = {
            "type": "subscribe",
            "product_ids": settings.product_ids_list,
            "channels": ["ticker"],
        }

        await ws.send(json.dumps(subscribe_msg))
        print(f"Subscribed to: {settings.product_ids_list}")

    async def _process_message(self, raw_message: str) -> None:
        try:
            message = json.loads(raw_message)

            if message.get("type") == "ticker":
                normalized = self._normalize_ticker(message)
                self._on_message(normalized)

        except json.JSONDecodeError as e:
            print(f"JSON decode error: {e}")

    def _normalize_ticker(self, message: dict) -> dict:
        return {
            "product_id": message.get("product_id"),
            "price": float(message.get("price", 0)),
            "volume_24h": float(message.get("volume_24h", 0)),
            "best_bid": float(message.get("best_bid", 0)),
            "best_ask": float(message.get("best_ask", 0)),
            "side": message.get("side"),  # "buy" or "sell"
            "time": message.get("time", datetime.now(timezone.utc).isoformat()),
            "sequence": message.get("sequence"),
        }

    async def _handle_reconnect(self) -> None:
        if not self._is_running:
            return

        print(f"Reconnecting in {self._reconnect_delay} seconds")
        await asyncio.sleep(self._reconnect_delay)

        self._reconnect_delay = min(
            self._reconnect_delay * 2,
            settings.WS_MAX_RECONNECT_DELAY,
        )

    async def close(self) -> None:
        self._is_running = False
        if self._websocket:
            await self._websocket.close()
            print("WebSocket connection closed")

    @property
    def is_connected(self) -> bool:
        """Check if WebSocket is connected."""
        if self._websocket is None:
            return False
        # websockets v10+ uses state instead of deprecated .open attribute
        return self._websocket.state.name == "OPEN"
