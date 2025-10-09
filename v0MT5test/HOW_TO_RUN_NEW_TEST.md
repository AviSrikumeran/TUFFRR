# 🚀 How to Run the Enhanced Debug Test

## Step 1: Open MetaEditor
1. Open MetaTrader 5
2. Press **F4** (or go to Tools → MetaQuotes Language Editor)

## Step 2: Compile the Updated EA
1. In MetaEditor, locate and open: **NY_London_FVG_EA_Visual.mq5**
2. Press **F7** (or click the "Compile" button)
3. Check the "Toolbox" → "Errors" tab at the bottom
4. Should show: **0 error(s), 0 warning(s)**

## Step 3: Open Strategy Tester
1. In MetaTrader 5 (not MetaEditor), press **Ctrl+R**
2. Or go to: View → Strategy Tester

## Step 4: Configure Test Settings
```
Expert Advisor: NY_London_FVG_EA_Visual.ex5  ← Make sure it's this one!
Symbol: EURUSD
Period: M1
Date: 2025.07.01 - 2025.10.06
Execution: Every tick
Initial deposit: $100
Leverage: 1:100
```

## Step 5: Configure EA Inputs
Click "Expert properties" button and verify these settings:

### Debug Settings (IMPORTANT!):
```
InpDebugMode = true
InpShowFVGRejections = true
InpShowSwingRejects = true
InpLogOpenTradeParams = true
InpShowSessionDetails = true
```

### Strategy Settings:
```
InpRelaxedMode = true
InpEnableSwingFallback = true
InpRiskPercent = 1.0
InpTPRMultiple = 2.0
```

### Session Times:
```
InpLondonStartHour = 2
InpLondonStartMin = 0
InpNYStartHour = 7
InpNYStartMin = 0
InpNYEndHour = 10
InpNYEndMin = 30
```

## Step 6: Start Test
1. Click **"Start"** button
2. Watch the "Journal" tab for debug output
3. Wait for test to complete (should take ~1 minute)

## Step 7: Capture Results
After test completes:

1. Click on the **"Journal"** tab (bottom of tester window)
2. Right-click anywhere in the journal
3. Select **"Copy All"**
4. Open a text editor (TextEdit, VS Code, etc.)
5. Paste the content (Cmd+V)
6. Save as: **test_results_enhanced.txt**

## What You Should See

### ✅ In the Journal, you should now see:

**Session Details:**
```
🕐 Hour 9:00 | Session=ACTIVE | NY=YES | FVGs=2
📍 Server Time: 2025.10.08 09:00 | Open Positions: 1 | Trades Today: 1/1
```

**FVG Rejections:**
```
🔎 Potential BULLISH gap at bar 7 | Gap size: 3.1 pips | B candle: RED | B body: 6.2 pips (need 5.0) | ❌ Wrong color (need GREEN)
```

**Swing Rejections:**
```
🚫 Swing: Candle body too small: 3.5 pips (need 5.0) | Candle is too weak
```

**Pre-Trade Logging:**
```
🎯 PREPARING TRADE:
   Direction: SELL ⬇
   Entry Price: 1.17740
   Stop Loss: 1.17980 (24.0 pips)
```

**Winner/Loser Messages:**
```
🏆 WINNER! Profit: $12.50 | Total Wins: 5
❌ LOSS! Profit: $-8.75 | Total Losses: 4
```

### ❌ If You DON'T See These:
- You're testing the wrong EA file
- The debug settings are turned OFF
- The EA wasn't compiled after making changes

## Troubleshooting

### Problem: Can't find NY_London_FVG_EA_Visual.ex5
**Solution:** 
- Make sure you compiled it (F7 in MetaEditor)
- Refresh the EA list in Strategy Tester (close and reopen tester)

### Problem: Still seeing old EA name (NY_FVG_Trap_Strategy)
**Solution:**
- You're testing a different file
- Select the correct one from dropdown

### Problem: No debug messages in Journal
**Solution:**
- Check that all InpDebug* settings are TRUE
- Check that InpShowFVGRejections = true
- Check that InpShowSwingRejects = true

## Ready to Test!
Follow these steps and you'll get the enhanced debug output! 🎯
