//+------------------------------------------------------------------+
//| AdaptiveScalper.mq5                                              |
//| Scalping EA tuned for a $100 start. Settings scale by equity     |
//| tier; lot size is always risk-based and clamped to broker limits.|
//+------------------------------------------------------------------+
#property copyright "app-again"
#property version   "1.10"
#property strict

#include <Trade/Trade.mqh>
CTrade trade;

//--- Inputs
input long   InpMagic          = 240100;  // Magic number
input ENUM_TIMEFRAMES InpTF    = PERIOD_M1; // Signal timeframe
input int    InpFastEMA        = 9;
input int    InpSlowEMA        = 21;
input int    InpTrendEMA       = 1000;     // M1 trend filter (~200 on M5)
input int    InpRSIPeriod      = 7;
input int    InpATRPeriod      = 14;
input double InpMaxSpreadPts   = 20;       // Skip if spread above (points)
input int    InpUTCOffset      = 2;        // Broker server time minus UTC (MetaQuotes-Demo = 2)
input int    InpStartHourUTC   = 7;        // Session start (UTC) - backtested 07-16
input int    InpEndHourUTC     = 16;       // Session end (UTC)
input bool   InpUseTrailing    = false;    // Off = matches backtest
input double InpDailyLossPct   = 5.0;      // Stop trading for day after -X% equity
input double InpMaxDrawdownPct = 30.0;     // Hard stop from peak equity
input bool   InpEnableLog      = true;

//--- Tier table: equity-driven settings
struct Tier
  {
   double minEquity;
   double riskPct;      // % of equity risked per trade
   int    maxPositions;
   double slATR;        // SL = ATR * slATR
   double tpRR;         // TP = SL * tpRR
   double trailATR;     // trailing distance (ATR mult)
  };
Tier tiers[] =
  {
   // SL/TP fixed at the backtested 2.5 ATR / 2R; only risk and position count scale
   {   0.0, 1.0, 1, 2.5, 2.0, 1.5},   // < $250   : survival mode, 1 trade
   { 250.0, 1.0, 2, 2.5, 2.0, 1.5},   // $250-1k
   {1000.0, 0.8, 3, 2.5, 2.0, 1.5},   // $1k-5k
   {5000.0, 0.6, 4, 2.5, 2.0, 1.5},   // $5k-25k
   {25000.0,0.5, 5, 2.5, 2.0, 1.5}    // $25k+
  };

int hFast, hSlow, hTrend, hRSI, hATR;
double peakEquity, dayStartEquity;
int    curDay = -1, logHandle = INVALID_HANDLE, lastTier = -1;
datetime lastBar = 0;

//+------------------------------------------------------------------+
void Log(string msg)
  {
   string line = TimeToString(TimeCurrent(), TIME_DATE|TIME_SECONDS) + " | " + msg;
   Print(line);
   if(InpEnableLog && logHandle != INVALID_HANDLE)
     { FileWrite(logHandle, line); FileFlush(logHandle); }
  }

int CurrentTier(double eq)
  {
   int t = 0;
   for(int i = 0; i < ArraySize(tiers); i++) if(eq >= tiers[i].minEquity) t = i;
   return t;
  }

double Buf(int h, int shift)
  {
   double b[1];
   return CopyBuffer(h, 0, shift, 1, b) == 1 ? b[0] : EMPTY_VALUE;
  }

//--- risk-based lot, normalized to broker step/min/max and free margin
double CalcLot(double slDist, double riskPct, ENUM_ORDER_TYPE type)
  {
   double eq      = AccountInfoDouble(ACCOUNT_EQUITY);
   double tickVal = SymbolInfoDouble(_Symbol, SYMBOL_TRADE_TICK_VALUE);
   double tickSz  = SymbolInfoDouble(_Symbol, SYMBOL_TRADE_TICK_SIZE);
   double vMin    = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_MIN);
   double vMax    = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_MAX);
   double vStep   = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_STEP);
   if(tickVal <= 0 || tickSz <= 0 || slDist <= 0) return 0;

   double lossPerLot = slDist / tickSz * tickVal;
   double lot = (eq * riskPct / 100.0) / lossPerLot;
   lot = MathFloor(lot / vStep) * vStep;

   // Small account: allow min lot only if its real risk stays <= 2x target
   if(lot < vMin)
     {
      if(vMin * lossPerLot <= eq * riskPct * 2.0 / 100.0) lot = vMin;
      else { Log(StringFormat("Skip: min lot risk %.2f too high for equity %.2f", vMin*lossPerLot, eq)); return 0; }
     }
   lot = MathMin(lot, vMax);

   // margin check
   double price = (type == ORDER_TYPE_BUY) ? SymbolInfoDouble(_Symbol, SYMBOL_ASK) : SymbolInfoDouble(_Symbol, SYMBOL_BID);
   double margin;
   while(lot >= vMin && OrderCalcMargin(type, _Symbol, lot, price, margin) &&
         margin > AccountInfoDouble(ACCOUNT_MARGIN_FREE) * 0.5)
      lot -= vStep;
   return lot >= vMin ? NormalizeDouble(lot, 2) : 0;
  }

int MyPositions()
  {
   int n = 0;
   for(int i = PositionsTotal() - 1; i >= 0; i--)
      if(PositionGetSymbol(i) == _Symbol && PositionGetInteger(POSITION_MAGIC) == InpMagic) n++;
   return n;
  }

void Trail(double atr, double mult)
  {
   double dist = atr * mult;
   for(int i = PositionsTotal() - 1; i >= 0; i--)
     {
      if(PositionGetSymbol(i) != _Symbol || PositionGetInteger(POSITION_MAGIC) != InpMagic) continue;
      ulong  tk   = PositionGetInteger(POSITION_TICKET);
      double open = PositionGetDouble(POSITION_PRICE_OPEN);
      double sl   = PositionGetDouble(POSITION_SL), tp = PositionGetDouble(POSITION_TP);
      if(PositionGetInteger(POSITION_TYPE) == POSITION_TYPE_BUY)
        {
         double bid = SymbolInfoDouble(_Symbol, SYMBOL_BID), nsl = NormalizeDouble(bid - dist, _Digits);
         if(bid - open > dist && nsl > sl + _Point) { trade.PositionModify(tk, nsl, tp); Log(StringFormat("Trail BUY #%I64u SL->%.5f", tk, nsl)); }
        }
      else
        {
         double ask = SymbolInfoDouble(_Symbol, SYMBOL_ASK), nsl = NormalizeDouble(ask + dist, _Digits);
         if(open - ask > dist && (sl == 0 || nsl < sl - _Point)) { trade.PositionModify(tk, nsl, tp); Log(StringFormat("Trail SELL #%I64u SL->%.5f", tk, nsl)); }
        }
     }
  }

//+------------------------------------------------------------------+
int OnInit()
  {
   trade.SetExpertMagicNumber(InpMagic);
   trade.SetDeviationInPoints(10);
   hFast  = iMA(_Symbol, InpTF, InpFastEMA, 0, MODE_EMA, PRICE_CLOSE);
   hSlow  = iMA(_Symbol, InpTF, InpSlowEMA, 0, MODE_EMA, PRICE_CLOSE);
   hTrend = iMA(_Symbol, PERIOD_M1, InpTrendEMA, 0, MODE_EMA, PRICE_CLOSE);
   hRSI   = iRSI(_Symbol, InpTF, InpRSIPeriod, PRICE_CLOSE);
   hATR   = iATR(_Symbol, InpTF, InpATRPeriod);
   if(hFast==INVALID_HANDLE||hSlow==INVALID_HANDLE||hTrend==INVALID_HANDLE||hRSI==INVALID_HANDLE||hATR==INVALID_HANDLE)
      return INIT_FAILED;
   if(InpEnableLog)
     {
      logHandle = FileOpen("AdaptiveScalper_" + _Symbol + ".log", FILE_WRITE|FILE_READ|FILE_TXT|FILE_ANSI|FILE_SHARE_READ);
      if(logHandle != INVALID_HANDLE) FileSeek(logHandle, 0, SEEK_END);
     }
   peakEquity = dayStartEquity = AccountInfoDouble(ACCOUNT_EQUITY);
   Log(StringFormat("Init %s equity=%.2f tier=%d", _Symbol, peakEquity, CurrentTier(peakEquity)));
   return INIT_SUCCEEDED;
  }

void OnDeinit(const int reason)
  {
   Log("Deinit reason=" + IntegerToString(reason));
   if(logHandle != INVALID_HANDLE) FileClose(logHandle);
  }

void OnTick()
  {
   double eq = AccountInfoDouble(ACCOUNT_EQUITY);
   peakEquity = MathMax(peakEquity, eq);
   MqlDateTime t; TimeCurrent(t);
   if(t.day_of_year != curDay) { curDay = t.day_of_year; dayStartEquity = eq; Log(StringFormat("New day equity=%.2f", eq)); }

   int ti = CurrentTier(eq);
   Tier tr = tiers[ti];
   if(ti != lastTier) { Log(StringFormat("Tier -> %d (risk %.2f%%, maxPos %d)", ti, tr.riskPct, tr.maxPositions)); lastTier = ti; }

   double atr = Buf(hATR, 1);
   if(atr == EMPTY_VALUE) return;
   if(InpUseTrailing) Trail(atr, tr.trailATR);

   // new-bar entries only
   datetime bt = iTime(_Symbol, InpTF, 0);
   if(bt == lastBar) return;
   lastBar = bt;

   // guards
   if((peakEquity - eq) / peakEquity * 100.0 >= InpMaxDrawdownPct) { Log("Max drawdown hit: no new trades"); return; }
   if((dayStartEquity - eq) / dayStartEquity * 100.0 >= InpDailyLossPct) return;
   int utcHour = (t.hour - InpUTCOffset + 24) % 24;
   if(t.day_of_week == 0 || t.day_of_week == 6) return;
   if(utcHour < InpStartHourUTC || utcHour >= InpEndHourUTC) return;
   if(SymbolInfoInteger(_Symbol, SYMBOL_SPREAD) > InpMaxSpreadPts) return;
   if(MyPositions() >= tr.maxPositions) return;

   double f1 = Buf(hFast,1), f2 = Buf(hFast,2), s1 = Buf(hSlow,1), s2 = Buf(hSlow,2);
   double trend = Buf(hTrend,1), rsi = Buf(hRSI,1), close1 = iClose(_Symbol, InpTF, 1);
   if(f1==EMPTY_VALUE||s1==EMPTY_VALUE||trend==EMPTY_VALUE||rsi==EMPTY_VALUE) return;

   bool buySig  = f2 <= s2 && f1 > s1 && close1 > trend && rsi > 50 && rsi < 75;
   bool sellSig = f2 >= s2 && f1 < s1 && close1 < trend && rsi < 50 && rsi > 25;
   if(!buySig && !sellSig) return;

   double slDist = MathMax(atr * tr.slATR, 5 * 10 * _Point), tpDist = slDist * tr.tpRR; // min 5 pips
   ENUM_ORDER_TYPE type = buySig ? ORDER_TYPE_BUY : ORDER_TYPE_SELL;
   double lot = CalcLot(slDist, tr.riskPct, type);
   if(lot <= 0) return;

   bool ok;
   if(buySig)
     {
      double ask = SymbolInfoDouble(_Symbol, SYMBOL_ASK);
      ok = trade.Buy(lot, _Symbol, ask, NormalizeDouble(ask - slDist, _Digits), NormalizeDouble(ask + tpDist, _Digits), "AS buy");
     }
   else
     {
      double bid = SymbolInfoDouble(_Symbol, SYMBOL_BID);
      ok = trade.Sell(lot, _Symbol, bid, NormalizeDouble(bid + slDist, _Digits), NormalizeDouble(bid - tpDist, _Digits), "AS sell");
     }
   Log(StringFormat("%s %s lot=%.2f eq=%.2f tier=%d sl=%.5f tp=%.5f -> %s (%u)",
       buySig ? "BUY" : "SELL", _Symbol, lot, eq, ti, slDist, tpDist, ok ? "OK" : "FAIL", trade.ResultRetcode()));
  }
//+------------------------------------------------------------------+
