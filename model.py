# model.py - LSTM model training & predictions
import numpy as np
from tensorflow.keras.models import Sequential
from tensorflow.keras.layers import Input, LSTM, Dense, Dropout
from tensorflow.keras.optimizers import Adam
from tensorflow.keras.losses import MeanSquaredError

from utils import prepare_data, scale_data, next_business_days
from news import fetch_news_and_sentiment


def build_lstm_model(input_shape):
    """
    Builds and compiles a lightweight LSTM model.
    """
    model = Sequential()
    model.add(Input(shape=input_shape))
    model.add(LSTM(64))
    model.add(Dropout(0.2))
    model.add(Dense(1))

    model.compile(
        optimizer=Adam(learning_rate=0.001),
        loss=MeanSquaredError()
    )
    return model


def train_and_predict(series, sequence_length=60, days_to_predict=5, epochs=10, ticker="AAPL"):
    """
    Trains the LSTM model and predicts future stock prices.
    Returns:
      - predictions
      - confidence scores
      - prediction dates
      - news sentiment summary
    """
    # Scale the data
    scaled_data, scaler = scale_data(series)

    # Prepare sequences
    X, y = prepare_data(scaled_data, sequence_length)

    if len(X) < 20:
        raise ValueError("Not enough data for training. Reduce sequence length.")

    # Build model
    model = build_lstm_model((sequence_length, 1))

    # Train (fast training)
    model.fit(X, y, epochs=epochs, batch_size=16, verbose=0)

    # Predict future values iteratively
    last_sequence = scaled_data[-sequence_length:]
    preds_scaled = []
    current_seq = last_sequence.copy()

    for _ in range(days_to_predict):
        pred = model.predict(current_seq.reshape(1, sequence_length, 1), verbose=0)[0][0]
        preds_scaled.append(pred)
        # Append new prediction
        current_seq = np.append(current_seq[1:], pred)

    # Convert back to original scale
    predictions = scaler.inverse_transform(np.array(preds_scaled))

    # Confidence based on variance
    variance = np.var(preds_scaled)
    confidence = 1 - min(1, variance * 10)
    confidences = [confidence] * len(predictions)

    # Sentiment analysis
    news = fetch_news_and_sentiment(ticker)
    if news:
        avg_polarity = np.mean([n["polarity"] for n in news])
        predictions = predictions * (1 + avg_polarity * 0.02)

    # Generate prediction dates
    from datetime import datetime
    today = datetime.today().strftime("%Y-%m-%d")
    pred_dates = next_business_days(today, len(predictions))

    return predictions.tolist(), confidences, pred_dates, news
