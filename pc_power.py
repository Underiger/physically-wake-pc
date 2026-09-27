#!/usr/bin/env python3
"""按主機板電源鍵：GPIO17 -> 470Ω -> PC817 pin1，pin2 -> GND；PC817 pin4/pin3 -> PWR_SW
用法: pc_power.py        短按 0.5s（開機 / 正常關機）
      pc_power.py force  長按 6s（強制關機）"""
from gpiozero import OutputDevice
from time import sleep
import sys
hold = 6 if (len(sys.argv) > 1 and sys.argv[1] == "force") else 0.5
btn = OutputDevice(17, active_high=True, initial_value=False)
try:
    print(f"按下電源鍵 {hold}s"); btn.on(); sleep(hold)
finally:
    btn.off(); btn.close()
