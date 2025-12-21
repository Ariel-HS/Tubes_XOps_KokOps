import asyncio
import json
from datetime import datetime, timezone
from typing import Callable
import websockets
from websockets.exceptions import ConnectionClosed

from app.config import settings


class CoinbaseWebSocketClient:
    """
    Coinbase WebSocket client.

    Connects to Coinbase Exchange WebSocket API and receives real-time ticker data.
    Implements automatic reconnection on connection loss.
    """

    def __init__(self, on_message: Callable[[dict], None]):
        """
        Initialize WebSocket client.

        Args:
            on_message: Callback function called for each received message
        """
        self._on_message = on_message
        self._websocket = None
        self._is_running = False
        self._reconnect_delay = settings.WS_RECONNECT_DELAY

    async def connect(self) -> None:
        """
        Connect to Coinbase WebSocket and start streaming.

        Implements exponential backoff for reconnection.
        """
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
        """Establish connection and process messages."""
        async with websockets.connect(
            settings.COINBASE_WS_URL,
            ping_interval=settings.WS_PING_INTERVAL,
            ping_timeout=settings.WS_PING_TIMEOUT,
        ) as ws:
            self._websocket = ws
            # Reset to initial delay on successful connection
            self._reconnect_delay = settings.WS_RECONNECT_DELAY

            print(f"Connected to {settings.COINBASE_WS_URL}")

            # Subscribe to ticker channel
            await self._subscribe(ws)

            # Process messages
            async for message in ws:
                if not self._is_running:
                    break
                await self._process_message(message)

    async def _subscribe(self, ws) -> None:
        """Send subscription message for ticker data."""
        subscribe_msg: dict[str, list[str] | str] = {
            "type": "subscribe",
            "product_ids": settings.product_ids_list,
            "channels": ["ticker"],
        }

        await ws.send(json.dumps(subscribe_msg))
        print(f"Subscribed to: {settings.product_ids_list}")

    async def _process_message(self, raw_message: str) -> None:
        """
        Process received WebSocket message.

        Filters for ticker messages and calls the callback.
        """
        try:
            message = json.loads(raw_message)

            # Filter for ticker messages only
            if message.get("type") == "ticker":
                # Normalize message format
                normalized = self._normalize_ticker(message)
                self._on_message(normalized)

        except json.JSONDecodeError as e:
            print(f"JSON decode error: {e}")

    def _normalize_ticker(self, message: dict) -> dict:
        """
        Normalize ticker message to standard format.

        Returns:
            Normalized dict with: product_id, price, volume, time, side
        """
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
        """Handle reconnection with exponential backoff."""
        if not self._is_running:
            return

        print(f"Reconnecting in {self._reconnect_delay} seconds")
        await asyncio.sleep(self._reconnect_delay)

        # Exponential backoff up to max delay from env
        self._reconnect_delay = min(
            self._reconnect_delay * 2,
            settings.WS_MAX_RECONNECT_DELAY,
        )

    async def close(self) -> None:
        """Close WebSocket connection."""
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
