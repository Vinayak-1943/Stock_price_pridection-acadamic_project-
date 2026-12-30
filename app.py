# app.py - Streamlit Stock Predictor with Email Price Alerts (Login Email Removed)
import html
import streamlit as st
from auth import register_user, login_user, get_current_user, logout_user
from utils import fetch_stock_data, fetch_current_price
from model import train_and_predict
from news import fetch_news_and_sentiment
from email_alert import (
    get_email_backend_status,
    send_auto_email,
    send_ntfy_alert,
    send_discord_alert,
    send_telegram_alert,
    send_local_alert,
    get_or_create_ntfy_topic,
    save_ntfy_topic,
    load_alert_logs,
)
import pandas as pd
import yfinance as yf

st.set_page_config(page_title="Stock Predictor", page_icon="📈", layout="wide")


def _apply_aesthetic_theme():
    st.markdown(
        """
        <style>
        @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');

        @keyframes auroraDrift {
            0%   { background-position: 0% 50%, 100% 20%, 50% 100%, 0 0, 0 0, 0 0; }
            50%  { background-position: 20% 35%, 80% 35%, 40% 85%, 0 0, 0 0, 0 0; }
            100% { background-position: 0% 50%, 100% 20%, 50% 100%, 0 0, 0 0, 0 0; }
        }

        /* Full-viewport atmospheric midnight fintech canvas */
        .stApp {
            font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
            color: #e2e8f0;
            background-color: #070b14;
            background-image:
                radial-gradient(650px circle at 12% 14%, rgba(16, 185, 129, 0.16), transparent 60%),
                radial-gradient(700px circle at 88% 12%, rgba(99, 102, 241, 0.18), transparent 62%),
                radial-gradient(800px circle at 52% 95%, rgba(6, 182, 212, 0.13), transparent 60%),
                linear-gradient(rgba(148, 163, 184, 0.045) 1px, transparent 1px),
                linear-gradient(90deg, rgba(148, 163, 184, 0.045) 1px, transparent 1px),
                linear-gradient(160deg, #060a13 0%, #0b1324 52%, #071620 100%);
            background-size: 140% 140%, 140% 140%, 140% 140%, 44px 44px, 44px 44px, 100% 100%;
            background-attachment: fixed;
            animation: auroraDrift 22s ease-in-out infinite;
        }

        /* Transparent top bar so background flows edge-to-edge */
        [data-testid="stHeader"] {
            background: transparent;
        }

        [data-testid="stToolbar"] {
            color: #cbd5e1;
        }

        /* Comfortable spacing on main content */
        .block-container {
            padding-top: 2.2rem;
            padding-bottom: 3rem;
            max-width: 1180px;
        }

        /* Frosted glass sidebar */
        [data-testid="stSidebar"] {
            background: rgba(9, 15, 29, 0.72);
            backdrop-filter: blur(20px);
            -webkit-backdrop-filter: blur(20px);
            border-right: 1px solid rgba(148, 163, 184, 0.14);
            box-shadow: 4px 0 30px rgba(2, 6, 23, 0.35);
        }

        [data-testid="stSidebar"] > div:first-child {
            background: transparent;
        }

        /* High-contrast refined typography */
        h1 {
            background: linear-gradient(95deg, #f8fafc 0%, #a7f3d0 52%, #67e8f9 100%);
            -webkit-background-clip: text;
            -webkit-text-fill-color: transparent;
            font-weight: 800 !important;
            letter-spacing: -0.025em;
            margin-bottom: 0.4rem !important;
        }

        h2, h3 {
            color: #f1f5f9 !important;
            font-weight: 700 !important;
            letter-spacing: -0.015em;
        }

        p, label, [data-testid="stMarkdownContainer"] {
            color: #e2e8f0;
        }

        [data-testid="stCaptionContainer"], .stCaption {
            color: #94a3b8 !important;
        }

        /* Sleek links */
        a {
            color: #34d399 !important;
            text-decoration: none;
            font-weight: 500;
        }
        a:hover {
            color: #67e8f9 !important;
            text-decoration: underline;
        }

        /* Glassmorphic inputs & selectboxes */
        div[data-baseweb="input"] > div,
        div[data-baseweb="base-input"] > div,
        div[data-baseweb="select"] > div {
            background: rgba(15, 23, 42, 0.68) !important;
            border: 1px solid rgba(148, 163, 184, 0.22) !important;
            border-radius: 10px !important;
            color: #f8fafc !important;
            backdrop-filter: blur(10px);
            transition: border-color 0.2s ease, box-shadow 0.2s ease;
        }

        div[data-baseweb="input"] > div:focus-within,
        div[data-baseweb="select"] > div:focus-within {
            border-color: rgba(16, 185, 129, 0.65) !important;
            box-shadow: 0 0 0 3px rgba(16, 185, 129, 0.16) !important;
        }

        div[data-baseweb="input"] input,
        div[data-baseweb="base-input"] input,
        div[data-baseweb="select"] span,
        div[data-baseweb="select"] div {
            color: #f8fafc !important;
        }

        /* Keep dropdown menus dark and legible */
        div[data-baseweb="popover"] > div,
        ul[role="listbox"] {
            background: rgba(15, 23, 42, 0.96) !important;
            border: 1px solid rgba(148, 163, 184, 0.2) !important;
            border-radius: 10px !important;
            backdrop-filter: blur(14px);
        }

        ul[role="listbox"] li {
            color: #e2e8f0 !important;
        }

        ul[role="listbox"] li:hover {
            background: rgba(16, 185, 129, 0.18) !important;
        }

        /* Tactile gradient buttons */
        .stButton > button {
            background: linear-gradient(135deg, #059669 0%, #0891b2 100%) !important;
            color: #ffffff !important;
            border: 1px solid rgba(167, 243, 208, 0.24) !important;
            border-radius: 10px !important;
            font-weight: 600 !important;
            padding: 0.5rem 1.2rem !important;
            box-shadow: 0 6px 20px rgba(6, 182, 212, 0.22);
            transition: transform 0.18s ease, box-shadow 0.18s ease, filter 0.18s ease;
        }

        .stButton > button:hover {
            transform: translateY(-1px);
            box-shadow: 0 10px 26px rgba(16, 185, 129, 0.32);
            filter: brightness(1.06);
        }

        .stButton > button:active {
            transform: translateY(0px);
        }

        /* Glass card containers for expanders, charts, dataframes, and alerts */
        [data-testid="stExpander"] {
            background: rgba(15, 23, 42, 0.55);
            border: 1px solid rgba(148, 163, 184, 0.16);
            border-radius: 14px;
            backdrop-filter: blur(14px);
            -webkit-backdrop-filter: blur(14px);
            overflow: hidden;
        }

        [data-testid="stExpander"] summary {
            color: #f1f5f9 !important;
            font-weight: 600;
        }

        [data-testid="stAlert"] {
            border-radius: 12px;
            backdrop-filter: blur(12px);
            border: 1px solid rgba(148, 163, 184, 0.18);
        }

        [data-testid="stVegaLiteChart"],
        [data-testid="stDataFrame"] {
            background: rgba(11, 18, 34, 0.58);
            border: 1px solid rgba(148, 163, 184, 0.15);
            border-radius: 14px;
            padding: 12px;
            backdrop-filter: blur(12px);
            box-shadow: 0 12px 32px rgba(2, 6, 23, 0.3);
        }

        /* Aesthetic logged-out hero card */
        .hero-card {
            margin: 5vh auto 0 auto;
            max-width: 680px;
            padding: 2.8rem 2.6rem;
            border-radius: 22px;
            background: linear-gradient(145deg, rgba(15, 23, 42, 0.72), rgba(7, 22, 32, 0.62));
            border: 1px solid rgba(148, 163, 184, 0.18);
            box-shadow: 0 24px 60px rgba(2, 6, 23, 0.5), inset 0 1px 0 rgba(255, 255, 255, 0.06);
            backdrop-filter: blur(22px);
            -webkit-backdrop-filter: blur(22px);
            text-align: center;
        }

        .hero-badge {
            display: inline-block;
            padding: 0.32rem 0.9rem;
            border-radius: 999px;
            font-size: 0.78rem;
            font-weight: 600;
            letter-spacing: 0.06em;
            text-transform: uppercase;
            color: #6ee7b7;
            background: rgba(16, 185, 129, 0.14);
            border: 1px solid rgba(16, 185, 129, 0.32);
            margin-bottom: 1.1rem;
        }

        .hero-title {
            font-size: 2.45rem;
            font-weight: 800;
            letter-spacing: -0.03em;
            line-height: 1.15;
            margin: 0 0 0.85rem 0;
            background: linear-gradient(95deg, #f8fafc 0%, #a7f3d0 50%, #67e8f9 100%);
            -webkit-background-clip: text;
            -webkit-text-fill-color: transparent;
        }

        .hero-subtitle {
            color: #94a3b8;
            font-size: 1.05rem;
            line-height: 1.6;
            margin: 0 auto 1.6rem auto;
            max-width: 520px;
        }

        .hero-pills {
            display: flex;
            flex-wrap: wrap;
            justify-content: center;
            gap: 0.6rem;
        }

        .hero-pill {
            padding: 0.42rem 0.9rem;
            border-radius: 999px;
            font-size: 0.84rem;
            color: #cbd5e1;
            background: rgba(30, 41, 59, 0.62);
            border: 1px solid rgba(148, 163, 184, 0.18);
        }

        /* News cards & sentiment badges */
        [data-testid="stMetric"] {
            background: rgba(15, 23, 42, 0.56);
            border: 1px solid rgba(148, 163, 184, 0.16);
            border-radius: 12px;
            padding: 12px 16px;
            backdrop-filter: blur(12px);
        }

        [data-testid="stMetricLabel"] {
            color: #94a3b8 !important;
        }

        [data-testid="stMetricValue"] {
            color: #f8fafc !important;
        }

        .news-card {
            background: rgba(15, 23, 42, 0.58);
            border: 1px solid rgba(148, 163, 184, 0.16);
            border-radius: 14px;
            padding: 14px 18px;
            margin-bottom: 12px;
            backdrop-filter: blur(14px);
            -webkit-backdrop-filter: blur(14px);
            transition: border-color 0.2s ease, transform 0.2s ease;
        }

        .news-card:hover {
            border-color: rgba(52, 211, 153, 0.45);
            transform: translateY(-1px);
        }

        .news-title {
            font-size: 0.98rem;
            font-weight: 600;
            line-height: 1.4;
            margin: 0 0 8px 0;
            color: #f1f5f9;
        }

        .news-title a {
            color: #f1f5f9 !important;
            text-decoration: none;
        }

        .news-title a:hover {
            color: #34d399 !important;
            text-decoration: underline;
        }

        .news-meta {
            display: flex;
            flex-wrap: wrap;
            align-items: center;
            gap: 10px;
            font-size: 0.8rem;
            color: #94a3b8;
        }

        .sentiment-pill {
            display: inline-block;
            padding: 2px 10px;
            border-radius: 999px;
            font-size: 0.75rem;
            font-weight: 600;
            letter-spacing: 0.02em;
        }

        .sentiment-positive {
            color: #6ee7b7;
            background: rgba(16, 185, 129, 0.16);
            border: 1px solid rgba(16, 185, 129, 0.35);
        }

        .sentiment-negative {
            color: #fda4af;
            background: rgba(244, 63, 94, 0.16);
            border: 1px solid rgba(244, 63, 94, 0.35);
        }

        .sentiment-neutral {
            color: #cbd5e1;
            background: rgba(148, 163, 184, 0.14);
            border: 1px solid rgba(148, 163, 184, 0.3);
        }

        /* Subtle dark scrollbar */
        ::-webkit-scrollbar { width: 8px; height: 8px; }
        ::-webkit-scrollbar-track { background: rgba(7, 11, 20, 0.6); }
        ::-webkit-scrollbar-thumb { background: rgba(100, 116, 139, 0.45); border-radius: 999px; }
        ::-webkit-scrollbar-thumb:hover { background: rgba(16, 185, 129, 0.6); }
        </style>
        """,
        unsafe_allow_html=True,
    )


@st.cache_data(ttl=300, show_spinner=False)
def _cached_fetch_news(symbol: str, max_items: int = 15):
    return fetch_news_and_sentiment(symbol, max_items=max_items)


_apply_aesthetic_theme()

# -------------------------
# Authentication
# -------------------------
if "auth_user" not in st.session_state:
    st.session_state.auth_user = None

st.sidebar.title("User")

menu = (
    st.sidebar.selectbox("Menu", ["Login", "Register", "Dashboard"])
    if st.session_state.auth_user is None
    else "Dashboard"
)

# --------------------------------
# REGISTER
# --------------------------------
if menu == "Register":
    st.sidebar.subheader("Create account")
    username = st.sidebar.text_input("Username")
    email = st.sidebar.text_input("Email")
    password = st.sidebar.text_input("Password", type="password")

    if st.sidebar.button("Register"):
        success, msg = register_user(username.strip(), email.strip(), password)
        if success:
            st.sidebar.success(msg)
        else:
            st.sidebar.error(msg)

# --------------------------------
# LOGIN (NO EMAIL ALERT)
# --------------------------------
elif menu == "Login":
    st.sidebar.subheader("Login")

    email = st.sidebar.text_input("Email")
    password = st.sidebar.text_input("Password", type="password")

    if st.sidebar.button("Login"):
        success, msg = login_user(email.strip(), password)

        if success:
            user_email = email.strip()
            st.session_state.auth_user = user_email
            email_ready, _ = get_email_backend_status()
            if email_ready:
                ok_login, _ = send_auto_email(
                    user_email,
                    "Stock Predictor — Login Successful",
                    f"Hello,\n\nYou just signed in to Stock Predictor as {user_email}.\nYou will automatically receive price alerts at this email address.",
                )
                st.session_state.login_email_toast = (
                    "Welcome email sent to your inbox." if ok_login else None
                )
            st.rerun()

        else:
            st.sidebar.error(msg)

# -------------------------
# DASHBOARD
# -------------------------
if st.session_state.auth_user:

    st.sidebar.write(f"Logged in as: {st.session_state.auth_user}")
    if st.sidebar.button("Logout"):
        logout_user()
        st.session_state.auth_user = None
        st.rerun()

    st.title("📈 Stock Price Predictor + Email Price Alert")

    ticker = st.text_input("Enter Stock Ticker", value="AAPL")

    # ------------------------------------
    # PRICE ALERT SECTION
    # ------------------------------------
    st.subheader("🔔 Price Alert Notifications")

    if st.session_state.get("login_email_toast"):
        st.toast(st.session_state.pop("login_email_toast"), icon="📧")

    email_ready, email_provider = get_email_backend_status()

    channel = st.selectbox(
        "Notification Channel",
        [
            "Email (Automatic — Logged-in Inbox)",
            "Push Notification (ntfy.sh - Instant, No Setup)",
            "Discord Webhook",
            "Telegram Bot",
            "In-App & Local Log Only",
        ],
    )

    col1, col2 = st.columns(2)

    with col1:
        target_price = st.number_input("Target Price", min_value=0.0, format="%.2f")

    alert_target_cfg = {}
    with col2:
        if channel.startswith("Email (Automatic"):
            email_alert_to = st.text_input(
                "Alert Email",
                value=st.session_state.auth_user or "",
            )
            alert_target_cfg = {"email": email_alert_to.strip()}
            if email_ready:
                st.caption(f"Ready — emails send automatically via **{email_provider}**.")
            else:
                st.caption(
                    "One-time server setup needed: add `EMAIL_WEBHOOK_URL` or `BREVO_API_KEY` "
                    "in `.env` (see `.env.example`) so all users receive emails automatically."
                )
        elif channel.startswith("Push Notification"):
            default_topic = get_or_create_ntfy_topic()
            ntfy_topic = st.text_input("ntfy.sh Topic", value=default_topic)
            if ntfy_topic.strip() and ntfy_topic.strip() != default_topic:
                save_ntfy_topic(ntfy_topic.strip())
            alert_target_cfg = {"topic": ntfy_topic.strip()}
            st.caption(
                f"Subscribe in browser or ntfy mobile app: [https://ntfy.sh/{ntfy_topic.strip()}](https://ntfy.sh/{ntfy_topic.strip()})"
            )
        elif channel == "Discord Webhook":
            discord_webhook = st.text_input("Discord Webhook URL", type="password")
            alert_target_cfg = {"webhook_url": discord_webhook.strip()}
        elif channel == "Telegram Bot":
            tg_token = st.text_input("Bot Token", type="password")
            tg_chat_id = st.text_input("Chat ID")
            alert_target_cfg = {"bot_token": tg_token.strip(), "chat_id": tg_chat_id.strip()}
        else:
            st.info("Alerts will appear in-app and be saved to `alert_logs.json`.")

    def _dispatch_alert(selected_channel, cfg, subject, body):
        if selected_channel.startswith("Email (Automatic"):
            return send_auto_email(cfg.get("email", ""), subject, body)
        if selected_channel.startswith("Push Notification"):
            return send_ntfy_alert(cfg.get("topic", ""), subject, body)
        if selected_channel == "Discord Webhook":
            return send_discord_alert(cfg.get("webhook_url", ""), subject, body)
        if selected_channel == "Telegram Bot":
            return send_telegram_alert(cfg.get("bot_token", ""), cfg.get("chat_id", ""), subject, body)
        return send_local_alert(subject, body)

    def _has_valid_target(selected_channel, cfg):
        if selected_channel.startswith("Email (Automatic"):
            return bool(cfg.get("email"))
        if selected_channel.startswith("Push Notification"):
            return bool(cfg.get("topic"))
        if selected_channel == "Discord Webhook":
            return bool(cfg.get("webhook_url"))
        if selected_channel == "Telegram Bot":
            return bool(cfg.get("bot_token") and cfg.get("chat_id"))
        return True

    if st.button("Set Price Alert"):
        if target_price > 0 and _has_valid_target(channel, alert_target_cfg):
            msg = (
                f"Price Alert Activated!\n"
                f"Stock: {ticker.upper()}\n"
                f"Target Price: ₹{target_price:.2f}\n"
                f"You will receive an alert when price hits your target."
            )

            success, response = _dispatch_alert(
                channel,
                alert_target_cfg,
                f"Price Alert Activated for {ticker.upper()}",
                msg,
            )

            if success:
                st.toast(f"Alert activated for {ticker.upper()}!", icon="🔔")
                st.success(f"Price alert set! Notification sent via {channel}.")
                if response.get("url"):
                    st.caption(f"Open to view notifications: [{response['url']}]({response['url']})")
            else:
                st.error(f"Notification failed via {channel}.")
                st.json(response)

            # Save alert settings in session
            st.session_state.alert_ticker = ticker.strip().upper()
            st.session_state.alert_target = target_price
            st.session_state.alert_channel = channel
            st.session_state.alert_target_cfg = alert_target_cfg
        else:
            st.warning("Enter a target price greater than 0 and fill in the destination field.")

    # ------------------------------------
    # CHECK PRICE NOW BUTTON
    # ------------------------------------
    if st.button("Check Price Now (Send Alert if hit)"):

        if "alert_ticker" not in st.session_state:
            st.error("No price alert set yet.")
        else:
            alert_sym = st.session_state.alert_ticker.strip().upper()
            current_price, currency, price_err = fetch_current_price(alert_sym)

            if current_price is None:
                st.error(
                    f"Unable to fetch current price for **{alert_sym}** ({price_err}). "
                    "Tip: verify the ticker symbol (for NSE Indian stocks add `.NS`, e.g. `INFY.NS` or `RELIANCE.NS`)."
                )
            else:
                curr_prefix = "₹" if currency == "INR" else ("$" if currency == "USD" else (f"{currency} " if currency else ""))
                st.write(f"Current Price ({alert_sym}): **{curr_prefix}{current_price:.2f}**")

                if current_price >= st.session_state.alert_target:
                    alert_msg = (
                        f"PRICE ALERT!\n"
                        f"{alert_sym} reached {curr_prefix}{current_price:.2f}\n"
                        f"Target Price: {curr_prefix}{st.session_state.alert_target:.2f}"
                    )
                    saved_channel = st.session_state.get("alert_channel", channel)
                    saved_cfg = st.session_state.get("alert_target_cfg", alert_target_cfg)
                    success, response = _dispatch_alert(
                        saved_channel,
                        saved_cfg,
                        f"PRICE ALERT - {alert_sym}",
                        alert_msg,
                    )

                    if success:
                        st.toast(
                            f"{alert_sym} hit {curr_prefix}{current_price:.2f}!",
                            icon="🚨",
                        )
                        st.success(f"Price Target HIT! Alert sent via {saved_channel}.")
                    else:
                        st.error(f"Failed to send price alert via {saved_channel}.")
                        st.json(response)
                else:
                    st.info(
                        f"Target not reached yet ({curr_prefix}{current_price:.2f} < {curr_prefix}{st.session_state.alert_target:.2f})."
                    )

    with st.expander("Recent Alert Logs"):
        logs = load_alert_logs()
        if logs:
            st.dataframe(pd.DataFrame(reversed(logs)), width="stretch")
        else:
            st.caption("No alerts logged yet.")

    # ------------------------------------
    # LIVE NEWS & SENTIMENT SECTION
    # ------------------------------------
    active_ticker = ticker.strip().upper() or "AAPL"
    st.subheader(f"📰 News & Sentiment — {active_ticker}")

    n_col1, n_col2, n_col3 = st.columns([2, 2, 1])
    with n_col1:
        news_limit = st.slider("Articles to display", 3, 15, 6)
    with n_col2:
        sentiment_filter = st.selectbox(
            "Filter by sentiment",
            ["All", "Positive", "Neutral", "Negative"],
        )
    with n_col3:
        st.write("")
        st.write("")
        if st.button("Refresh News"):
            _cached_fetch_news.clear()
            st.rerun()

    news_items = _cached_fetch_news(active_ticker, max_items=15)

    if not news_items:
        st.info(f"No recent news found for **{active_ticker}** right now.")
    else:
        pos_count = sum(1 for item in news_items if item["label"] == "Positive")
        neu_count = sum(1 for item in news_items if item["label"] == "Neutral")
        neg_count = sum(1 for item in news_items if item["label"] == "Negative")
        avg_pol = sum(item["polarity"] for item in news_items) / len(news_items)

        m1, m2, m3, m4 = st.columns(4)
        m1.metric("Total Headlines", len(news_items))
        m2.metric("Positive", pos_count)
        m3.metric("Neutral / Negative", f"{neu_count} / {neg_count}")
        m4.metric("Avg Sentiment", f"{avg_pol:+.3f}")

        filtered_news = (
            news_items
            if sentiment_filter == "All"
            else [item for item in news_items if item["label"] == sentiment_filter]
        )
        filtered_news = filtered_news[:news_limit]

        if not filtered_news:
            st.caption(f"No **{sentiment_filter}** articles found for {active_ticker}.")
        else:
            for item in filtered_news:
                safe_title = html.escape(item.get("title", "Untitled"))
                link = item.get("link", "")
                published = html.escape(item.get("published", ""))
                label = item.get("label", "Neutral")
                polarity = item.get("polarity", 0.0)
                pill_cls = f"sentiment-{label.lower()}"
                title_html = (
                    f'<a href="{html.escape(link, quote=True)}" target="_blank" rel="noopener noreferrer">{safe_title}</a>'
                    if link.startswith(("http://", "https://"))
                    else safe_title
                )
                date_html = f"<span>🕒 {published}</span>" if published else ""
                st.markdown(
                    f"""
                    <div class="news-card">
                        <div class="news-title">{title_html}</div>
                        <div class="news-meta">
                            <span class="sentiment-pill {pill_cls}">{html.escape(label)}</span>
                            <span>Polarity: {polarity:+.3f}</span>
                            {date_html}
                        </div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )

    # ------------------------------------
    # PREDICTION SYSTEM
    # ------------------------------------
    st.subheader("🔮 Stock Prediction")

    days_to_predict = st.slider("Days to Predict", 1, 30, 5)
    sequence_length = st.number_input("Sequence Length", 10, 120, 60)
    epochs = st.number_input("Training Epochs", 1, 50, 10)

    if st.button("Fetch & Predict"):
        data = fetch_stock_data(ticker.upper())

        if data is None or data.empty:
            st.error("Invalid ticker or no data found.")
        else:
            st.subheader("Historical Closing Prices")
            st.line_chart(data["Close"])

            st.subheader("Model Training & Prediction")
            try:
                preds, confs, pred_dates, news_summary = train_and_predict(
                    data["Close"].values,
                    sequence_length=sequence_length,
                    days_to_predict=days_to_predict,
                    epochs=int(epochs),
                    ticker=ticker.upper(),
                )
            except Exception as e:
                st.error(f"Prediction failed: {e}")
                st.stop()

            df_preds = pd.DataFrame({
                "date": pred_dates,
                "predicted_close": preds,
                "confidence": confs
            }).set_index("date")

            st.line_chart(df_preds["predicted_close"])
            st.dataframe(df_preds)

            if news_summary:
                avg_sent = sum(n["polarity"] for n in news_summary) / len(news_summary)
                st.caption(
                    f"Forecast adjusted using {len(news_summary)} {ticker.upper()} news headlines "
                    f"(avg sentiment polarity: {avg_sent:+.3f})."
                )

else:
    st.markdown(
        """
        <div class="hero-card">
            <div class="hero-badge">Market Intelligence &amp; Alerts</div>
            <h1 class="hero-title">Stock Price Predictor</h1>
            <p class="hero-subtitle">
                Forecast upcoming market moves with LSTM neural networks, sentiment signals,
                and real-time price alerts delivered straight to your browser or phone.
            </p>
            <div class="hero-pills">
                <span class="hero-pill">📈 LSTM Forecasting</span>
                <span class="hero-pill">📰 News Sentiment</span>
                <span class="hero-pill">🔔 Live Push Alerts</span>
            </div>
            <p style="color:#64748b; font-size:0.9rem; margin-top:1.8rem; margin-bottom:0;">
                Use the sidebar on the left to sign in or create an account.
            </p>
        </div>
        """,
        unsafe_allow_html=True,
    )
#streamlit run app.py