import asyncio
import json
import threading
import logging

import websockets


class WebSocketServer:
    """Передавання стану цифрового двійника до вебінтерфейсу."""

    def __init__(self, host="localhost", port=8765):
        self.host = host
        self.port = port

        self.clients = set()
        self.loop = None
        self.server = None
        self.thread = None
        self.ready = threading.Event()

    async def handler(self, websocket):
        self.clients.add(websocket)
        logging.info("WebSocket-клієнт підключився.")

        try:
            await websocket.wait_closed()
        finally:
            self.clients.discard(websocket)
            logging.info("WebSocket-клієнт відключився.")

    async def start_server(self):
        self.loop = asyncio.get_running_loop()

        self.server = await websockets.serve(
            self.handler,
            self.host,
            self.port
        )

        self.ready.set()
        logging.info(
            "WebSocket-сервер запущено: ws://%s:%s",
            self.host,
            self.port
        )

        await self.server.wait_closed()

    def _run(self):
        asyncio.run(self.start_server())

    def start(self):
        self.thread = threading.Thread(
            target=self._run,
            daemon=True
        )
        self.thread.start()

        if not self.ready.wait(timeout=5):
            raise RuntimeError("Не вдалося запустити WebSocket-сервер.")

    async def _broadcast(self, message):
        if not self.clients:
            return

        disconnected = set()

        for client in self.clients:
            try:
                await client.send(message)
            except websockets.ConnectionClosed:
                disconnected.add(client)

        self.clients.difference_update(disconnected)

    def publish(self, state):
        if not self.loop or not self.loop.is_running():
            return

        message = json.dumps(state, ensure_ascii=False)

        asyncio.run_coroutine_threadsafe(
            self._broadcast(message),
            self.loop
        )

    def stop(self):
        if self.loop and self.loop.is_running() and self.server:
            self.loop.call_soon_threadsafe(self.server.close)

        if self.thread:
            self.thread.join(timeout=5)

        logging.info("WebSocket-сервер зупинено.")