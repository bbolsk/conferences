import yfinance as yf
import pandas as pd

def get_vix_spikes():
    # Download VIX historical data
    vix_data = yf.download("^VIX", start="2000-01-01", interval="1d")
    
    # Flatten MultiIndex columns if necessary
    if isinstance(vix_data.columns, pd.MultiIndex):
        vix_data = vix_data.xs(key="^VIX", axis=1, level="Ticker")
    
    # Print the first few rows for debugging
    print(vix_data.head())
    
    # Ensure the required columns exist
    missing_cols = {"Open", "Close", "High"} - set(vix_data.columns)
    if missing_cols:
        raise ValueError(f"VIX data is missing required columns: {missing_cols}")
    
    # Calculate percentage gap up in the opening price
    vix_data["Gap%"] = (vix_data["Open"] - vix_data["Close"].shift(1)) / vix_data["Close"].shift(1) * 100
    
    # Calculate the rolling 10-day high
    vix_data["10d_High"] = vix_data["High"].shift(1).rolling(window=10).max()
    
    # Filter dates meeting the criteria
    spikes = vix_data[
        (vix_data["Gap%"] > 10) & (vix_data["Open"] > vix_data["10d_High"])
    ]
    
    # Return dates and relevant data
    return spikes[["Open", "Close", "Gap%", "10d_High"]]

# Run the function and display the results
if __name__ == "__main__":
    try:
        spike_data = get_vix_spikes()
        if not spike_data.empty:
            print("Dates with significant VIX spikes:\n")
            print(spike_data)
        else:
            print("No dates found matching the criteria.")
    except ValueError as e:
        print(f"Error: {e}")
