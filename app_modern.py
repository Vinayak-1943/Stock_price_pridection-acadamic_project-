# app_modern.py
"""
Modern Streamlit UI for your Stock Predictor app.
Safe: uses the same backend modules you already have (auth.py, utils.py, model.py, news.py, email_alert.py).
Place this file alongside your existing project files and run:
    streamlit run app_modern.py
"""

import streamlit as st
import pandas as pd
import yfinance as yf
import traceback
from datetime import datetime

# Defensive imports: if any backend import fails, show a friendly message in the UI
_backend_ok = True
_import_errors = []

try:
    from auth import register_user, login_user, logout_user, get_current_user  # :contentReference[oaicite:0]{index=0}
except Exception as e:
    _backend_ok = False
    _import_errors.append(("auth", str(e)))

try:
    from utils import fetch_stock_data, next_business_days  # :contentReference[oaicite:1]{index=1}
except Exception as e:
    _backend_ok = False
    _import_errors.append(("utils", str(e)))

try:
    from model import train_and_predict  # :contentReference[oaicite:2]{index=2}
except Exception as e:
    _backend_ok = False
    _import_errors.append(("model", str(e)))

try:
    from news import fetch_news_and_sentiment  # :contentReference[oaicite:3]{index=3}
except Exception as e:
    # If news fails, treat as non-fatal (we can show a message and continue)
    _import_errors.append(("news", str(e)))
    fetch_news_and_sentiment = lambda *a, **k: []

try:
    # Your uploaded email alert implementation (may be named email_alert.py or backend/alerts.py)
    # We try both common names (email_alert.py used in original app).
    from email_alert import send_email_alert  # :contentReference[oaicite:4]{index=4}
except Exception as e:
    # try alternate name (alerts.py in backend)
    from email_alert import send_email_alert


# Page config & theme
st.set_page_config(page_title="Stock Predictor — Modern UI", page_icon="📈", layout="wide")

# Modern CSS for cards, spacing and typography
st.markdown(
    """
    <style>
    :root { --primary: #1F4E79; --muted: #7B8794; --bg: #F6F8FB; --card: #FFFFFF; }
    .stApp { background: var(--bg); }
    .card { background: var(--card); padding: 18px; border-radius: 12px;
            box-shadow: 0 6px 18px rgba(15,23,42,0.06); margin-bottom: 18px; }
    .card h2 { color: var(--primary); margin: 0 0 8px 0; }
    .muted { color: var(--muted); font-size: 0.95rem; }
    .big-title { font-size: 28px; font-weight:700; color: var(--primary); margin-bottom: 6px; }
    .small { font-size: 0.9rem; color: var(--muted); }
    .sidebar .stButton>button { width: 100%; }
    </style>
    """,
    unsafe_allow_html=True,
)

# Helper: show backend import errors
def _show_backend_warnings():
    if not _backend_ok:
        st.error("Some backend modules failed to import — the app may be partially disabled.")
        with st.expander("See import errors"):
            for name, err in _import_errors:
                st.write(f"**{name}** import error:")
                st.code(err)
        st.stop()

# If critical backend imports failed, show friendly error and stop
if not _backend_ok:
    _show_backend_warnings()

# --- Session defaults ---
if "auth_user" not in st.session_state:
    st.session_state.auth_user = None

# keep alert persistence in session (demo)
if "alerts" not in st.session_state:
    st.session_state.alerts = []

# Top bar
header_col1, header_col2 = st.columns([3, 1])
with header_col1:
    st.markdown("<div class='big-title'>📈 Stock Predictor — Modern</div>", unsafe_allow_html=True)
    st.markdown("<div class='small'>Predict, monitor price alerts, and receive email notifications — demo UI</div>", unsafe_allow_html=True)
with header_col2:
    if st.session_state.auth_user:
        st.markdown(f"**Logged in as**  \n{st.session_state.auth_user}")
    else:
        st.markdown("<div class='muted'>Not logged in</div>", unsafe_allow_html=True)

st.write("")  # small spacer

# ==========================
# Sidebar (Account + Navigation)
# ==========================
with st.sidebar:
    st.markdown("<h2 style='color:#1F4E79'>🔐 Account</h2>", unsafe_allow_html=True)
    if st.session_state.auth_user is None:
        nav_choice = st.radio("Go to", ("Login", "Register", "Dashboard (requires login)"))
    else:
        nav_choice = st.radio("Go to", ("Dashboard", "Logout"))

    st.markdown("---")
    st.markdown("**Quick actions**")
    if st.button("Open App Homepage"):
        st.experimental_rerun()

    st.markdown("---")
    st.markdown("<div class='small'>Tip: use realistic tickers like AAPL or INFY.NS</div>", unsafe_allow_html=True)

# -------------------------
# REGISTER view
# -------------------------
if (nav_choice == "Register") and (st.session_state.auth_user is None):
    st.markdown("<div class='card'><h2>Create an account</h2>", unsafe_allow_html=True)
    with st.form("register_form", clear_on_submit=False):
        r_username = st.text_input("Username")
        r_email = st.text_input("Email")
        r_password = st.text_input("Password", type="password")
        submitted = st.form_submit_button("Create account")
        if submitted:
            ok, msg = register_user(r_username.strip(), r_email.strip(), r_password)
            if ok:
                st.success(msg)
                st.info("You can now login from the sidebar.")
            else:
                st.error(msg)
    st.markdown("</div>", unsafe_allow_html=True)

# -------------------------
# LOGIN view
# -------------------------
elif (nav_choice == "Login") and (st.session_state.auth_user is None):
    st.markdown("<div class='card'><h2>Login</h2>", unsafe_allow_html=True)
    with st.form("login_form", clear_on_submit=False):
        l_email = st.text_input("Email")
        l_password = st.text_input("Password", type="password")
        submitted = st.form_submit_button("Log in")
        if submitted:
            ok, msg = login_user(l_email.strip(), l_password)
            if ok:
                st.session_state.auth_user = l_email.strip()
                st.success("Logged in successfully.")
                # Send login email (best-effort)
                try:
                    send_email_alert(l_email.strip(), "Login Successful", f"Hello {l_email.strip()}, you logged in successfully.")
                    st.success("Login notification email sent.")
                except Exception as e:
                    st.warning(f"Login email failed: {e}")
            else:
                st.error(msg)
    st.markdown("</div>", unsafe_allow_html=True)

# -------------------------
# LOGOUT handling
# -------------------------
elif (nav_choice == "Logout") and st.session_state.auth_user:
    # perform logout
    logout_user()
    st.session_state.auth_user = None
    st.experimental_rerun()

# -------------------------
# DASHBOARD view (after login) OR if user picked Dashboard while logged out
# -------------------------
if st.session_state.auth_user and nav_choice in ("Dashboard", "Dashboard (requires login)"):
    # Dashboard header
    st.markdown("<div class='card'><h2>Dashboard</h2>", unsafe_allow_html=True)

    # Two-column layout: left = predictor, right = alerts & news
    left, right = st.columns([2, 1])

    # -------------------------
    # LEFT: Predictor & History
    # -------------------------
    with left:
        st.markdown("<h3>🔮 Predict Stock Prices</h3>", unsafe_allow_html=True)

        with st.form("predict_form"):
            ticker = st.text_input("Ticker", value="AAPL")
            days_to_predict = st.slider("Days to predict", 1, 15, 5)
            seq_len = st.number_input("Sequence length", value=60, min_value=5, max_value=200, step=1)
            epochs = st.number_input("Epochs (demo)", value=5, min_value=1, max_value=50, step=1)
            submit_predict = st.form_submit_button("Start prediction")

        if submit_predict:
            with st.spinner("Fetching data and running model (demo)..."):
                # fetch data
                data = fetch_stock_data(ticker.upper())
                if data is None or data.empty:
                    st.error("No data found for this ticker. Try a different ticker (e.g., AAPL).")
                else:
                    st.markdown("<div class='card'>", unsafe_allow_html=True)
                    st.markdown("<h4>Historical Close</h4>", unsafe_allow_html=True)
                    try:
                        st.line_chart(data["Close"])
                    except Exception:
                        st.write("Unable to render chart for historical data.")
                    st.markdown("</div>", unsafe_allow_html=True)

                    # run prediction in try/except to avoid crashing UI
                    try:
                        # show fake progress since model.fit may be silent
                        prog = st.progress(0)
                        preds, confs, pred_dates, news_summary = train_and_predict(
                            data["Close"].values,
                            sequence_length=int(seq_len),
                            days_to_predict=int(days_to_predict),
                            epochs=int(epochs),
                            ticker=ticker.upper(),
                        )
                        prog.progress(100)
                        # format results
                        df_preds = pd.DataFrame({
                            "date": pred_dates,
                            "predicted_close": [float(round(p, 2)) for p in preds],
                            "confidence": [float(round(c, 2)) for c in confs]
                        }).set_index("date")

                        st.markdown("<div class='card'>", unsafe_allow_html=True)
                        st.markdown("<h4>Predicted Prices</h4>", unsafe_allow_html=True)
                        st.line_chart(df_preds["predicted_close"])
                        st.dataframe(df_preds)
                        st.markdown("</div>", unsafe_allow_html=True)
                    except Exception as e:
                        st.error(f"Prediction failed: {e}")
                        st.exception(traceback.format_exc())

                    # News summary (best-effort)
                    try:
                        news = fetch_news_and_sentiment(ticker.upper())
                        if news:
                            with st.expander("News & sentiment (summary)"):
                                # if news is list of dicts, show top 5
                                if isinstance(news, list):
                                    for n in news[:6]:
                                        title = n.get("title", str(n))
                                        label = n.get("label", "")
                                        polarity = n.get("polarity", "")
                                        st.write(f"- {title} — **{label}** ({polarity})")
                                else:
                                    st.write(news)
                        else:
                            st.info("No news available (demo).")
                    except Exception as e:
                        st.info("News fetching failed (optional).")

    # -------------------------
    # RIGHT: Alerts, set / check, and saved alerts list
    # -------------------------
    with right:
        st.markdown("<h3>📧 Price Alerts</h3>", unsafe_allow_html=True)

        with st.form("alert_form"):
            alert_ticker = st.text_input("Ticker for alert", value="AAPL")
            alert_target = st.number_input("Target price (₹)", min_value=0.0, format="%.2f")
            alert_email = st.text_input("Notify email", value=st.session_state.auth_user or "")
            set_alert = st.form_submit_button("Activate Alert")

        if set_alert:
            if not alert_email or alert_target <= 0 or not alert_ticker:
                st.error("Please set ticker, positive target price and an email.")
            else:
                # save in session (demo)
                st.session_state.alerts.append({
                    "ticker": alert_ticker.upper(),
                    "target": float(alert_target),
                    "email": alert_email,
                    "created": datetime.now().isoformat(),
                })
                # send activation email (best-effort)
                try:
                    ok, resp = send_email_alert(
                        alert_email,
                        f"Price Alert Activated for {alert_ticker.upper()}",
                        f"Your alert for {alert_ticker.upper()} at ₹{alert_target} is active."
                    )
                    if ok:
                        st.success("Alert activated and confirmation email sent.")
                    else:
                        st.warning(f"Alert activated but email sending returned: {resp}")
                except Exception as e:
                    st.warning(f"Alert saved but email send failed: {e}")

        st.markdown("<div class='card'><h4>Saved Alerts</h4>", unsafe_allow_html=True)
        if st.session_state.alerts:
            for i, a in enumerate(reversed(st.session_state.alerts[-10:])):
                st.markdown(f"- **{a['ticker']}** target ₹{a['target']} → {a['email']} (set {a['created'][:19]})")
        else:
            st.markdown("<div class='small'>No alerts set yet.</div>", unsafe_allow_html=True)
        st.markdown("</div>", unsafe_allow_html=True)

        # Check price now area
        st.markdown("<div style='margin-top:10px'></div>", unsafe_allow_html=True)
        st.markdown("<h4>Check price now</h4>", unsafe_allow_html=True)
        cp_ticker = st.text_input("Ticker to check now", value="AAPL", key="check_price_ticker")
        if st.button("Fetch current price"):
            try:
                stock = yf.Ticker(cp_ticker.upper())
                info = stock.history(period="1d")
                if info.empty:
                    st.error("Unable to fetch current price.")
                else:
                    current_price = float(info["Close"].iloc[-1])
                    st.success(f"Current price for {cp_ticker.upper()}: ₹{current_price:.2f}")

                    # auto-check against saved alerts and email if hit (demo)
                    hits = []
                    for a in st.session_state.alerts:
                        if a["ticker"].upper() == cp_ticker.upper() and current_price >= float(a["target"]):
                            hits.append(a)
                            try:
                                send_email_alert(
                                    a["email"],
                                    f"PRICE ALERT - {a['ticker']}",
                                    f"{a['ticker']} reached ₹{current_price:.2f} (target ₹{a['target']})"
                                )
                            except Exception:
                                st.warning("Failed to send hit email (best-effort).")
                    if hits:
                        st.success(f"{len(hits)} alert(s) matched — emails attempted.")
                    else:
                        st.info("No saved alerts matched this price.")
            except Exception as e:
                st.error(f"Failed to fetch current price: {e}")

    st.markdown("</div>", unsafe_allow_html=True)  # close dashboard card

# -------------------------
# If user not logged in but picked dashboard, show a friendly notice
# -------------------------
elif (nav_choice == "Dashboard (requires login)") and (not st.session_state.auth_user):
    st.info("Please login to access the Dashboard. Use the Login option in the sidebar.")

# -------------------------
# Footer / small help
# -------------------------
st.markdown("---")
st.markdown("Made for demo — your backend logic remains unchanged. Use realistic tickers and set SMTP credentials if you want email sending to work.")
