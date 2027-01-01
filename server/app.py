"""The web server: serves the page, and connects browsers to rooms."""

import asyncio
import json
import os
import time
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Response, WebSocket, WebSocketDisconnect
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from game.game import IllegalAction
from game.view import public_rules
from server.rooms import MAX_MISSED_TURNS, TURN_SECONDS, Room, RoomError, Seat
from server.storage import RoomStore

MAX_ROOMS = 500
ROOM_LIFETIME_SECONDS = 24 * 60 * 60
WEB = Path(__file__).parent.parent / "web"


class WebFiles(StaticFiles):
    """The page's files. Browsers must ask whether their copy is still the latest.

    Otherwise each browser guesses how long to keep a file, and keeps showing the old
    game for hours after an update.
    """

    def file_response(self, *args, **kwargs) -> Response:
        response = super().file_response(*args, **kwargs)
        response.headers["cache-control"] = "no-cache"
        return response


class Connection:
    """One open page. It always sends the latest view, and only when it changed."""

    def __init__(self, socket: WebSocket, seat: Seat) -> None:
        self.socket = socket
        self.seat = seat
        self.changed = asyncio.Event()
        self.changed.set()
        self.errors: list[str] = []


class Hub:
    def __init__(self, store: RoomStore) -> None:
        self.store = store
        self.rooms = store.load()
        self.connections: dict[str, set[Connection]] = {}

    def create_room(self) -> Room:
        if len(self.rooms) >= MAX_ROOMS:
            raise RoomError("server_full")
        room = Room()
        while room.code in self.rooms:
            room = Room()
        self.rooms[room.code] = room
        return room

    def room(self, code: str) -> Room:
        try:
            return self.rooms[code.upper()]
        except KeyError:
            raise RoomError("room_not_found") from None

    def changed(self, room: Room) -> None:
        """Save the room and let every page in it know."""
        if room.seats:
            room.updated_at = time.time()
            self.store.save(room)
        else:
            del self.rooms[room.code]
            self.store.delete(room.code)
        self.notify(room)

    def notify(self, room: Room) -> None:
        for connection in self.connections.get(room.code, ()):
            connection.changed.set()

    def connected(self, room: Room) -> set[str]:
        return {c.seat.token for c in self.connections.get(room.code, ())}

    def tick(self) -> None:
        now = time.time()
        for room in list(self.rooms.values()):
            connected = self.connected(room)
            if not connected and now - room.updated_at > ROOM_LIFETIME_SECONDS:
                del self.rooms[room.code]
                self.store.delete(room.code)
            elif room.tick(now, bool(connected)):
                self.changed(room)


class NameRequest(BaseModel):
    name: str


async def run_clock(hub: Hub) -> None:
    while True:
        await asyncio.sleep(1)
        hub.tick()


async def send_views(hub: Hub, room: Room, connection: Connection) -> None:
    last = None
    while True:
        await connection.changed.wait()
        connection.changed.clear()
        while connection.errors:
            await connection.socket.send_json({"error": connection.errors.pop(0)})
        if connection.seat not in room.seats:
            await connection.socket.send_json({"error": "unknown_player"})
            await connection.socket.close()
            return
        view = json.dumps(room.view(connection.seat, hub.connected(room)))
        # Sending an unchanged view would tell players that a rival did something secret.
        if view != last:
            last = view
            await connection.socket.send_text(f'{{"now": {time.time()}, "view": {view}}}')


async def receive_actions(hub: Hub, room: Room, connection: Connection) -> None:
    while True:
        try:
            message = json.loads(await connection.socket.receive_text())
            if not isinstance(message, dict):
                raise RoomError("bad_request")
            if connection.seat not in room.seats:
                return
            room.act(connection.seat, message, time.time())
        except json.JSONDecodeError:
            connection.errors.append("bad_request")
        except RoomError as error:
            connection.errors.append(error.code)
        except IllegalAction:
            connection.errors.append("illegal_action")
        else:
            hub.changed(room)
            continue
        connection.changed.set()


def create_app(database: Path) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI):
        store = RoomStore(database)
        app.state.hub = Hub(store)
        clock = asyncio.create_task(run_clock(app.state.hub))
        yield
        clock.cancel()
        store.close()

    app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)

    def take_seat(room: Room, name: str) -> dict:
        seat = room.join(name)
        app.state.hub.changed(room)
        return {"code": room.code, "token": seat.token}

    @app.get("/api/rules")
    async def rules() -> dict:
        return {
            **public_rules(),
            "turn_seconds": TURN_SECONDS,
            "max_missed_turns": MAX_MISSED_TURNS,
        }

    @app.post("/api/rooms")
    async def create_room(request: NameRequest) -> dict:
        hub = app.state.hub
        try:
            room = hub.create_room()
            try:
                return take_seat(room, request.name)
            except RoomError:
                del hub.rooms[room.code]
                raise
        except RoomError as error:
            raise HTTPException(400, error.code) from None

    @app.post("/api/rooms/{code}/players")
    async def join_room(code: str, request: NameRequest) -> dict:
        try:
            return take_seat(app.state.hub.room(code), request.name)
        except RoomError as error:
            raise HTTPException(400, error.code) from None

    @app.websocket("/api/rooms/{code}/play")
    async def play(socket: WebSocket, code: str) -> None:
        hub = app.state.hub
        await socket.accept()
        try:
            # The token comes in a message because addresses end up in server logs.
            token = str(await asyncio.wait_for(socket.receive_text(), timeout=10))
            room = hub.room(code)
            seat = room.seat_for(token)
        except RoomError as error:
            await socket.send_json({"error": error.code})
            await socket.close()
            return
        except (asyncio.TimeoutError, WebSocketDisconnect):
            return
        connection = Connection(socket, seat)
        hub.connections.setdefault(room.code, set()).add(connection)
        hub.notify(room)
        tasks = [
            asyncio.create_task(send_views(hub, room, connection)),
            asyncio.create_task(receive_actions(hub, room, connection)),
        ]
        try:
            done, _ = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
            for task in done:
                if not isinstance(task.exception(), (WebSocketDisconnect, RuntimeError, type(None))):
                    raise task.exception()
        finally:
            for task in tasks:
                task.cancel()
            hub.connections[room.code].discard(connection)
            if not hub.connections[room.code]:
                del hub.connections[room.code]
            hub.notify(room)

    app.mount("/", WebFiles(directory=WEB, html=True))
    return app


app = create_app(Path(os.environ.get("DATABASE", "data/rooms.sqlite3")))
