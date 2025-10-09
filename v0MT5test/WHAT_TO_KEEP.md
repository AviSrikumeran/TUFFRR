# ✅ What to Keep - Quick Reference

## 🎯 Essential Files Only

After cleanup, you only need these **5 files**:

### 1. **Your Main EA**
```
NY_London_FVG_EA_Visual.mq5
```
This is your complete trading EA with:
- FVG detection
- Swing fallback
- All debug features
- Visual indicators

### 2. **Debug Documentation** (3 files)
```
DEBUG_FEATURES_ADDED.md       ← What debug features exist
DEBUG_OUTPUT_GUIDE.md         ← How to read debug messages  
HOW_TO_RUN_NEW_TEST.md        ← How to run backtests
```

### 3. **Test Logs** (compressed)
```
testLogs/10.8.25.t1.txt.gz    ← Your test results (compressed)
```

---

## 🗑️ Everything Else Can Be Deleted!

All the other files are either:
- ❌ Old versions (superseded by Visual EA)
- ❌ Outdated documentation (written before latest changes)
- ❌ Website files (not related to trading)
- ❌ Redundant guides (same info repeated)

---

## 🚀 Quick Cleanup

**Option 1: Use the automated script**
```bash
cd /Users/avinashsri/Desktop/TUFFRR/v0MT5test
./cleanup.sh
```
This will:
- Ask for confirmation before deleting
- Offer to create a backup first
- Show you what's being deleted
- Save ~30MB of space

**Option 2: Just compress the log (5 seconds)**
```bash
cd /Users/avinashsri/Desktop/TUFFRR/v0MT5test
gzip testLogs/10.8.25.t1.txt
```
Saves 30MB instantly!

---

## 💡 Why So Simple?

You had **30+ files** but only need **5 files** because:

1. **One EA file** = All old EA versions combined + new features
2. **Three docs** = All you need to use it
3. **Compressed logs** = Keep test results but save space

That's it! Everything else is clutter. 🎯

