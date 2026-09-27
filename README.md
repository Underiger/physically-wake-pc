# physical-wake-pc

用 Raspberry Pi（Zero W 即可）的 GPIO 透過光耦合器模擬按下主機板電源鍵，並提供手機友善的網頁按鈕，搭配 Tailscale 從外網以 HTTPS 安全地遠端開機 / 強制關機。

## 硬體接線

```
GPIO17 (Pin 11) ── 470Ω ── PC817 pin1
GND             ────────── PC817 pin2
PC817 pin4 / pin3 ──────── 主機板 PWR_SW 兩腳
```

## 功能

- 深色、RWD 的單頁介面，中央大圓形「開機」按鈕
- 開機：GPIO17 導通 0.3 秒（短按電源鍵）
- 強制關機：導通 6 秒（長按電源鍵），需二次確認
- fetch 非同步送出、狀態顯示、前後端防連點（5 秒冷卻）
- 支援「加入主畫面」全螢幕 Web App

API（單一端點 `/`）：

| 方法 | Body | 動作 |
|---|---|---|
| GET | – | 回傳控制頁面 |
| POST | 無 或 `{"action":"power"}` | 短按 0.3s |
| POST | `{"action":"force"}` | 長按 6s |

## 安裝

以下假設使用者為 `pi`，若不同請一併修改 `power-web.service` 內的 `User`、`Group` 與路徑。
使用者需在 `gpio` 群組內。

```bash
git clone https://github.com/Underiger/physical-wake-pc.git ~/power-web
cd ~/power-web
python3 -m venv --system-site-packages venv   # 沿用系統的 gpiozero
venv/bin/pip install -r requirements.txt

sudo install -m 644 power-web.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now power-web
```

服務只監聽 `127.0.0.1:5000`，不直接對區網開放。

## Tailscale HTTPS

```bash
sudo tailscale serve --bg 5000
tailscale serve status   # 顯示 https://<機器名>.<tailnet>.ts.net
```

第一次使用若 tailnet 尚未啟用 Serve，指令會給一個連結，到 Tailscale 管理頁面啟用即可。
手機安裝 Tailscale 並登入同一個 tailnet 後開啟該網址，再用「加入主畫面」即可全螢幕使用。

## 指令列工具

`pc_power.py` 是不透過網頁、直接在 Pi 上按電源鍵的小工具：

```bash
python3 pc_power.py         # 短按 0.5s（開機 / 正常關機）
python3 pc_power.py force   # 長按 6s（強制關機）
```

可複製到 `/usr/local/bin/power` 當成 `power` 指令使用。

## 注意

- 服務執行期間會持續佔用 GPIO17，其他程式要操作同一腳位前請先 `sudo systemctl stop power-web`。
- 觸發紀錄：`journalctl -u power-web`
