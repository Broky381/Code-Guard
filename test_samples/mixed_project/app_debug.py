from flask import Flask

app = Flask(__name__)

# Vulnerable: debug mode enabled in production
app.debug = True

@app.get("/")
def home():
    return "hello"

