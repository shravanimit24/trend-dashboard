"""Sign up and log in, with accounts stored in MongoDB and passwords hashed with bcrypt."""
import re
from datetime import datetime, timedelta, timezone

import bcrypt
import streamlit as st
from pymongo import MongoClient, ReturnDocument
from pymongo.errors import DuplicateKeyError, PyMongoError

from background import background_css

MAX_TRIES, LOCK_MINUTES = 5, 5


@st.cache_resource
def get_users():
    try:
        uri = st.secrets["MONGO_URI"]
    except Exception:
        uri = "mongodb://localhost:27017"  # MongoDB installed on this computer
    users = MongoClient(uri, serverSelectionTimeoutMS=4000)["trend_dashboard"]["users"]
    users.create_index("username", unique=True)
    return users


def strength(password: str):
    """Score from 0 to 4 and a word for it."""
    score = sum([len(password) >= 8, bool(re.search(r"[a-z]", password) and re.search(r"[A-Z]", password)),
                 bool(re.search(r"\d", password)), bool(re.search(r"[^A-Za-z0-9]", password))])
    return score, ["Very weak", "Weak", "Fair", "Good", "Strong"][score]


def sign_up(users, username: str, password: str):
    """Returns an error message, or None when the account was created."""
    username = username.strip().lower()
    if not re.fullmatch(r"[a-z0-9_]{3,20}", username):
        return "Username: 3 to 20 letters, numbers or underscores."
    if not 8 <= len(password.encode()) <= 72 or strength(password)[0] < 3:
        return "Use 8 to 72 characters with at least a Good strength."
    try:
        users.insert_one({"username": username, "password": bcrypt.hashpw(password.encode(), bcrypt.gensalt()),
                          "failed": 0, "locked_until": None})
    except DuplicateKeyError:
        return "That username is taken."
    return None


def log_in(users, username: str, password: str):
    """Returns an error message, or None on success."""
    username = username.strip().lower()
    wrong = "Wrong username or password."
    user = users.find_one({"username": username})
    if not user:
        return wrong
    now = datetime.now(timezone.utc).replace(tzinfo=None)  # MongoDB hands back UTC without a zone
    if user["locked_until"] and user["locked_until"] > now:
        return f"Account locked. Try again in {int((user['locked_until'] - now).total_seconds() // 60) + 1} min."
    if len(password.encode()) <= 72 and bcrypt.checkpw(password.encode(), user["password"]):
        users.update_one({"username": username}, {"$set": {"failed": 0, "locked_until": None}})
        return None
    failed = users.find_one_and_update({"username": username}, {"$inc": {"failed": 1}},
                                       return_document=ReturnDocument.AFTER)["failed"]
    if failed >= MAX_TRIES:
        users.update_one({"username": username},
                         {"$set": {"failed": 0, "locked_until": now + timedelta(minutes=LOCK_MINUTES)}})
        return f"Too many wrong attempts. Locked for {LOCK_MINUTES} minutes."
    return f"{wrong} {MAX_TRIES - failed} tries left."


def require_login():
    """Show the login page and stop the app until someone is logged in."""
    if st.session_state.get("user"):
        return
    st.markdown(background_css(), unsafe_allow_html=True)
    _, middle, _ = st.columns([1, 1.3, 1])
    with middle, st.container(border=True, key="login_card"):
        st.subheader("📈 Trend Dashboard")
        login_tab, signup_tab = st.tabs(["Log in", "Sign up"])
        try:
            with login_tab, st.form("login"):
                name = st.text_input("Username")
                password = st.text_input("Password", type="password")  # the eye icon shows it
                if st.form_submit_button("Log in", type="primary", width="stretch"):
                    error = log_in(get_users(), name, password)
                    if error:
                        st.error(error)
                    else:
                        st.session_state["user"] = name.strip().lower()
                        st.rerun()
            with signup_tab:  # no form here, so the strength meter can update
                name = st.text_input("Choose a username")
                password = st.text_input("Choose a password", type="password")
                if password:
                    score, word = strength(password)
                    st.progress(score / 4, text=f"Strength: {word}")
                if st.button("Create account", width="stretch"):
                    error = sign_up(get_users(), name, password)
                    if error:
                        st.error(error)
                    else:
                        st.success("Account created. Open the Log in tab.")
        except PyMongoError:
            st.error("Cannot reach MongoDB. Check that it is running and your connection string is right.")
    st.stop()
