# physically-wake-pc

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
- 鎖定：開機鈕右側的鎖頭鈕，鎖定後伺服器端拒絕開機 / 強制關機（HTTP 423），狀態存在 `state.json`，重開機後仍保留
- fetch 非同步送出、狀態顯示、前後端防連點（5 秒冷卻）
- 支援「加入主畫面」全螢幕 Web App

API：

| 方法 | Body | 動作 |
|---|---|---|
| GET `/` | – | 回傳控制頁面 |
| GET `/state` | – | 回傳 `{"locked": bool}` |
| POST `/` | 無 或 `{"action":"power"}` | 短按 0.3s |
| POST `/` | `{"action":"force"}` | 長按 6s |
| POST `/` | `{"action":"lock"}` / `{"action":"unlock"}` | 鎖定 / 解鎖 |

## 安裝

以下假設使用者為 `pi`，若不同請一併修改 `power-web.service` 內的 `User`、`Group` 與路徑。
使用者需在 `gpio` 群組內。

```bash
git clone https://github.com/Underiger/physically-wake-pc.git ~/power-web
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

## 限制只有指定裝置能連（Tailscale ACL）

網頁本身沒有登入驗證，tailnet 內任何裝置都能按開機 / 強制關機。
用 [`tailscale-policy.hujson`](tailscale-policy.hujson) 把 Pi 限制成只有手機和筆電能連：

1. 把範本裡 `hosts` 的 `100.x.x.x` / `100.y.y.y` 換成手機和筆電的 Tailscale IP
   （[Machines](https://login.tailscale.com/admin/machines) 頁面可查）。
2. 到 [Access controls](https://login.tailscale.com/admin/acls/file) 全選取代成修改後的內容並儲存。
   此時 Pi 還沒有標籤，所有裝置仍連得到，不會被鎖在外面。
3. 到 Machines 頁面，Pi 那一列點 **⋯ → Edit ACL tags** 加上 `tag:power`，限制才生效。

驗證（在 Pi 上）：

```bash
tailscale status --json | python3 -c "import json,sys;print(json.load(sys.stdin)['Self']['Tags'])"
sudo tailscale debug netmap | python3 -c "import json,sys;[print(r['SrcIPs']) for r in json.load(sys.stdin)['PacketFilterRules']]"
# 應只列出手機和筆電兩個 IP
```

注意：

- 換手機或筆電後 Tailscale IP 會變，要回來更新 `hosts`，否則新裝置連不上 Pi。
- 加上標籤的裝置不再歸屬個人帳號，且金鑰不會過期。
- 這只限制 Tailscale 網路；Pi 的 SSH 在家中區網 IP 上仍可連，網頁只監聽 127.0.0.1 不受影響。
- 不要開 `tailscale funnel`，那會把網頁公開到整個網際網路。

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
