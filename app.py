from flask_socketio import SocketIO, join_room as socket_join_room, emit
from flask import Flask, render_template, request
import random
import string
app = Flask(__name__)
rooms = {}
socket_players = {}
questions = [
    {
        "question": "What is the derivative of sin(x)?",
        "options": ["cos(x)", "-cos(x)", "tan(x)", "-sin(x)"],
        "answer": "cos(x)"
    },
    {
        "question": "What is the value of 5 factorial?",
        "options": ["25", "60", "120", "720"],
        "answer": "120"
    },
    {
        "question": "Which data structure follows FIFO?",
        "options": ["Stack", "Queue", "Tree", "Graph"],
        "answer": "Queue"
    }
]
game_states = {}


def send_question(room_code):
    question_index = game_states[room_code]["current_question"]
    question = questions[question_index]
    emit("new_question", {
        "question": question["question"],
        "options": question["options"],
        "question_number": question_index + 1,
        "total_questions": len(questions)
    }, to=room_code)


socketio = SocketIO(app)


@app.route("/")
def home():
    return render_template("index.html")


@app.route("/create", methods=["GET", "POST"])
def create_room():
    if request.method == "POST":
        username = request.form.get("username")
        room_code = ''.join(random.choices(
            string.ascii_uppercase+string.digits, k=6))
        rooms[room_code] = {"host": username,
                            "players": [username]}
        return render_template("lobby.html", username=username, room_code=room_code)
    return render_template("create_room.html")


@app.route("/join", methods=["GET", "POST"])
def join_room():
    if request.method == "POST":
        username = request.form.get("username")
        room_code = request.form.get("room_code").upper()
        if room_code not in rooms:
            return "Room deos not exist"
        rooms[room_code]["players"].append(username)
        return render_template("lobby.html", username=username, room_code=room_code)
    return render_template("join_room.html")


@app.route("/quiz/<room_code>")
def quiz(room_code):
    if room_code not in rooms:
        return "Room does not exist", 404
    return render_template("quiz.html", room_code=room_code)


@socketio.on("join_lobby")
def handle_join_lobby(data):
    room_code = data["room_code"]
    username = data.get("username")
    if room_code in rooms:
        socket_join_room(room_code)
        socket_players[request.sid] = {
            "room_code": room_code,
            "username": username
        }
        emit("update_players", {
             "players": rooms[room_code]["players"],
             "host": rooms[room_code]["host"]}, to=room_code)


@socketio.on("start_quiz")
def handele_start_quiz():
    sid = request.sid
    if sid not in socket_players:
        return
    player = socket_players[sid]
    room_code = player["room_code"]
    username = player["username"]
    if room_code not in rooms:
        return
    if username != rooms[room_code]["host"]:
        print("Unorthorized attempt to start quiz")
        return
    game_states[room_code] = {"current_question": 0,
                              "scores": {
                                  player: 0 for player in rooms[room_code]["players"]
                              },
                              "answered": set()}
    send_question(room_code)
    emit("quiz_started", {
        "room_code": room_code
    }, to=room_code)


@socketio.on("submit_answer")
def handle_submit_answer(data):
    print("SUBMIT ANSWER EVENT RECEIVED!")

    sid = request.sid

    if sid not in socket_players:
        return

    player = socket_players[sid]
    room_code = player["room_code"]
    username = player["username"]

    if room_code not in game_states:
        return

    game = game_states[room_code]

    if sid in game["answered"]:
        return

    question_index = game["current_question"]
    correct_answer = questions[question_index]["answer"]

    submitted_answer = data.get("answer")

    if submitted_answer == correct_answer:

        game["scores"][username] += 1

        emit("answer_result", {
            "correct": True,
            "message": "Correct answer!"
        }, to=sid)

    else:

        emit("answer_result", {
            "correct": False,
            "message": "Wrong answer!"
        }, to=sid)

    game["answered"].add(sid)
    # Get all connected players in this room
    players_in_room = [
        player_sid
        for player_sid, info in socket_players.items()
        if info["room_code"] == room_code
    ]
    print("Room:", room_code)
    print("Answered players:", len(game["answered"]))
    print("Connected players:", len(players_in_room))
    print("Current question:", game["current_question"])

 # Check whether everyone has answered
    if len(game["answered"]) == len(players_in_room):

        game["current_question"] += 1

       # Check whether there are more questions
        if game["current_question"] >= len(questions):

            emit("quiz_finished", {
                "scores": game["scores"]
            }, to=room_code)

            del game_states[room_code]

        else:
            # Reset answered players for the next question
            game["answered"] = set()

            send_question(room_code)


@socketio.on("disconnect")
def handle_disconnect():
    sid = request.sid
    if sid in socket_players:
        player = socket_players.pop(sid)
        room_code = player["room_code"]
        username = player["username"]
        if room_code in rooms:
            rooms[room_code]["players"].remove(username)
            if rooms[room_code]["host"] == username:
                if rooms[room_code]["players"]:
                    rooms[room_code]["host"] = rooms[room_code]["players"][0]
                else:
                    del rooms[room_code]
                    return
            emit("update_players", {
                "players": rooms[room_code]["players"],
                "host": rooms[room_code]["host"]
            }, to=room_code)


if __name__ == "__main__":
    socketio.run(app, debug=True)
