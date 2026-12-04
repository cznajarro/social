from flask import Flask, render_template, request

app = Flask(__name__)

@app.route("/", methods=["GET", "POST"])
def index():
    if request.method == "POST":
        content = request.form.get("content", "").strip()

        if not content:
            return "Post cannot be empty.", 400

        if len(content) > 200:
            return "Post cannot exceed 200 characters.", 400

        print(content)

    return render_template("index.html")
