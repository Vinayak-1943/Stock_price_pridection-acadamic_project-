# Stock Price Predictor (Streamlit App)

AI-powered stock price forecasting with LSTM neural networks, live Yahoo Finance news sentiment, and zero-setup automated email & push alerts.

## Local Setup

```bash
python -m venv venv
venv\Scripts\activate      # Windows
pip install -r requirements.txt
copy .env.example .env     # Add EMAIL_WEBHOOK_URL (or BREVO_API_KEY)
streamlit run app.py
```

## Deploy to Streamlit Community Cloud (Free)

1. Push this repository to **GitHub** (`.gitignore` already excludes `.env`, `users.json`, and local logs).
2. Go to [share.streamlit.io](https://share.streamlit.io) and sign in with GitHub.
3. Click **Create app** → select your repository → branch `main` → main file path `app.py`.
4. Click **Advanced settings**:
   - **Python version:** choose `3.11` or `3.12` (recommended for TensorFlow compatibility).
   - **Secrets:** paste:
     ```toml
     EMAIL_WEBHOOK_URL = "https://script.google.com/macros/s/YOUR_URL/exec"
     ```
5. Click **Deploy!**
