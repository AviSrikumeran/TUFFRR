//+------------------------------------------------------------------+
//|                                  NY_London_FVG_EA_Visual.mq5    |
//|              FVG Strategy with Visual Signals & Dashboard        |
//|                                                                  |
//+------------------------------------------------------------------+
#property copyright "FVG Strategy Visual"
#property link      ""
#property version   "1.00"
#property strict

//--- Input Parameters
input group "=== Risk Management ==="
input double   InpRiskPercent = 1.0;              // Risk per trade (%)
input double   InpTPRMultiple = 2.0;              // Take Profit R-multiple
input double   InpBufferPips = 3.0;               // Stop buffer in pips (0.3 pips = 3 points)
input int      InpMaxTradesPerDay = 1;            // Max trades per day
input double   InpMinStopPips = 5.0;              // Minimum stop distance (pips)
input double   InpMaxSpreadPips = 5.0;            // Maximum spread allowed (pips)

input group "=== Session Times (Server Time) ==="
input int      InpLondonStartHour = 2;            // London start hour
input int      InpLondonStartMin = 0;             // London start minute
input int      InpLondonEndHour = 6;              // London end hour  
input int      InpLondonEndMin = 0;               // London end minute
input int      InpNYStartHour = 10;               // NY start hour (ENTRY WINDOW ONLY: 10:00-10:30!)
input int      InpNYStartMin = 0;                 // NY start minute
input int      InpNYEndHour = 10;                 // NY end hour
input int      InpNYEndMin = 30;                  // NY end minute

input group "=== FVG Settings ==="
input bool     InpRelaxedMode = true;             // 🔧 RELAXED MODE (for testing - turns off sweep/BOS/strict)
input bool     InpStrictConfirmation = true;      // Require strict confirmation candle
input int      InpFVGExpiryBars = 50;             // FVG expiry (bars on M5)
input int      InpSwingLookback = 20;             // Swing high/low lookback (bars)
input bool     InpRequireSweep = true;            // Require liquidity sweep
input bool     InpRequireBOS = true;              // Require break of structure

input group "=== Swing Fallback Settings ==="
input bool     InpEnableSwingFallback = true;     // Enable swing breakout fallback
input double   InpMinBreakoutPips = 3.0;          // Minimum breakout strength (pips)
input double   InpMaxSwingStopPips = 25.0;        // Maximum swing stop size (pips)
input double   InpMinSwingBodyPips = 5.0;         // Minimum candle body (pips)

input group "=== Trade Management ==="
input bool     InpCloseAtSessionEnd = true;       // Close trades at session end
input int      InpMagicNumber = 789456;           // Magic number
input string   InpTradeComment = "FVG_EA";        // Trade comment

input group "=== Visual Settings ==="
input bool     InpShowFVGBoxes = true;            // Draw FVG boxes on chart
input bool     InpShowEntryArrows = true;         // Show entry arrows
input bool     InpShowDashboard = true;           // Show statistics dashboard
input color    InpBullishColor = clrLimeGreen;    // Bullish color
input color    InpBearishColor = clrRed;          // Bearish color

input group "=== DEBUG MODE ==="
input bool     InpDebugMode = true;               // 🔍 ENABLE VERBOSE LOGGING (find out why no trades!)
input bool     InpShowFVGRejections = true;       // Show detailed FVG rejection reasons
input bool     InpShowSwingRejects = true;        // Show detailed swing rejection reasons
input bool     InpLogOpenTradeParams = true;      // Log all trade parameters before opening
input bool     InpShowSessionDetails = true;      // Show detailed session timing info

//--- Global Variables
struct FVGStruct {
   datetime created_time;
   double box_top;
   double box_bottom;
   double midpoint;
   int direction;        // 1 = long, -1 = short
   bool touched;
   bool traded;
   bool has_sweep;       // Liquidity sweep detected
   bool has_bos;         // Break of structure detected
   double sweep_level;   // The swing level that was swept
   int touch_count;      // How many times price touched this FVG
};

FVGStruct g_fvgs[];
int g_fvg_count = 0;
int g_trades_today = 0;
int g_total_trades = 0;
int g_total_wins = 0;
int g_total_losses = 0;
datetime g_last_check_date = 0;
datetime g_last_bar_time = 0;
datetime g_last_bar_m5 = 0;
double g_starting_balance = 0;
int g_fvg_trades = 0;      // Track FVG trades separately
int g_swing_trades = 0;    // Track swing trades separately

double g_point;
double g_pip_size;
int g_digits;

//+------------------------------------------------------------------+
//| Expert initialization function                                   |
//+------------------------------------------------------------------+
int OnInit() {
   //--- Setup symbol info
   g_digits = (int)SymbolInfoInteger(_Symbol, SYMBOL_DIGITS);
   g_point = SymbolInfoDouble(_Symbol, SYMBOL_POINT);
   
   if(g_digits == 5 || g_digits == 3)
      g_pip_size = g_point * 10;
   else
      g_pip_size = g_point;
   
   ArrayResize(g_fvgs, 100);
   g_fvg_count = 0;
   g_starting_balance = AccountInfoDouble(ACCOUNT_BALANCE);
   
   Print("╔══════════════════════════════════════════╗");
   Print("║   NY-London FVG EA WITH VISUALS LOADED   ║");
   Print("╚══════════════════════════════════════════╝");
   Print("📊 Symbol: ", _Symbol);
   Print("💰 Starting Balance: $", g_starting_balance);
   Print("🎯 Risk per trade: ", InpRiskPercent, "%");
   Print("📈 Take Profit: ", InpTPRMultiple, "R");
   Print("⏰ Sessions: London ", InpLondonStartHour, ":", InpLondonStartMin, 
         " - NY ", InpNYEndHour, ":", InpNYEndMin);
   
   if(InpRelaxedMode) {
      Print("⚠️⚠️⚠️ RELAXED MODE ENABLED ⚠️⚠️⚠️");
      Print("   Sweep/BOS/Strict filters will be IGNORED");
      Print("   This is for TESTING only - should produce more trades");
   } else {
      Print("Filters: Sweep=", (InpRequireSweep?"ON":"OFF"), 
            " BOS=", (InpRequireBOS?"ON":"OFF"),
            " Strict=", (InpStrictConfirmation?"ON":"OFF"));
   }
   
   if(InpEnableSwingFallback) {
      Print("🔄 SWING FALLBACK: ENABLED");
      Print("   Will trade swing breakouts if no FVG triggers");
      Print("   Min breakout: ", InpMinBreakoutPips, " pips");
      Print("   Max stop: ", InpMaxSwingStopPips, " pips");
   }
   
   return(INIT_SUCCEEDED);
}

//+------------------------------------------------------------------+
//| Expert deinitialization function                                 |
//+------------------------------------------------------------------+
void OnDeinit(const int reason) {
   //--- Clean up visual objects
   CleanupVisualObjects();
   
   Print("═══════════════════════════════════════");
   Print("EA Stopped. Final Stats:");
   Print("Total Trades: ", g_total_trades);
   if(InpEnableSwingFallback) {
      Print("  - FVG Trades: ", g_fvg_trades);
      Print("  - Swing Trades: ", g_swing_trades);
   }
   Print("Wins: ", g_total_wins, " | Losses: ", g_total_losses);
   if(g_total_trades > 0)
      Print("Win Rate: ", DoubleToString(g_total_wins * 100.0 / g_total_trades, 1), "%");
   Print("═══════════════════════════════════════");
}

//+------------------------------------------------------------------+
//| Trade Transaction Event Handler - TRACKS WINS/LOSSES            |
//+------------------------------------------------------------------+
void OnTradeTransaction(const MqlTradeTransaction &trans,
                       const MqlTradeRequest &request,
                       const MqlTradeResult &result) {
   //--- Check if it's a deal (trade close/open)
   if(trans.type == TRADE_TRANSACTION_DEAL_ADD) {
      //--- Get deal properties
      if(HistoryDealSelect(trans.deal)) {
         long deal_magic = HistoryDealGetInteger(trans.deal, DEAL_MAGIC);
         
         //--- Only process our trades
         if(deal_magic == InpMagicNumber) {
            double profit = HistoryDealGetDouble(trans.deal, DEAL_PROFIT);
            long deal_type = HistoryDealGetInteger(trans.deal, DEAL_TYPE);
            
            //--- Check if it's a close (exit)
            if(deal_type == DEAL_TYPE_BUY || deal_type == DEAL_TYPE_SELL) {
               //--- Only count exits (not entries)
               long entry_type = HistoryDealGetInteger(trans.deal, DEAL_ENTRY);
               if(entry_type == DEAL_ENTRY_OUT) {
                  //--- Update win/loss counters
                  if(profit > 0.0) {
                     g_total_wins++;
                     if(InpDebugMode)
                        Print("🏆 WINNER! Profit: $", DoubleToString(profit, 2), 
                              " | Total Wins: ", g_total_wins);
                  }
                  else if(profit < 0.0) {
                     g_total_losses++;
                     if(InpDebugMode)
                        Print("❌ LOSS! Profit: $", DoubleToString(profit, 2), 
                              " | Total Losses: ", g_total_losses);
                  }
                  
                  if(InpDebugMode) {
                     Print("🏁 Trade closed | Profit: $", DoubleToString(profit, 2),
                           " | Wins: ", g_total_wins, 
                           " | Losses: ", g_total_losses,
                           " | Win Rate: ", DoubleToString(g_total_wins*100.0/(g_total_wins+g_total_losses), 1), "%");
                  }
               }
            }
         }
      }
   }
}

//+------------------------------------------------------------------+
//| Expert tick function                                             |
//+------------------------------------------------------------------+
void OnTick() {
   //--- Check for new bar on M1
   datetime current_bar_time = iTime(_Symbol, PERIOD_M1, 0);
   bool new_bar = (current_bar_time != g_last_bar_time);
   if(new_bar) {
      g_last_bar_time = current_bar_time;
      
      // DEBUG: Print every hour change with detailed session info
      static int last_hour = -1;
      MqlDateTime dt_check;
      TimeToStruct(TimeCurrent(), dt_check);
      if(InpDebugMode && dt_check.hour != last_hour) {
         last_hour = dt_check.hour;
         bool session = IsSessionActive();
         bool ny = IsNYSession();
         Print("🕐 Hour ", dt_check.hour, ":00 | Session=", (session?"ACTIVE":"CLOSED"), 
               " | NY=", (ny?"YES":"NO"), " | FVGs=", g_fvg_count);
         
         // Extra session details
         if(InpShowSessionDetails) {
            Print("📍 Server Time: ", TimeToString(TimeCurrent(), TIME_DATE|TIME_MINUTES),
                  " | Open Positions: ", CountOpenPositions(),
                  " | Trades Today: ", g_trades_today, "/", InpMaxTradesPerDay);
         }
      }
   }
   
   //--- Reset daily counter
   MqlDateTime dt;
   TimeToStruct(TimeCurrent(), dt);
   datetime today_date = StringToTime(IntegerToString(dt.year) + "." + 
                                      IntegerToString(dt.mon) + "." + 
                                      IntegerToString(dt.day));
   
   if(today_date != g_last_check_date) {
      g_trades_today = 0;
      g_last_check_date = today_date;
      g_fvg_count = 0;
      Print("\n🌅 NEW DAY: ", TimeToString(today_date, TIME_DATE), " - Trade counter reset");
      if(InpDebugMode) {
         Print("📊 Session times: London ", InpLondonStartHour, ":", InpLondonStartMin, 
               " to ", InpLondonEndHour, ":", InpLondonEndMin);
         Print("📊 NY times: ", InpNYStartHour, ":", InpNYStartMin, 
               " to ", InpNYEndHour, ":", InpNYEndMin);
      }
   }
   
   //--- Update dashboard
   if(InpShowDashboard) {
      UpdateDashboard();
   }
   
   //--- Track open position behavior (debug)
   if(InpDebugMode && CountOpenPositions() > 0 && new_bar) {
      for(int i = 0; i < PositionsTotal(); i++) {
         ulong ticket = PositionGetTicket(i);
         if(ticket > 0 && PositionGetString(POSITION_SYMBOL) == _Symbol && 
            PositionGetInteger(POSITION_MAGIC) == InpMagicNumber) {
            
            double open_price = PositionGetDouble(POSITION_PRICE_OPEN);
            double current_sl = PositionGetDouble(POSITION_SL);
            double current_tp = PositionGetDouble(POSITION_TP);
            double profit = PositionGetDouble(POSITION_PROFIT);
            long pos_type = PositionGetInteger(POSITION_TYPE);
            double current_price = (pos_type == POSITION_TYPE_BUY) ? 
                                    SymbolInfoDouble(_Symbol, SYMBOL_BID) : 
                                    SymbolInfoDouble(_Symbol, SYMBOL_ASK);
            
            double pips_move = ((pos_type == POSITION_TYPE_BUY) ? 
                               (current_price - open_price) : (open_price - current_price)) / g_pip_size;
            
            Print("📈 Position #", ticket, " | ", (pos_type == POSITION_TYPE_BUY ? "BUY" : "SELL"),
                  " | Entry: ", DoubleToString(open_price, g_digits),
                  " | Now: ", DoubleToString(current_price, g_digits),
                  " | Move: ", DoubleToString(pips_move, 1), " pips",
                  " | P&L: $", DoubleToString(profit, 2));
         }
      }
   }
   
   //--- Main logic
   if(!IsSessionActive()) {
      static datetime last_inactive_msg = 0;
      if(InpDebugMode && new_bar && (TimeCurrent() - last_inactive_msg > 3600)) {
         Print("⏸️ Outside session hours - waiting...");
         last_inactive_msg = TimeCurrent();
      }
      return;
   }
   
   //--- Scan for new FVGs every 5 minutes
   if(new_bar && ShouldScanForFVG()) {
      if(InpDebugMode) Print("🔍 Scanning for FVGs on M5...");
      ScanForFVGs();
   }
   
   //--- Check existing FVGs for entry opportunities
   if(g_trades_today < InpMaxTradesPerDay && CountOpenPositions() == 0) {
      bool fvg_traded = CheckFVGEntries(new_bar);
      
      // If FVG didn't trigger and swing fallback enabled, try swing entry
      if(!fvg_traded && InpEnableSwingFallback) {
         // Check for M5 new bar
         datetime current_m5 = iTime(_Symbol, PERIOD_M5, 0);
         bool new_m5_bar = (current_m5 != g_last_bar_m5);
         if(new_m5_bar) {
            g_last_bar_m5 = current_m5;
            if(InpDebugMode) Print("🔍 Checking swing breakout...");
            CheckSwingEntry();
         }
      }
   } else if(InpDebugMode && new_bar) {
      static datetime last_limit_msg = 0;
      if(g_trades_today >= InpMaxTradesPerDay && TimeCurrent() - last_limit_msg > 3600) {
         Print("⛔ Max trades reached for today (", g_trades_today, "/", InpMaxTradesPerDay, ")");
         last_limit_msg = TimeCurrent();
      }
   }
   
   //--- Manage open positions
   if(InpCloseAtSessionEnd) {
      CloseTradesAtSessionEnd();
   }
}

//+------------------------------------------------------------------+
//| Update visual dashboard                                         |
//+------------------------------------------------------------------+
void UpdateDashboard() {
   int x = 20;
   int y = 30;
   int line_height = 18;
   color text_color = clrWhite;
   color bg_color = clrDarkSlateGray;
   
   //--- Background panel
   string bg_name = "Dashboard_BG";
   if(ObjectFind(0, bg_name) < 0) {
      ObjectCreate(0, bg_name, OBJ_RECTANGLE_LABEL, 0, 0, 0);
      ObjectSetInteger(0, bg_name, OBJPROP_XDISTANCE, x - 10);
      ObjectSetInteger(0, bg_name, OBJPROP_YDISTANCE, y - 10);
      ObjectSetInteger(0, bg_name, OBJPROP_XSIZE, 280);
      ObjectSetInteger(0, bg_name, OBJPROP_YSIZE, 220);
      ObjectSetInteger(0, bg_name, OBJPROP_BGCOLOR, bg_color);
      ObjectSetInteger(0, bg_name, OBJPROP_BORDER_TYPE, BORDER_FLAT);
      ObjectSetInteger(0, bg_name, OBJPROP_CORNER, CORNER_LEFT_UPPER);
      ObjectSetInteger(0, bg_name, OBJPROP_BACK, true);
   }
   
   //--- Title
   CreateLabel("Dashboard_Title", x, y, "🎯 FVG EA LIVE STATS", clrYellow, 10, true);
   y += line_height + 5;
   
   //--- Session status
   string session_status = IsSessionActive() ? "🟢 ACTIVE" : "🔴 CLOSED";
   CreateLabel("Dashboard_Session", x, y, "Session: " + session_status, text_color, 8);
   y += line_height;
   
   //--- Trades today
   string trades_text = StringFormat("Today: %d / %d trades", g_trades_today, InpMaxTradesPerDay);
   color trades_color = (g_trades_today >= InpMaxTradesPerDay) ? clrOrange : clrLimeGreen;
   CreateLabel("Dashboard_TradesToday", x, y, trades_text, trades_color, 8);
   y += line_height;
   
   //--- Open positions
   int open_pos = CountOpenPositions();
   string pos_text = "Open Positions: " + IntegerToString(open_pos);
   CreateLabel("Dashboard_OpenPos", x, y, pos_text, text_color, 8);
   y += line_height;
   
   //--- FVGs detected
   CreateLabel("Dashboard_FVGs", x, y, "FVGs Detected: " + IntegerToString(g_fvg_count), text_color, 8);
   y += line_height;
   
   //--- Separator
   y += 5;
   
   //--- Total statistics
   CreateLabel("Dashboard_TotalTrades", x, y, "Total Trades: " + IntegerToString(g_total_trades), text_color, 8);
   y += line_height;
   
   if(InpEnableSwingFallback && g_total_trades > 0) {
      CreateLabel("Dashboard_FVGTrades", x, y, "  FVG: " + IntegerToString(g_fvg_trades), clrLimeGreen, 7);
      y += line_height - 3;
      CreateLabel("Dashboard_SwingTrades", x, y, "  Swing: " + IntegerToString(g_swing_trades), clrOrange, 7);
      y += line_height;
   }
   
   CreateLabel("Dashboard_Wins", x, y, "Wins: " + IntegerToString(g_total_wins), clrLimeGreen, 8);
   y += line_height;
   
   CreateLabel("Dashboard_Losses", x, y, "Losses: " + IntegerToString(g_total_losses), clrRed, 8);
   y += line_height;
   
   //--- Win rate
   double win_rate = (g_total_trades > 0) ? (g_total_wins * 100.0 / g_total_trades) : 0;
   color wr_color = (win_rate >= 50) ? clrLimeGreen : clrOrange;
   CreateLabel("Dashboard_WinRate", x, y, "Win Rate: " + DoubleToString(win_rate, 1) + "%", wr_color, 8);
   y += line_height;
   
   //--- Balance
   double current_balance = AccountInfoDouble(ACCOUNT_BALANCE);
   double pnl = current_balance - g_starting_balance;
   double pnl_pct = (g_starting_balance > 0) ? (pnl / g_starting_balance * 100) : 0;
   color bal_color = (pnl >= 0) ? clrLimeGreen : clrRed;
   string pnl_sign = (pnl >= 0) ? "+" : "";
   CreateLabel("Dashboard_Balance", x, y, "Balance: $" + DoubleToString(current_balance, 2), text_color, 8);
   y += line_height;
   CreateLabel("Dashboard_PnL", x, y, "P&L: " + pnl_sign + DoubleToString(pnl, 2) + " (" + pnl_sign + DoubleToString(pnl_pct, 1) + "%)", bal_color, 8, true);
}

//+------------------------------------------------------------------+
//| Create text label                                               |
//+------------------------------------------------------------------+
void CreateLabel(string name, int x, int y, string text, color clr, int font_size, bool bold = false) {
   if(ObjectFind(0, name) < 0) {
      ObjectCreate(0, name, OBJ_LABEL, 0, 0, 0);
      ObjectSetInteger(0, name, OBJPROP_CORNER, CORNER_LEFT_UPPER);
      ObjectSetInteger(0, name, OBJPROP_ANCHOR, ANCHOR_LEFT_UPPER);
   }
   ObjectSetInteger(0, name, OBJPROP_XDISTANCE, x);
   ObjectSetInteger(0, name, OBJPROP_YDISTANCE, y);
   ObjectSetString(0, name, OBJPROP_TEXT, text);
   ObjectSetInteger(0, name, OBJPROP_COLOR, clr);
   ObjectSetInteger(0, name, OBJPROP_FONTSIZE, font_size);
   ObjectSetString(0, name, OBJPROP_FONT, bold ? "Arial Bold" : "Arial");
}

//+------------------------------------------------------------------+
//| Find recent swing high before a given bar                       |
//+------------------------------------------------------------------+
double FindSwingHigh(int start_bar, int lookback) {
   MqlRates rates[];
   ArraySetAsSeries(rates, true);
   int copied = CopyRates(_Symbol, PERIOD_M5, start_bar, lookback + 5, rates);
   if(copied < lookback) return 0;
   
   double swing_high = rates[0].high;
   for(int i = 1; i < lookback; i++) {
      if(rates[i].high > swing_high)
         swing_high = rates[i].high;
   }
   return swing_high;
}

//+------------------------------------------------------------------+
//| Find recent swing low before a given bar                        |
//+------------------------------------------------------------------+
double FindSwingLow(int start_bar, int lookback) {
   MqlRates rates[];
   ArraySetAsSeries(rates, true);
   int copied = CopyRates(_Symbol, PERIOD_M5, start_bar, lookback + 5, rates);
   if(copied < lookback) return 0;
   
   double swing_low = rates[0].low;
   for(int i = 1; i < lookback; i++) {
      if(rates[i].low < swing_low)
         swing_low = rates[i].low;
   }
   return swing_low;
}

//+------------------------------------------------------------------+
//| Check for liquidity sweep (price pokes beyond swing then reverses)|
//+------------------------------------------------------------------+
bool CheckLiquiditySweep(int fvg_bar, bool is_bullish, double &sweep_level) {
   MqlRates rates[];
   ArraySetAsSeries(rates, true);
   int copied = CopyRates(_Symbol, PERIOD_M5, fvg_bar, InpSwingLookback + 5, rates);
   if(copied < InpSwingLookback) return false;
   
   if(is_bullish) {
      // For bullish FVG, look for sweep below recent swing low
      double recent_low = FindSwingLow(fvg_bar + 5, InpSwingLookback);
      if(recent_low == 0) return false;
      
      // Check if any candle in the pattern poked below the swing low
      for(int i = 0; i < 5; i++) {
         if(rates[i].low < recent_low) {
            sweep_level = recent_low;
            return true;
         }
      }
   } else {
      // For bearish FVG, look for sweep above recent swing high
      double recent_high = FindSwingHigh(fvg_bar + 5, InpSwingLookback);
      if(recent_high == 0) return false;
      
      // Check if any candle in the pattern poked above the swing high
      for(int i = 0; i < 5; i++) {
         if(rates[i].high > recent_high) {
            sweep_level = recent_high;
            return true;
         }
      }
   }
   
   return false;
}

//+------------------------------------------------------------------+
//| Check for break of structure                                    |
//+------------------------------------------------------------------+
bool CheckBreakOfStructure(int fvg_bar, bool is_bullish) {
   MqlRates rates[];
   ArraySetAsSeries(rates, true);
   int copied = CopyRates(_Symbol, PERIOD_M5, fvg_bar, InpSwingLookback + 5, rates);
   if(copied < InpSwingLookback) return false;
   
   if(is_bullish) {
      // For bullish BOS, need a close above recent swing high
      double recent_high = FindSwingHigh(fvg_bar + 5, InpSwingLookback);
      if(recent_high == 0) return false;
      
      // Check if candle B or C closed above the swing high
      if(rates[0].close > recent_high || rates[1].close > recent_high)
         return true;
   } else {
      // For bearish BOS, need a close below recent swing low
      double recent_low = FindSwingLow(fvg_bar + 5, InpSwingLookback);
      if(recent_low == 0) return false;
      
      // Check if candle B or C closed below the swing low
      if(rates[0].close < recent_low || rates[1].close < recent_low)
         return true;
   }
   
   return false;
}

//+------------------------------------------------------------------+
//| Check current spread                                            |
//+------------------------------------------------------------------+
bool IsSpreadAcceptable() {
   double ask = SymbolInfoDouble(_Symbol, SYMBOL_ASK);
   double bid = SymbolInfoDouble(_Symbol, SYMBOL_BID);
   double spread_pips = (ask - bid) / g_pip_size;
   
   return (spread_pips <= InpMaxSpreadPips);
}

//+------------------------------------------------------------------+
//| Check if we're in active session time                           |
//+------------------------------------------------------------------+
bool IsSessionActive() {
   MqlDateTime dt;
   TimeToStruct(TimeCurrent(), dt);
   
   int current_minutes = dt.hour * 60 + dt.min;
   int london_start = InpLondonStartHour * 60 + InpLondonStartMin;
   int ny_end = InpNYEndHour * 60 + InpNYEndMin;
   
   return (current_minutes >= london_start && current_minutes <= ny_end);
}

//+------------------------------------------------------------------+
//| Check if in NY session (for entries)                            |
//+------------------------------------------------------------------+
bool IsNYSession() {
   MqlDateTime dt;
   TimeToStruct(TimeCurrent(), dt);
   
   int current_minutes = dt.hour * 60 + dt.min;
   int ny_start = InpNYStartHour * 60 + InpNYStartMin;
   int ny_end = InpNYEndHour * 60 + InpNYEndMin;
   
   return (current_minutes >= ny_start && current_minutes <= ny_end);
}

//+------------------------------------------------------------------+
//| Should we scan for FVGs now?                                    |
//+------------------------------------------------------------------+
bool ShouldScanForFVG() {
   MqlDateTime dt;
   TimeToStruct(TimeCurrent(), dt);
   
   int current_minutes = dt.hour * 60 + dt.min;
   int london_start = InpLondonStartHour * 60 + InpLondonStartMin;
   int ny_end = InpNYEndHour * 60 + InpNYEndMin;
   
   return (current_minutes >= london_start && current_minutes <= ny_end);
}

//+------------------------------------------------------------------+
//| Scan for FVGs on 5-minute chart                                 |
//+------------------------------------------------------------------+
void ScanForFVGs() {
   MqlRates rates[];
   ArraySetAsSeries(rates, true);
   
   int copied = CopyRates(_Symbol, PERIOD_M5, 0, 50, rates);
   if(copied < 10) {
      if(InpDebugMode) Print("⚠️ Not enough M5 bars copied: ", copied);
      return;
   }
   
   int fvgs_found_this_scan = 0;
   
   for(int i = 2; i < 20 && i < copied; i++) {
      double A_high = rates[i-2].high;
      double A_low = rates[i-2].low;
      
      double B_open = rates[i-1].open;
      double B_close = rates[i-1].close;
      double B_body = MathAbs(B_close - B_open);
      
      double C_high = rates[i].high;
      double C_low = rates[i].low;
      datetime C_time = rates[i].time;
      
      if(FVGExists(C_time)) continue;
      
      // DEBUG: Check for potential patterns with detailed rejection reasons
      bool is_bullish_gap = (A_high < C_low);
      bool is_bearish_gap = (A_low > C_high);
      
      if(InpShowFVGRejections && (is_bullish_gap || is_bearish_gap)) {
         double gap_size = is_bullish_gap ? (C_low - A_high) : (A_low - C_high);
         bool is_green_candle = (B_close > B_open);
         double body_pips = B_body / g_pip_size;
         
         string reject_reason = "";
         
         // Check rejection reasons (NO COLOR CHECK)
         if(body_pips < 2.0) reject_reason = "Body too small";
         
         Print("🔎 Potential ", (is_bullish_gap?"BULLISH":"BEARISH"), " gap at bar ", i, 
               " | Gap size: ", DoubleToString(gap_size/g_pip_size, 1), " pips",
               " | B candle: ", (is_green_candle ? "GREEN" : "RED"),
               " | B body: ", DoubleToString(body_pips, 1), " pips (need 2.0)",
               (reject_reason != "" ? " | ❌ " + reject_reason : ""));
      }
      
      //--- Bullish FVG: A_high < C_low (NO COLOR REQUIREMENT)
      if(A_high < C_low && B_body > 2 * g_pip_size) {
         fvgs_found_this_scan++;
         double sweep_level = 0;
         bool has_sweep = true;
         bool has_bos = true;
         
         // RELAXED MODE: Skip all context checks
         if(InpRelaxedMode) {
            has_sweep = true;
            has_bos = true;
         } else {
            // Check for liquidity sweep if required
            if(InpRequireSweep) {
               has_sweep = CheckLiquiditySweep(i, true, sweep_level);
            }
            
            // Check for break of structure if required
            if(InpRequireBOS) {
               has_bos = CheckBreakOfStructure(i, true);
            }
         }
         
         // Only add FVG if it meets all requirements
         if(has_sweep && has_bos) {
            AddFVG(C_time, C_low, A_high, 1, has_sweep, has_bos, sweep_level);
            string msg = "📈 BULLISH FVG detected at " + TimeToString(C_time) + " | Box: " + DoubleToString(A_high, g_digits) + " - " + DoubleToString(C_low, g_digits);
            if(InpRelaxedMode) msg += " | RELAXED MODE";
            else {
               if(has_sweep) msg += " | Sweep: ✓";
               if(has_bos) msg += " | BOS: ✓";
            }
            Print(msg);
            if(InpShowFVGBoxes) DrawFVGBox(C_time, C_low, A_high, true);
         } else if(InpShowFVGRejections) {
            string reason = "";
            if(!has_sweep && !has_bos) reason = "Missing BOTH Sweep & BOS";
            else if(!has_sweep) reason = "No liquidity sweep detected";
            else if(!has_bos) reason = "No break of structure detected";
            
            Print("❌ Bullish FVG REJECTED at bar ", i, " | ", reason, 
                  " | Sweep: ", (has_sweep?"✓":"✗"), " | BOS: ", (has_bos?"✓":"✗"));
         }
         continue;
      }
      
      //--- Bearish FVG: A_low > C_high (NO COLOR REQUIREMENT)
      if(A_low > C_high && B_body > 2 * g_pip_size) {
         fvgs_found_this_scan++;
         double sweep_level = 0;
         bool has_sweep = true;
         bool has_bos = true;
         
         // RELAXED MODE: Skip all context checks
         if(InpRelaxedMode) {
            has_sweep = true;
            has_bos = true;
         } else {
            // Check for liquidity sweep if required
            if(InpRequireSweep) {
               has_sweep = CheckLiquiditySweep(i, false, sweep_level);
            }
            
            // Check for break of structure if required
            if(InpRequireBOS) {
               has_bos = CheckBreakOfStructure(i, false);
            }
         }
         
         // Only add FVG if it meets all requirements
         if(has_sweep && has_bos) {
            AddFVG(C_time, A_low, C_high, -1, has_sweep, has_bos, sweep_level);
            string msg = "📉 BEARISH FVG detected at " + TimeToString(C_time) + " | Box: " + DoubleToString(C_high, g_digits) + " - " + DoubleToString(A_low, g_digits);
            if(InpRelaxedMode) msg += " | RELAXED MODE";
            else {
               if(has_sweep) msg += " | Sweep: ✓";
               if(has_bos) msg += " | BOS: ✓";
            }
            Print(msg);
            if(InpShowFVGBoxes) DrawFVGBox(C_time, A_low, C_high, false);
         } else if(InpShowFVGRejections) {
            string reason = "";
            if(!has_sweep && !has_bos) reason = "Missing BOTH Sweep & BOS";
            else if(!has_sweep) reason = "No liquidity sweep detected";
            else if(!has_bos) reason = "No break of structure detected";
            
            Print("❌ Bearish FVG REJECTED at bar ", i, " | ", reason, 
                  " | Sweep: ", (has_sweep?"✓":"✗"), " | BOS: ", (has_bos?"✓":"✗"));
         }
         continue;
      }
   }
   
   if(InpDebugMode && fvgs_found_this_scan == 0) {
      Print("📭 No valid FVGs found in this scan");
   }
}

//+------------------------------------------------------------------+
//| Draw FVG box on chart                                           |
//+------------------------------------------------------------------+
void DrawFVGBox(datetime start_time, double top, double bottom, bool is_bullish) {
   string prefix = "FVG_" + TimeToString(start_time, TIME_DATE|TIME_MINUTES);
   datetime end_time = TimeCurrent() + 14400;
   double midpoint = (top + bottom) / 2.0;
   color box_color = is_bullish ? InpBullishColor : InpBearishColor;
   
   //--- Box
   string box_name = prefix + "_BOX";
   ObjectCreate(0, box_name, OBJ_RECTANGLE, 0, start_time, top, end_time, bottom);
   ObjectSetInteger(0, box_name, OBJPROP_COLOR, box_color);
   ObjectSetInteger(0, box_name, OBJPROP_STYLE, STYLE_SOLID);
   ObjectSetInteger(0, box_name, OBJPROP_WIDTH, 2);
   ObjectSetInteger(0, box_name, OBJPROP_BACK, true);
   ObjectSetInteger(0, box_name, OBJPROP_RAY_RIGHT, true);
   
   //--- Midline
   string mid_name = prefix + "_MID";
   ObjectCreate(0, mid_name, OBJ_TREND, 0, start_time, midpoint, end_time, midpoint);
   ObjectSetInteger(0, mid_name, OBJPROP_COLOR, clrYellow);
   ObjectSetInteger(0, mid_name, OBJPROP_STYLE, STYLE_DOT);
   ObjectSetInteger(0, mid_name, OBJPROP_BACK, true);
   ObjectSetInteger(0, mid_name, OBJPROP_RAY_RIGHT, true);
}

//+------------------------------------------------------------------+
//| Check if FVG already exists                                      |
//+------------------------------------------------------------------+
bool FVGExists(datetime created_time) {
   for(int i = 0; i < g_fvg_count; i++) {
      if(g_fvgs[i].created_time == created_time)
         return true;
   }
   return false;
}

//+------------------------------------------------------------------+
//| Add new FVG to array                                            |
//+------------------------------------------------------------------+
void AddFVG(datetime created_time, double box_top, double box_bottom, int direction, 
            bool has_sweep = false, bool has_bos = false, double sweep_level = 0) {
   if(g_fvg_count >= ArraySize(g_fvgs)) {
      ArrayResize(g_fvgs, g_fvg_count + 50);
   }
   
   g_fvgs[g_fvg_count].created_time = created_time;
   g_fvgs[g_fvg_count].box_top = box_top;
   g_fvgs[g_fvg_count].box_bottom = box_bottom;
   g_fvgs[g_fvg_count].midpoint = (box_top + box_bottom) / 2.0;
   g_fvgs[g_fvg_count].direction = direction;
   g_fvgs[g_fvg_count].touched = false;
   g_fvgs[g_fvg_count].traded = false;
   g_fvgs[g_fvg_count].has_sweep = has_sweep;
   g_fvgs[g_fvg_count].has_bos = has_bos;
   g_fvgs[g_fvg_count].sweep_level = sweep_level;
   g_fvgs[g_fvg_count].touch_count = 0;
   
   g_fvg_count++;
}

//+------------------------------------------------------------------+
//| Check FVGs for entry setups (returns true if trade executed)    |
//+------------------------------------------------------------------+
bool CheckFVGEntries(bool new_bar) {
   // Only take entries during NY session (8 AM - 11 AM NY time)
   if(!IsNYSession()) return false;
   
   // Check spread first - reject if too wide
   if(!IsSpreadAcceptable()) {
      return false;
   }
   
   MqlRates rates_m1[];
   ArraySetAsSeries(rates_m1, true);
   int copied_m1 = CopyRates(_Symbol, PERIOD_M1, 0, 3, rates_m1);
   if(copied_m1 < 2) return false;
   
   double current_bid = SymbolInfoDouble(_Symbol, SYMBOL_BID);
   double current_ask = SymbolInfoDouble(_Symbol, SYMBOL_ASK);
   
   for(int i = 0; i < g_fvg_count; i++) {
      if(g_fvgs[i].traded) continue;
      
      // Expire old FVGs
      if(TimeCurrent() - g_fvgs[i].created_time > InpFVGExpiryBars * 5 * 60) {
         g_fvgs[i].traded = true;
         continue;
      }
      
      double prev_high = rates_m1[1].high;
      double prev_low = rates_m1[1].low;
      double prev_close = rates_m1[1].close;
      
      // Check if price is touching the FVG box
      bool price_in_box = (prev_low <= g_fvgs[i].box_top && prev_high >= g_fvgs[i].box_bottom);
      
      if(price_in_box && !g_fvgs[i].touched) {
         g_fvgs[i].touched = true;
         g_fvgs[i].touch_count++;
         Print("✅ FVG TOUCHED (Count: ", g_fvgs[i].touch_count, ") | Direction: ", 
               (g_fvgs[i].direction == 1 ? "LONG" : "SHORT"));
      }
      
      // INVALIDATION: If price closes completely through the box, invalidate the FVG
      if(g_fvgs[i].direction == 1) {
         // Bullish FVG invalidated if price closes below the bottom
         if(prev_close < g_fvgs[i].box_bottom) {
            g_fvgs[i].traded = true;
            Print("❌ BULLISH FVG INVALIDATED - Price closed below box at ", prev_close);
            continue;
         }
      } else {
         // Bearish FVG invalidated if price closes above the top
         if(prev_close > g_fvgs[i].box_top) {
            g_fvgs[i].traded = true;
            Print("❌ BEARISH FVG INVALIDATED - Price closed above box at ", prev_close);
            continue;
         }
      }
      
      // Only trade the FIRST touch
      if(g_fvgs[i].touched && g_fvgs[i].touch_count == 1 && new_bar) {
         double conf_open = rates_m1[1].open;
         double conf_close = rates_m1[1].close;
         
         bool confirmed = false;
         
         // BULLISH FVG CONFIRMATION
         if(g_fvgs[i].direction == 1) {
            // Strict: candle must close GREEN and ABOVE midpoint
            if(InpStrictConfirmation && !InpRelaxedMode) {
               confirmed = (conf_close > conf_open) && (conf_close > g_fvgs[i].midpoint);
            } else {
               // RELAXED or non-strict: just needs to be green
               confirmed = (conf_close > conf_open);
            }
            
            if(confirmed) {
               double entry = current_ask;
               double stop = g_fvgs[i].box_bottom - (InpBufferPips * g_point);  // 3 points = 0.3 pips
               double stop_pips = (entry - stop) / g_pip_size;
               
               if(stop_pips >= InpMinStopPips) {
                  double tp = entry + (InpTPRMultiple * stop_pips * g_pip_size);
                  Print("🚀 LONG SIGNAL CONFIRMED!");
                  Print("   Entry: ", DoubleToString(entry, g_digits));
                  Print("   Stop:  ", DoubleToString(stop, g_digits), " (", DoubleToString(stop_pips, 1), " pips)");
                  Print("   TP:    ", DoubleToString(tp, g_digits), " (", DoubleToString(InpTPRMultiple, 1), "R)");
                  Print("   Risk:  ", InpRiskPercent, "%");
                  
                  if(InpShowEntryArrows) DrawEntryArrow(TimeCurrent(), entry, true);
                  OpenTrade(ORDER_TYPE_BUY, entry, stop, tp, stop_pips);
                  g_fvgs[i].traded = true;
                  g_trades_today++;
                  g_fvg_trades++;
                  return true;  // Trade executed
               } else {
                  Print("⚠️ LONG signal rejected - Stop too small: ", stop_pips, " pips");
               }
            }
         }
         // BEARISH FVG CONFIRMATION
         else if(g_fvgs[i].direction == -1) {
            // Strict: candle must close RED and BELOW midpoint
            if(InpStrictConfirmation && !InpRelaxedMode) {
               confirmed = (conf_close < conf_open) && (conf_close < g_fvgs[i].midpoint);
            } else {
               // RELAXED or non-strict: just needs to be red
               confirmed = (conf_close < conf_open);
            }
            
            if(confirmed) {
               double entry = current_bid;
               double stop = g_fvgs[i].box_top + (InpBufferPips * g_point);  // 3 points = 0.3 pips
               double stop_pips = (stop - entry) / g_pip_size;
               
               if(stop_pips >= InpMinStopPips) {
                  double tp = entry - (InpTPRMultiple * stop_pips * g_pip_size);
                  Print("🚀 SHORT SIGNAL CONFIRMED!");
                  Print("   Entry: ", DoubleToString(entry, g_digits));
                  Print("   Stop:  ", DoubleToString(stop, g_digits), " (", DoubleToString(stop_pips, 1), " pips)");
                  Print("   TP:    ", DoubleToString(tp, g_digits), " (", DoubleToString(InpTPRMultiple, 1), "R)");
                  Print("   Risk:  ", InpRiskPercent, "%");
                  
                  if(InpShowEntryArrows) DrawEntryArrow(TimeCurrent(), entry, false);
                  OpenTrade(ORDER_TYPE_SELL, entry, stop, tp, stop_pips);
                  g_fvgs[i].traded = true;
                  g_trades_today++;
                  g_fvg_trades++;
                  return true;  // Trade executed
               } else {
                  Print("⚠️ SHORT signal rejected - Stop too small: ", stop_pips, " pips");
               }
            }
         }
      }
      
      // Reject subsequent touches
      if(g_fvgs[i].touch_count > 1 && !g_fvgs[i].traded) {
         Print("⚠️ FVG touched ", g_fvgs[i].touch_count, " times - skipping (only first touch allowed)");
         g_fvgs[i].traded = true;
      }
   }
   
   return false;  // No FVG trade executed
}

//+------------------------------------------------------------------+
//| Draw entry arrow                                                |
//+------------------------------------------------------------------+
void DrawEntryArrow(datetime time, double price, bool is_buy) {
   string name = "Entry_" + TimeToString(time, TIME_DATE|TIME_MINUTES);
   int arrow_code = is_buy ? 233 : 234;  // Up/down arrows
   color arrow_color = is_buy ? clrLimeGreen : clrRed;
   
   ObjectCreate(0, name, OBJ_ARROW, 0, time, price);
   ObjectSetInteger(0, name, OBJPROP_ARROWCODE, arrow_code);
   ObjectSetInteger(0, name, OBJPROP_COLOR, arrow_color);
   ObjectSetInteger(0, name, OBJPROP_WIDTH, 3);
}

//+------------------------------------------------------------------+
//| Open a trade                                                     |
//+------------------------------------------------------------------+
void OpenTrade(ENUM_ORDER_TYPE order_type, double entry, double stop, double tp, double stop_pips) {
   // PRE-TRADE LOGGING
   if(InpLogOpenTradeParams) {
      Print("🎯 PREPARING TRADE:");
      Print("   Direction: ", (order_type == ORDER_TYPE_BUY ? "BUY ⬆" : "SELL ⬇"));
      Print("   Entry Price: ", DoubleToString(entry, g_digits));
      Print("   Stop Loss: ", DoubleToString(stop, g_digits), " (", DoubleToString(stop_pips, 1), " pips)");
      Print("   Take Profit: ", DoubleToString(tp, g_digits));
      Print("   Risk: ", DoubleToString(InpRiskPercent, 1), "% | R:R = 1:", DoubleToString(InpTPRMultiple, 1));
   }
   
   double risk_money = AccountInfoDouble(ACCOUNT_BALANCE) * InpRiskPercent / 100.0;
   double tick_value = SymbolInfoDouble(_Symbol, SYMBOL_TRADE_TICK_VALUE);
   double tick_size = SymbolInfoDouble(_Symbol, SYMBOL_TRADE_TICK_SIZE);
   
   double lots = risk_money / (stop_pips * g_pip_size / tick_size * tick_value);
   
   if(InpLogOpenTradeParams) {
      Print("   Risk Money: $", DoubleToString(risk_money, 2), 
            " | Calculated Lots: ", DoubleToString(lots, 3));
   }
   
   double min_lot = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_MIN);
   double max_lot = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_MAX);
   double lot_step = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_STEP);
   
   lots = MathFloor(lots / lot_step) * lot_step;
   lots = MathMax(lots, min_lot);
   lots = MathMin(lots, max_lot);
   
   if(lots < min_lot) {
      Print("❌ Lot size too small: ", lots);
      return;
   }
   
   stop = NormalizeDouble(stop, g_digits);
   tp = NormalizeDouble(tp, g_digits);
   
   MqlTradeRequest request = {};
   MqlTradeResult result = {};
   
   request.action = TRADE_ACTION_DEAL;
   request.symbol = _Symbol;
   request.volume = lots;
   request.type = order_type;
   request.price = (order_type == ORDER_TYPE_BUY) ? SymbolInfoDouble(_Symbol, SYMBOL_ASK) : SymbolInfoDouble(_Symbol, SYMBOL_BID);
   request.sl = stop;
   request.tp = tp;
   request.deviation = 10;
   request.magic = InpMagicNumber;
   request.comment = InpTradeComment;
   request.type_filling = ORDER_FILLING_FOK;
   
   if(!OrderSend(request, result)) {
      Print("❌ OrderSend FAILED: ", GetLastError(), " | ", result.comment);
   } else {
      g_total_trades++;
      Print("✅ TRADE OPENED: ", (order_type == ORDER_TYPE_BUY ? "BUY" : "SELL"), 
            " | Lots: ", lots, " | Entry: ", request.price, " | SL: ", stop, " | TP: ", tp);
   }
}

//+------------------------------------------------------------------+
//| Count open positions for this EA                                |
//+------------------------------------------------------------------+
int CountOpenPositions() {
   int count = 0;
   for(int i = PositionsTotal() - 1; i >= 0; i--) {
      ulong ticket = PositionGetTicket(i);
      if(ticket > 0) {
         if(PositionGetString(POSITION_SYMBOL) == _Symbol && 
            PositionGetInteger(POSITION_MAGIC) == InpMagicNumber) {
            count++;
         }
      }
   }
   return count;
}

//+------------------------------------------------------------------+
//| Close trades at session end                                     |
//+------------------------------------------------------------------+
void CloseTradesAtSessionEnd() {
   MqlDateTime dt;
   TimeToStruct(TimeCurrent(), dt);
   
   int current_minutes = dt.hour * 60 + dt.min;
   int session_end = InpNYEndHour * 60 + InpNYEndMin;
   
   if(current_minutes >= session_end) {
      for(int i = PositionsTotal() - 1; i >= 0; i--) {
         ulong ticket = PositionGetTicket(i);
         if(ticket > 0) {
            if(PositionGetString(POSITION_SYMBOL) == _Symbol && 
               PositionGetInteger(POSITION_MAGIC) == InpMagicNumber) {
               
               MqlTradeRequest request = {};
               MqlTradeResult result = {};
               
               request.action = TRADE_ACTION_DEAL;
               request.position = ticket;
               request.symbol = _Symbol;
               request.volume = PositionGetDouble(POSITION_VOLUME);
               request.type = (PositionGetInteger(POSITION_TYPE) == POSITION_TYPE_BUY) ? ORDER_TYPE_SELL : ORDER_TYPE_BUY;
               request.price = (request.type == ORDER_TYPE_SELL) ? SymbolInfoDouble(_Symbol, SYMBOL_BID) : SymbolInfoDouble(_Symbol, SYMBOL_ASK);
               request.deviation = 10;
               request.magic = InpMagicNumber;
               
               if(OrderSend(request, result)) {
                  Print("🕐 Position closed at session end");
               }
            }
         }
      }
   }
}

//+------------------------------------------------------------------+
//| Find swing high in M5 (starting from bar 'start')              |
//+------------------------------------------------------------------+
double FindSwingHighInM5(int start, int lookback){
   MqlRates r[];
   ArraySetAsSeries(r, true);
   if(CopyRates(_Symbol, PERIOD_M5, start, lookback, r) < lookback) return 0;
   
   double h = r[0].high;
   for(int i=1; i<lookback; i++){
      if(r[i].high > h) h = r[i].high;
   }
   return h;
}

//+------------------------------------------------------------------+
//| Find swing low in M5 (starting from bar 'start')               |
//+------------------------------------------------------------------+
double FindSwingLowInM5(int start, int lookback){
   MqlRates r[];
   ArraySetAsSeries(r, true);
   if(CopyRates(_Symbol, PERIOD_M5, start, lookback, r) < lookback) return 0;
   
   double l = r[0].low;
   for(int i=1; i<lookback; i++){
      if(r[i].low < l) l = r[i].low;
   }
   return l;
}

//+------------------------------------------------------------------+
//| Check for swing breakout entry (FALLBACK MODE)                 |
//+------------------------------------------------------------------+
void CheckSwingEntry(){
   if(!IsNYSession()) {
      if(InpShowSwingRejects) Print("🚫 Swing: Not in NY session");
      return;
   }
   if(!IsSpreadAcceptable()) {
      if(InpShowSwingRejects) {
         double spread = (SymbolInfoDouble(_Symbol, SYMBOL_ASK) - SymbolInfoDouble(_Symbol, SYMBOL_BID)) / g_pip_size;
         Print("🚫 Swing: Spread too wide: ", DoubleToString(spread, 1), " pips (max: ", InpMaxSpreadPips, ")");
      }
      return;
   }
   
   MqlRates rates_m5[];
   ArraySetAsSeries(rates_m5, true);
   if(CopyRates(_Symbol, PERIOD_M5, 0, InpSwingLookback + 5, rates_m5) < InpSwingLookback + 5) {
      if(InpShowSwingRejects) Print("🚫 Swing: Not enough M5 bars (need ", InpSwingLookback + 5, ")");
      return;
   }
   
   // Find swing levels (start from bar 3 to avoid current/last bar)
   double swing_high = FindSwingHighInM5(3, InpSwingLookback);
   double swing_low  = FindSwingLowInM5(3, InpSwingLookback);
   
   if(swing_high == 0 || swing_low == 0) {
      if(InpShowSwingRejects) Print("🚫 Swing: Invalid swing levels | High: ", swing_high, " | Low: ", swing_low);
      return;
   }
   
   if(InpDebugMode) {
      Print("🔍 Swing check | High: ", DoubleToString(swing_high, g_digits), 
            " | Low: ", DoubleToString(swing_low, g_digits));
   }
   
   // Last CLOSED candle (bar 1)
   double last_close = rates_m5[1].close;
   double last_open  = rates_m5[1].open;
   double last_high  = rates_m5[1].high;
   double last_low   = rates_m5[1].low;
   
   // Validate candle body size
   double body_pips = MathAbs(last_close - last_open) / g_pip_size;
   if(body_pips < InpMinSwingBodyPips) {
      if(InpShowSwingRejects) 
         Print("🚫 Swing: Candle body too small: ", DoubleToString(body_pips, 1), 
               " pips (need ", InpMinSwingBodyPips, ") | Candle is too weak");
      return;  // Skip weak candles
   }
   
   if(InpDebugMode) {
      Print("📊 Last M5 candle | Open: ", DoubleToString(last_open, g_digits),
            " | Close: ", DoubleToString(last_close, g_digits),
            " | Body: ", DoubleToString(body_pips, 1), " pips");
   }
   
   // LONG swing breakout
   if(last_close > swing_high && last_close > last_open) {
      // Validate breakout strength (must close well above swing high)
      double breakout_strength = (last_close - swing_high) / g_pip_size;
      if(breakout_strength < InpMinBreakoutPips) {
         if(InpShowSwingRejects)
            Print("🚫 Swing LONG rejected - Breakout too weak: ", DoubleToString(breakout_strength, 1), 
                  " pips (need ", InpMinBreakoutPips, ")");
         return;
      }
      
      double entry = SymbolInfoDouble(_Symbol, SYMBOL_ASK);
      double stop = swing_low - (InpBufferPips * g_point);
      double stop_pips = (entry - stop) / g_pip_size;
      
      // Validate stop size (must be reasonable)
      if(stop_pips < InpMinStopPips) {
         if(InpShowSwingRejects)
            Print("🚫 Swing LONG rejected - Stop too small: ", DoubleToString(stop_pips, 1), 
                  " pips (min: ", InpMinStopPips, ")");
         return;
      }
      if(stop_pips > InpMaxSwingStopPips) {
         if(InpShowSwingRejects)
            Print("🚫 Swing LONG rejected - Stop too large: ", DoubleToString(stop_pips, 1), 
                  " pips (max: ", InpMaxSwingStopPips, ")");
         return;
      }
      
      double tp = entry + (InpTPRMultiple * stop_pips * g_pip_size);
      
      Print("🔄 SWING LONG (Fallback Mode):");
      Print("   SwingHigh broken: ", DoubleToString(swing_high, g_digits));
      Print("   Breakout strength: ", DoubleToString(breakout_strength, 1), " pips");
      Print("   Entry: ", DoubleToString(entry, g_digits));
      Print("   Stop:  ", DoubleToString(stop, g_digits), " (", DoubleToString(stop_pips, 1), " pips)");
      Print("   TP:    ", DoubleToString(tp, g_digits));
      
      if(InpShowEntryArrows) DrawEntryArrow(TimeCurrent(), entry, true);
      OpenTrade(ORDER_TYPE_BUY, entry, stop, tp, stop_pips);
      g_trades_today++;
      g_swing_trades++;
   }
   // SHORT swing breakout
   else if(last_close < swing_low && last_close < last_open) {
      // Validate breakout strength
      double breakout_strength = (swing_low - last_close) / g_pip_size;
      if(breakout_strength < InpMinBreakoutPips) {
         if(InpShowSwingRejects)
            Print("🚫 Swing SHORT rejected - Breakout too weak: ", DoubleToString(breakout_strength, 1), 
                  " pips (need ", InpMinBreakoutPips, ")");
         return;
      }
      
      double entry = SymbolInfoDouble(_Symbol, SYMBOL_BID);
      double stop = swing_high + (InpBufferPips * g_point);
      double stop_pips = (stop - entry) / g_pip_size;
      
      // Validate stop size
      if(stop_pips < InpMinStopPips) {
         if(InpShowSwingRejects)
            Print("🚫 Swing SHORT rejected - Stop too small: ", DoubleToString(stop_pips, 1), 
                  " pips (min: ", InpMinStopPips, ")");
         return;
      }
      if(stop_pips > InpMaxSwingStopPips) {
         if(InpShowSwingRejects)
            Print("🚫 Swing SHORT rejected - Stop too large: ", DoubleToString(stop_pips, 1), 
                  " pips (max: ", InpMaxSwingStopPips, ")");
         return;
      }
      
      double tp = entry - (InpTPRMultiple * stop_pips * g_pip_size);
      
      Print("🔄 SWING SHORT (Fallback Mode):");
      Print("   SwingLow broken: ", DoubleToString(swing_low, g_digits));
      Print("   Breakout strength: ", DoubleToString(breakout_strength, 1), " pips");
      Print("   Entry: ", DoubleToString(entry, g_digits));
      Print("   Stop:  ", DoubleToString(stop, g_digits), " (", DoubleToString(stop_pips, 1), " pips)");
      Print("   TP:    ", DoubleToString(tp, g_digits));
      
      if(InpShowEntryArrows) DrawEntryArrow(TimeCurrent(), entry, false);
      OpenTrade(ORDER_TYPE_SELL, entry, stop, tp, stop_pips);
      g_trades_today++;
      g_swing_trades++;
   }
}

//+------------------------------------------------------------------+
//| Cleanup visual objects                                          |
//+------------------------------------------------------------------+
void CleanupVisualObjects() {
   for(int i = ObjectsTotal(0) - 1; i >= 0; i--) {
      string name = ObjectName(0, i);
      if(StringFind(name, "FVG_") == 0 || StringFind(name, "Dashboard_") == 0 || StringFind(name, "Entry_") == 0) {
         ObjectDelete(0, name);
      }
   }
}
//+------------------------------------------------------------------+

