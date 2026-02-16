import yfinance as yf
import matplotlib.pyplot as plt

import yfinance as yf
import matplotlib.pyplot as plt

def plot_percent_return(symbolA, startdateA, numdaysA, symbolB, startdateB, numdaysB):
    # Download data for the first symbol
    dataA = yf.download(symbolA, start=startdateA, progress=False)
    dataA = dataA['Close'].head(numdaysA)
    
    # Download data for the second symbol
    dataB = yf.download(symbolB, start=startdateB, progress=False)
    dataB = dataB['Close'].head(numdaysB)
    
    # Calculate percentage returns from the starting price
    percent_return_A = ((dataA / dataA.iloc[0]) - 1) * 100
    percent_return_B = ((dataB / dataB.iloc[0]) - 1) * 100
    
    # Create x-axis values
    daysA = list(range(len(percent_return_A)))
    daysB = list(range(len(percent_return_B)))

    # Plotting
    plt.figure(figsize=(10, 6))
    plt.plot(daysA, percent_return_A, label=f'{symbolA} from {startdateA}', marker='o')
    plt.plot(daysB, percent_return_B, label=f'{symbolB} from {startdateB}', marker='x')

    plt.xlabel('Days from Start')
    plt.ylabel('Percent Return (%)')
    plt.title('Stock Percent Return Over Time')
    plt.legend()
    plt.grid()
    plt.show()

# Example call
plot_percent_return('SMH', '2023-10-12', 500, 'ARKK', '2020-02-19', 500)
