
import json
import time
import websocket

SERVER_URL = "ws://127.0.0.1:10000/ws"

connection = None

try:
    print("Connecting to Retro Hoops server...")

    connection = websocket.create_connection(
        SERVER_URL,
        timeout=5
    )

    welcome = json.loads(connection.recv())
    print("WELCOME:", welcome)

    connection.send(json.dumps({
        "type": "join",
        "create": True,
        "name": "BetaTester"
    }))

    joined = False
    snapshot = False
    deadline = time.time() + 6

    while time.time() < deadline and not snapshot:
        message = json.loads(connection.recv())

        print("SERVER MESSAGE:", message)

        if message.get("type") == "joined":
            joined = True

        if message.get("type") == "snapshot":
            snapshot = True

    if joined and snapshot:
        print("\nSUCCESS! Room created and player snapshot received.")
    else:
        print("\nTEST FAILED: Room or snapshot was not received.")

except Exception as error:
    print("\nCONNECTION TEST ERROR:", error)

finally:
    if connection is not None:
        connection.close()
