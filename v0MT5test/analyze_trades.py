#!/usr/bin/env python3
"""
Quick Trade Analysis from MT5 Log
Extract wins/losses and find patterns
"""

import re
import gzip
from collections import defaultdict

def analyze_log(log_path):
    """
    Analyze MT5 log file to find winning patterns
    """
    print("📊 Analyzing trades from log file...")
    print()
    
    # Storage
    trades = []
    wins = []
    losses = []
    hourly_stats = defaultdict(lambda: {'wins': 0, 'losses': 0, 'profit': 0})
    
    # Determine if file is compressed
    is_compressed = log_path.endswith('.gz')
    
    # Read file
    if is_compressed:
        with gzip.open(log_path, 'rt', encoding='utf-8', errors='ignore') as f:
            lines = f.readlines()
    else:
        with open(log_path, 'r', encoding='utf-8', errors='ignore') as f:
            lines = f.readlines()
    
    print(f"Processing {len(lines):,} lines...")
    print()
    
    # Parse trades
    for line in lines:
        # Winner
        if '🏆 WINNER' in line:
            try:
                time_match = re.search(r'(\d{4}\.\d{2}\.\d{2} (\d{2}):\d{2}:\d{2})', line)
                profit_match = re.search(r'Profit: \$([\d.]+)', line)
                
                if time_match and profit_match:
                    timestamp = time_match.group(1)
                    hour = int(time_match.group(2))
                    profit = float(profit_match.group(1))
                    
                    wins.append({
                        'timestamp': timestamp,
                        'hour': hour,
                        'profit': profit
                    })
                    
                    hourly_stats[hour]['wins'] += 1
                    hourly_stats[hour]['profit'] += profit
            except:
                pass
        
        # Loser
        elif '❌ LOSS' in line:
            try:
                time_match = re.search(r'(\d{4}\.\d{2}\.\d{2} (\d{2}):\d{2}:\d{2})', line)
                profit_match = re.search(r'Profit: \$-([\d.]+)', line)
                
                if time_match and profit_match:
                    timestamp = time_match.group(1)
                    hour = int(time_match.group(2))
                    profit = -float(profit_match.group(1))
                    
                    losses.append({
                        'timestamp': timestamp,
                        'hour': hour,
                        'profit': profit
                    })
                    
                    hourly_stats[hour]['losses'] += 1
                    hourly_stats[hour]['profit'] += profit
            except:
                pass
    
    # Calculate stats
    total_trades = len(wins) + len(losses)
    total_wins = len(wins)
    total_losses = len(losses)
    win_rate = (total_wins / total_trades * 100) if total_trades > 0 else 0
    total_profit = sum(w['profit'] for w in wins) + sum(l['profit'] for l in losses)
    
    # Print overall stats
    print("=" * 60)
    print("📈 OVERALL STATISTICS")
    print("=" * 60)
    print(f"Total Trades:     {total_trades}")
    print(f"Wins:             {total_wins} 🏆")
    print(f"Losses:           {total_losses} ❌")
    print(f"Win Rate:         {win_rate:.1f}%")
    print(f"Total P&L:        ${total_profit:.2f}")
    if total_wins > 0:
        avg_win = sum(w['profit'] for w in wins) / total_wins
        print(f"Average Win:      ${avg_win:.2f}")
    if total_losses > 0:
        avg_loss = sum(l['profit'] for l in losses) / total_losses
        print(f"Average Loss:     ${avg_loss:.2f}")
    print()
    
    # Print hourly breakdown
    if hourly_stats:
        print("=" * 60)
        print("⏰ PERFORMANCE BY HOUR (Server Time)")
        print("=" * 60)
        print(f"{'Hour':<6} {'Wins':<6} {'Losses':<8} {'Win%':<8} {'P&L':<10} {'Notes'}")
        print("-" * 60)
        
        for hour in sorted(hourly_stats.keys()):
            stats = hourly_stats[hour]
            total = stats['wins'] + stats['losses']
            win_pct = (stats['wins'] / total * 100) if total > 0 else 0
            
            # Determine session
            notes = ""
            if 2 <= hour < 6:
                notes = "London"
            elif 7 <= hour <= 10:
                notes = "NY Open"
            elif 11 <= hour <= 14:
                notes = "NY Mid"
            
            # Color code win rate
            if win_pct >= 60:
                emoji = "🟢"
            elif win_pct >= 50:
                emoji = "🟡"
            else:
                emoji = "🔴"
            
            print(f"{hour:02d}:00  {stats['wins']:<6} {stats['losses']:<8} "
                  f"{emoji} {win_pct:>5.1f}%  ${stats['profit']:>7.2f}  {notes}")
        print()
    
    # Find best/worst hours
    if hourly_stats:
        print("=" * 60)
        print("🎯 KEY INSIGHTS")
        print("=" * 60)
        
        # Best hour by win rate
        best_hour = max(hourly_stats.items(), 
                       key=lambda x: x[1]['wins']/(x[1]['wins']+x[1]['losses']) if (x[1]['wins']+x[1]['losses']) > 0 else 0)
        best_win_rate = (best_hour[1]['wins'] / (best_hour[1]['wins'] + best_hour[1]['losses']) * 100)
        print(f"✅ Best Hour:     {best_hour[0]:02d}:00 ({best_win_rate:.1f}% win rate)")
        
        # Worst hour by win rate
        worst_hour = min(hourly_stats.items(), 
                        key=lambda x: x[1]['wins']/(x[1]['wins']+x[1]['losses']) if (x[1]['wins']+x[1]['losses']) > 0 else 100)
        worst_win_rate = (worst_hour[1]['wins'] / (worst_hour[1]['wins'] + worst_hour[1]['losses']) * 100)
        print(f"❌ Worst Hour:    {worst_hour[0]:02d}:00 ({worst_win_rate:.1f}% win rate)")
        
        # Most profitable hour
        most_profitable = max(hourly_stats.items(), key=lambda x: x[1]['profit'])
        print(f"💰 Most Profit:   {most_profitable[0]:02d}:00 (${most_profitable[1]['profit']:.2f})")
        
        print()
        
        # Recommendations
        print("💡 RECOMMENDATIONS:")
        if best_win_rate >= 60:
            print(f"   • Focus trading on hour {best_hour[0]:02d}:00 (strong performance)")
        if worst_win_rate < 40:
            print(f"   • Avoid trading at hour {worst_hour[0]:02d}:00 (weak performance)")
        if total_trades < 100:
            print(f"   • Collect more data (have {total_trades}, need 100+ for ML)")
        if win_rate >= 55:
            print(f"   • Win rate is good! Consider increasing position size slightly")
        elif win_rate < 50:
            print(f"   • Win rate needs improvement. Review rejected FVGs in log")
        
    print()
    print("=" * 60)
    print("✅ Analysis complete!")
    print()
    print("Next steps:")
    print("1. Review the hourly breakdown above")
    print("2. Focus on hours with >60% win rate")
    print("3. Adjust EA to avoid hours with <40% win rate")
    print("4. Run longer backtest to get 100+ trades")
    print("=" * 60)

if __name__ == '__main__':
    import sys
    import os
    
    # Default log path
    log_path = 'testLogs/10.8.25.t1.txt.gz'
    
    # Check if user provided path
    if len(sys.argv) > 1:
        log_path = sys.argv[1]
    
    # Check if file exists
    if not os.path.exists(log_path):
        # Try uncompressed version
        log_path_uncompressed = log_path.replace('.gz', '')
        if os.path.exists(log_path_uncompressed):
            log_path = log_path_uncompressed
        else:
            print(f"❌ Error: Log file not found: {log_path}")
            print()
            print("Usage: python3 analyze_trades.py [log_file_path]")
            print("Example: python3 analyze_trades.py testLogs/10.8.25.t1.txt.gz")
            sys.exit(1)
    
    # Run analysis
    analyze_log(log_path)

