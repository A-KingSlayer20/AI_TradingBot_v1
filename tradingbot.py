from lumibot.brokers import Alpaca
from lumibot.backtesting import YahooDataBacktesting
from lumibot.strategies import Strategy
from lumibot.traders import Trader
from datetime import datetime
from alpaca_trade_api import REST
from timedelta import Timedelta
import os

from finbert_utils import estimate_sentiment

from dotenv import load_dotenv
load_dotenv()

API_KEY=os.environ.get("API_KEY")
API_SECRET=os.environ.get("API_SECRET")
BASE_URL=os.environ.get("BASE_URL")

ALPACA_CREDS = {
    "API_KEY":API_KEY,
    "API_SECRET":API_SECRET,
    "PAPER": True
}

class MLTrader(Strategy): #encapsulates the trading logic
    def initialize(self , symbol:str="SPY" , cash_at_risk:float = 0.5):
        self.symbol = symbol
        self.sleeptime = "24H"
        self.last_trade = None 
        self.cash_at_risk = cash_at_risk
        self.api = REST(base_url=BASE_URL , key_id=API_KEY , secret_key=API_SECRET)

    def get_date(self):
        today = self.get_datetime()
        prior_date = today - Timedelta(days=3)

        return today.strftime('%Y-%m-%d') ,  prior_date.strftime('%Y-%m-%d')

    def get_sentiment(self):
        today , prior_date= self.get_date()
        news = self.api.get_news(symbol=self.symbol , start=prior_date , end=today)

        print(f"----news:{news}  ----")

        news = [ev.__dict__["_raw"]["headline"] for ev in news]
        probability , sentiment = estimate_sentiment(news) 

        return probability , sentiment

    def position_sizing(self):
        cash = self.get_cash()
        last_price = self.get_last_price(self.symbol)
        #sizing formula
        quantity = round(cash* self.cash_at_risk / last_price , 0)

        return cash , last_price , quantity
        

    def on_trading_iteration(self): #runs everytime we get new trading data
        cash , last_price , quantity = self.position_sizing()
        probability , sentiment = self.get_sentiment()
        print(probability , sentiment)

        if cash>last_price:
            if sentiment=="positive" and probability > 0.999:
                if self.last_trade == "sell":
                    self.sell_all()

                order = self.create_order(
                    self.symbol ,
                    quantity ,
                    "buy" ,
                    type = "bracket",
                    #Price at which we should sell shares to get a guarantted profit rather than leaving it in market
                    take_profit_price= last_price*1.20,
                    #price at which to sell to avoid further loss in stock value
                    stop_loss_price=last_price*0.95
                )
                self.submit_order(order)
                self.last_trade = "buy"

            elif sentiment=="negative" and probability > 0.999:
                if self.last_trade == "buy":
                    self.sell_all()
                order = self.create_order(
                    self.symbol ,
                    quantity ,
                    "sell" ,
                    type = "bracket",
                    #Price at which we should sell shares to get a guarantted profit rather than leaving it in market
                    take_profit_price= last_price*0.8,
                    #price at which to sell to avoid further loss in stock value
                    stop_loss_price=last_price*1.05
                )
                self.submit_order(order)
                self.last_trade = "sell"
            


start_date = datetime(2025,9,18)
end_date = datetime(2025,10,18)

broker = Alpaca(ALPACA_CREDS)
strategy = MLTrader(name="strat1" , broker=broker , parameters={"symbol":"SPY","cash_at_risk":0.5})

strategy.backtest(YahooDataBacktesting , start_date , end_date ,parameters={"symbol":"SPY","cash_at_risk":0.5} )