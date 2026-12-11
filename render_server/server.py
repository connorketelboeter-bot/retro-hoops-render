
import asyncio
import json
import os
import random
import string
import time
import uuid

from fastapi import FastAPI, WebSocket, WebSocketDisconnect

app = FastAPI()

MAX_PLAYERS_PER_ROOM = 10
TICK_RATE = 20
TICK_INTERVAL = 1.0 / TICK_RATE

# Room code -> player ID -> player information
rooms = {}

# Player ID -> WebSocket connection
connections = {}

# Room code -> shared game state
room_games = {}

# Room code -> broadcaster task
room_tasks = {}


def make_room_code():
    alphabet = string.ascii_uppercase + string.digits

    while True:
        code = "".join(
            random.choice(alphabet) for _ in range(6)
        )

        if code not in rooms:
            return code


def clean_name(value):
    name = str(value or "Player").strip()
    return name[:16] or "Player"


def remove_player(player_id, room_code):
    connections.pop(player_id, None)

    room = rooms.get(room_code)

    if room is not None:
        room.pop(player_id, None)

        if not room:
            rooms.pop(room_code, None)
            room_games.pop(room_code, None)


async def broadcast_room(room_code):
    while room_code in rooms:
        started = time.monotonic()

        room = rooms.get(room_code)

        if room is None:
            return

        snapshot = {
            "type": "snapshot",
            "room": room_code,
            "players": [
                dict(player) for player in room.values()
            ],
            "game": dict(room_games.get(room_code, {})),
            "server_time": time.time(),
        }

        recipients = [
            connections.get(player_id)
            for player_id in room
        ]

        for websocket in recipients:
            if websocket is not None:
                try:
                    await websocket.send_json(snapshot)
                except Exception:
                    pass

        elapsed = time.monotonic() - started

        await asyncio.sleep(
            max(0, TICK_INTERVAL - elapsed)
        )


@app.get("/")
async def health_check():
    return {
        "status": "online",
        "server": "Retro Hoops Multiplayer",
    }


@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    await websocket.accept()

    player_id = uuid.uuid4().hex[:10]
    room_code = None
    joined = False

    await websocket.send_json({
        "type": "welcome",
        "player_id": player_id,
    })

    print("Player connected:", player_id)

    try:
        while True:
            try:
                message = await websocket.receive_json()
            except (ValueError, json.JSONDecodeError):
                await websocket.send_json({
                    "type": "error",
                    "message": "Invalid JSON",
                })
                continue

            action = message.get("type")

            if action == "join":

                if joined:
                    await websocket.send_json({
                        "type": "error",
                        "message": "Already in a room",
                    })
                    continue

                requested_room = str(
                    message.get("room", "")
                ).strip().upper()

                create = bool(message.get("create"))

                name = clean_name(message.get("name"))

                if create or not requested_room:
                    requested_room = make_room_code()
                    rooms[requested_room] = {}
                    room_games[requested_room] = {}

                room = rooms.get(requested_room)

                if room is None:
                    await websocket.send_json({
                        "type": "error",
                        "message": "Room not found",
                    })
                    continue

                if len(room) >= MAX_PLAYERS_PER_ROOM:
                    await websocket.send_json({
                        "type": "error",
                        "message": "Room is full (10 players max)",
                    })
                    continue

                room_code = requested_room

                player = {
                    "id": player_id,
                    "name": name,
                    "x": 450.0,
                    "y": 325.0,
                    "team": len(room) % 2,
                    "number": len(room) + 1,
                    "moving": False,
                    "action": "idle",
                }

                room[player_id] = player
                connections[player_id] = websocket
                joined = True

                await websocket.send_json({
                    "type": "joined",
                    "player_id": player_id,
                    "room": room_code,
                    "team": player["team"],
                    "player_count": len(room),
                })

                task = room_tasks.get(room_code)

                if task is None or task.done():
                    room_tasks[room_code] = asyncio.create_task(
                        broadcast_room(room_code)
                    )

                print(
                    f"{name} joined room {room_code}"
                )

            elif action == "state":

                if not joined:
                    await websocket.send_json({
                        "type": "error",
                        "message": "Join a room first",
                    })
                    continue

                room = rooms.get(room_code, {})
                player = room.get(player_id)

                if player:
                    try:
                        player["x"] = max(
                            30.0,
                            min(
                                870.0,
                                float(message.get("x", player["x"]))
                            )
                        )

                        player["y"] = max(
                            30.0,
                            min(
                                620.0,
                                float(message.get("y", player["y"]))
                            )
                        )

                    except (TypeError, ValueError):
                        pass

                    player["moving"] = bool(
                        message.get("moving", False)
                    )

                    player["action"] = str(
                        message.get("action", "idle")
                    )[:20]

            elif action == "game_state":

                if not joined:
                    continue

                game = message.get("game", {})

                if isinstance(game, dict):
                    room_games[room_code] = game

            elif action == "ping":

                await websocket.send_json({
                    "type": "pong",
                    "time": message.get("time"),
                })

            elif action == "leave":

                break

    except WebSocketDisconnect:
        print("Player disconnected:", player_id)

    except Exception as error:
        print("Connection error:", error)

    finally:
        if joined and room_code is not None:
            remove_player(player_id, room_code)

        print("Connection closed:", player_id)


if __name__ == "__main__":
    import uvicorn

    port = int(os.environ.get("PORT", 10000))

    uvicorn.run(
        app,
        host="0.0.0.0",
        port=port,
    )
