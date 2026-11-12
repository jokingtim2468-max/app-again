//+------------------------------------------------------------------+
//| GoldSwingTrend.mq5                                               |
//| Swing trend follower for XAUUSD H1 (backtested 2024-10 .. 2026-11)|
//| Entry : close breaks prior 20-bar high/low, in EMA200 direction  |
//| Exit  : close crosses prior 10-bar low/high, or 3xATR hard stop  |
//| Size  : same % of equity at every balance (default 1%).          |
//|         If even the minimum lot would risk more than InpMaxRisk%, |
//|         the trade is skipped - use a cent account for small funds.|
//+------------------------------------------------------------------+
#property copyright "app-again"
#property version   "1.00"
#property strict

#include <Trade/Trade.mqh>
CTrade trade;

input long            InpMagic       = 240200;
input ENUM_TIMEFRAMES InpTF          = PERIOD_H1;
input int             InpEntryBars   = 20;
input int             InpExitBars    = 10;
input int             InpTrendEMA    = 200;
input int             InpATRPeriod   = 14;
input double          InpStopATR     = 3.0;
input double          InpRiskPct     = 1.0;   // % of equity risked per trade (all balances)
input double          InpMaxRiskPct  = 3.0;   // skip trade if min lot risks more than this
input double          InpMaxSpreadPts= 60;    // points (0.60 on 2-digit gold)
input double          InpDailyLossPct= 4.0;
input double          InpMaxDDPct    = 25.0;
input bool            InpEnableLog   = true;

int hEMA, hATR, logH = INVALID_HANDLE, curDay = -1;
double peakEq, dayEq;
datetime lastBar = 0;

void Log(string m)
  {
   string s = TimeToString(TimeCurrent(), TIME_DATE|TIME_SECONDS) + " | " + m;
   Print(s);
   if(logH != INVALID_HANDLE) { FileWrite(logH, s); FileFlush(logH); }
  }

double Buf(int h, int sh) { double b[1]; return CopyBuffer(h, 0, sh, 1, b) == 1 ? b[0] : EMPTY_VALUE; }

bool MyPos(long &type)
  {
   for(int i = PositionsTotal() - 1; i >= 0; i--)
      if(PositionGetSymbol(i) == _Symbol && PositionGetInteger(POSITION_MAGIC) == InpMagic)
        { type = PositionGetInteger(POSITION_TYPE); return true; }
   return false;
  }

double CalcLot(double slDist, ENUM_ORDER_TYPE type)
  {
   double eq = AccountInfoDouble(ACCOUNT_EQUITY);
   double tv = SymbolInfoDouble(_Symbol, SYMBOL_TRADE_TICK_VALUE), ts = SymbolInfoDouble(_Symbol, SYMBOL_TRADE_TICK_SIZE);
   double vMin = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_MIN), vMax = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_MAX);
   double vStep = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_STEP);
   if(tv <= 0 || ts <= 0 || slDist <= 0) return 0;
   double lossPerLot = slDist / ts * tv;
   double lot = MathFloor((eq * InpRiskPct / 100.0) / lossPerLot / vStep) * vStep;
   if(lot < vMin)
     {
      double minRisk = vMin * lossPerLot / eq * 100.0;
      if(minRisk > InpMaxRiskPct)
        { Log(StringFormat("SKIP: min lot %.2f risks %.1f%% of %.2f (cap %.1f%%). Need equity >= %.0f or a cent account.",
                           vMin, minRisk, eq, InpMaxRiskPct, vMin * lossPerLot * 100.0 / InpMaxRiskPct)); return 0; }
      lot = vMin;
     }
   lot = MathMin(lot, vMax);
   double price = type == ORDER_TYPE_BUY ? SymbolInfoDouble(_Symbol, SYMBOL_ASK) : SymbolInfoDouble(_Symbol, SYMBOL_BID), m;
   while(lot >= vMin && OrderCalcMargin(type, _Symbol, lot, price, m) && m > AccountInfoDouble(ACCOUNT_MARGIN_FREE) * 0.5)
      lot -= vStep;
   return lot >= vMin ? NormalizeDouble(lot, 2) : 0;
  }

int OnInit()
  {
   trade.SetExpertMagicNumber(InpMagic);
   trade.SetDeviationInPoints(30);
   hEMA = iMA(_Symbol, InpTF, InpTrendEMA, 0, MODE_EMA, PRICE_CLOSE);
   hATR = iATR(_Symbol, InpTF, InpATRPeriod);
   if(hEMA == INVALID_HANDLE || hATR == INVALID_HANDLE) return INIT_FAILED;
   if(InpEnableLog)
     {
      logH = FileOpen("GoldSwingTrend_" + _Symbol + ".log", FILE_WRITE|FILE_READ|FILE_TXT|FILE_ANSI|FILE_SHARE_READ);
      if(logH != INVALID_HANDLE) FileSeek(logH, 0, SEEK_END);
     }
   peakEq = dayEq = AccountInfoDouble(ACCOUNT_EQUITY);
   Log(StringFormat("Init %s %s equity=%.2f risk=%.2f%%", _Symbol, EnumToString(InpTF), peakEq, InpRiskPct));
   return INIT_SUCCEEDED;
  }

void OnDeinit(const int r) { Log("Deinit " + IntegerToString(r)); if(logH != INVALID_HANDLE) FileClose(logH); }

void OnTick()
  {
   datetime bt = iTime(_Symbol, InpTF, 0);
   if(bt == lastBar) return;          // act once per closed bar
   lastBar = bt;

   double eq = AccountInfoDouble(ACCOUNT_EQUITY);
   peakEq = MathMax(peakEq, eq);
   MqlDateTime t; TimeCurrent(t);
   if(t.day_of_year != curDay) { curDay = t.day_of_year; dayEq = eq; }

   double c = iClose(_Symbol, InpTF, 1), ema = Buf(hEMA, 1), atr = Buf(hATR, 1);
   if(ema == EMPTY_VALUE || atr == EMPTY_VALUE) return;
   int hiIn = iHighest(_Symbol, InpTF, MODE_HIGH, InpEntryBars, 2), loIn = iLowest(_Symbol, InpTF, MODE_LOW, InpEntryBars, 2);
   int hiOut = iHighest(_Symbol, InpTF, MODE_HIGH, InpExitBars, 2), loOut = iLowest(_Symbol, InpTF, MODE_LOW, InpExitBars, 2);
   double entHi = iHigh(_Symbol, InpTF, hiIn), entLo = iLow(_Symbol, InpTF, loIn);
   double exHi = iHigh(_Symbol, InpTF, hiOut), exLo = iLow(_Symbol, InpTF, loOut);

   // exits
   long ptype;
   if(MyPos(ptype))
     {
      if((ptype == POSITION_TYPE_BUY && c < exLo) || (ptype == POSITION_TYPE_SELL && c > exHi))
        {
         bool ok = trade.PositionClose(_Symbol, 30);
         Log(StringFormat("EXIT %s close=%.2f -> %s (%u)", ptype == POSITION_TYPE_BUY ? "LONG" : "SHORT", c, ok ? "OK" : "FAIL", trade.ResultRetcode()));
        }
      return;
     }

   // guards
   if((peakEq - eq) / peakEq * 100.0 >= InpMaxDDPct) { Log("Max drawdown reached: no new trades"); return; }
   if((dayEq - eq) / dayEq * 100.0 >= InpDailyLossPct) return;
   if(SymbolInfoInteger(_Symbol, SYMBOL_SPREAD) > InpMaxSpreadPts) return;

   bool buy = c > entHi && c > ema, sell = c < entLo && c < ema;
   if(!buy && !sell) return;
   double sl = atr * InpStopATR;
   double lot = CalcLot(sl, buy ? ORDER_TYPE_BUY : ORDER_TYPE_SELL);
   if(lot <= 0) return;
   bool ok;
   if(buy) { double a = SymbolInfoDouble(_Symbol, SYMBOL_ASK); ok = trade.Buy(lot, _Symbol, a, NormalizeDouble(a - sl, _Digits), 0, "GST long"); }
   else    { double b = SymbolInfoDouble(_Symbol, SYMBOL_BID); ok = trade.Sell(lot, _Symbol, b, NormalizeDouble(b + sl, _Digits), 0, "GST short"); }
   Log(StringFormat("%s lot=%.2f close=%.2f ema=%.2f atr=%.2f sl=%.2f eq=%.2f -> %s (%u)",
       buy ? "BUY" : "SELL", lot, c, ema, atr, sl, eq, ok ? "OK" : "FAIL", trade.ResultRetcode()));
  }
//+------------------------------------------------------------------+
