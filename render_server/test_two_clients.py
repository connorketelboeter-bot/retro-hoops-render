
import json
import websocket

SERVER_URL = "ws://127.0.0.1:10000/ws"

player1 = None
player2 = None

try:
    print("Connecting Player 1...")
    player1 = websocket.create_connection(SERVER_URL, timeout=5)
    welcome1 = json.loads(player1.recv())
    print("Player 1 connected:", welcome1)

    print("Connecting Player 2...")
    player2 = websocket.create_connection(SERVER_URL, timeout=5)
    welcome2 = json.loads(player2.recv())
    print("Player 2 connected:", welcome2)

    # Player 1 creates a room.
    player1.send(json.dumps({
        "type": "join",
        "create": True,
        "name": "Player One"
    }))

    joined1 = json.loads(player1.recv())
    room_code = joined1["room"]

    print("Player 1 created room:", room_code)

    # Player 2 joins that exact room.
    player2.send(json.dumps({
        "type": "join",
        "create": False,
        "room": room_code,
        "name": "Player Two"
    }))

    joined2 = json.loads(player2.recv())

    print("Player 2 joined:", joined2)

    if joined2.get("room") != room_code:
        raise RuntimeError("Players did not join the same room")

    # Player 1 moves to a new position.
    player1.send(json.dumps({
        "type": "state",
        "x": 123.0,
        "y": 234.0,
        "moving": True,
        "action": "dribble"
    }))

    # Wait for Player 2 to receive Player 1's updated position.
    player2.settimeout(5)

    update_received = False

    while not update_received:
        message = json.loads(player2.recv())

        if message.get("type") != "snapshot":
            continue

        players = message.get("players", [])

        player1_data = next(
            (
                player for player in players
                if player.get("id") == welcome1["player_id"]
            ),
            None
        )

        if player1_data is not None:
            if (
                player1_data.get("x") == 123.0
                and player1_data.get("y") == 234.0
                and player1_data.get("action") == "dribble"
            ):
                update_received = True

    print("\nSUCCESS!")
    print("Both players joined the same room.")
    print("Player 2 received Player 1's updated position.")
    print("Shared multiplayer synchronization is working.")

except Exception as error:
    print("\nTEST FAILED:", error)

finally:
    if player1 is not None:
        player1.close()

    if player2 is not None:
        player2.close()
