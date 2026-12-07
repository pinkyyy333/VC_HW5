# HyTIP 期末專題進度

## 2026-12-05（Asia/Taipei）｜Phase 1、Phase 2 與 Phase 3 靜態審查

本輪範圍為環境／檔案驗證、兩幀實際編解碼與評估審查。正式 HyTIP、HM/VTM QP37、QP pilot 和 BD-rate 結果都等評估方法確認後執行。

### 來源、整理與環境

- 完整閱讀 `FinalProject.pdf` 16 頁，Category B 要求每片四個 learned codec RD 點、HM/VTM LDB 補 QP37、三圖及六筆 PCHIP BD-rate。影片 FPS 以 TA metadata 確認，而非 PDF 第 11 頁的問號。
- 原始交付檔保存在專案根目錄。`bundle/` 保留組員程式，`ta_package/` 存助教 ZIP 解出檔案；`bundle/input/` 使用連結指向 TA 原片。
- 組員 README 聲明上游基底 commit `8e2ea5d778c0d8f272cd45a494aacc305096c1d2`。ZIP 未含 git 歷史，該 commit 為組員提供的版本資訊。上游 README 說明釋出版訓練流程比 ICCV 版更新，論文以 RGB PSNR 和 VTM 17.0 為比較；本作業用 Y-PSNR 和 HM 18.0/VTM 24.0。
- 兩份獨立 shell scripts 與 ZIP 內的 `experiment/{setup_conda,download_weight}.sh` 逐位元組相同。已讀 README、安裝、資料準備、smoke、正式、baseline、評估腳本；Shell 與 Python 語法檢查通過。組員 README 記錄當時已做語法、轉檔、loader 和 PCHIP 檢查，當時未在工作站跑完整模型。
- 系統 Python 3.8.10；Conda 23.1.0 位於 `/usr/local/miniconda3`；主機 nvcc 12.0.140。Driver 570.181，RTX A6000 UUID `GPU-dc0cd4bf-b324-621a-411a-8b2e89811e06`，49,140 MiB，初查占用 15 MiB、利用率 0%。預設沙箱沒有 `/dev/nvidia*`；授權的主機查詢成功。
- `conda create` 首次因沙箱 DNS 失敗，授權後建立獨立 `.conda-env/`（Python 3.10.9），套件快取 `.conda-pkgs/`。為避免命名環境重用及舊腳本的 MKL 相容性問題，採專案 Conda prefix + PyTorch/torchvision 官方 Python wheels（保留 2.1.2/0.16.2，CUDA 12.1），以組員本地原始碼編譯 rANS/CompressAI。沒有修改其他環境。下載與環境紀錄放 `logs/`。
- 原始影片與 I-frame 權重一開始仍在傳輸，暫時無 ZIP 中央目錄。I-frame 完成傳輸後為 124,096,679 bytes，ZIP 完整性通過，以連結供 codec 使用。從官方 GitHub Release 下載 `PSNR-RGB.pth.tar`（324,365,046 bytes），ZIP 完整性通過。
- 修改 `bundle/HyTIP/HyTIP.py` 一處：保留 launcher 提供的 `CUDA_VISIBLE_DEVICES`，避免程式將指定的 A6000 UUID 改回主機索引 0。原始 ZIP 可重現差異。加入 `checks/run_smoke.sh`、`checks/run_codec.py` 與 `checks/check_smoke.py`，保存執行指令、測量、完整 `.bin`、兩份重建及逐幀報告；正式評估程式未修改。

### Phase 3 靜態審查

| 項目 | 現況與處置 |
| --- | --- |
| 原生 PSNR | `HyTIP.py` 對 `[0,1]` 的 RGB 輸入和重建算 MSE，再轉 PSNR，屬 RGB-PSNR。原生 summary 等權平均每個 GOP，尾 GOP 比較短時也不可當作正式序列指標。 |
| `Rate` | `--test` forward 模式用 likelihood entropy estimate，單位 bpp；`--compress` 用實際每段的 payload 加變長長度欄位，排除 NAL header 與 SPS；`--decompress` 也只加讀到的 payload 和長度欄位，單位 bpp。 |
| `rate_bin` 與正式 bitrate | `trainer.py` 以完整檔案 `bytes*8/(W*H*N)` 得 bpp。`measure_hytip.py` 以 `bytes*8*fps/(N*1000)` 得 kbps，涵蓋現有格式全部 SPS、標頭、段長與 payload。幀尺寸、FPS、長度仍需依實際作業驗證。 |
| Y-PSNR | `measure_hytip.py` 讀原片與重建的 8-bit Y 平面，用 255 當 peak，並檢查兩個檔案都剛好 165,888,000 bytes。現行正式腳本傳入編碼端 `yuv/`、沒有獨立解碼，應改成解碼端 `yuv_recon/`，同時驗證兩端輸出，不能只信重建大小。 |
| 聚合 | `measure_hytip.py` 先加總 SSE 再換算序列 PSNR。HM/VTM 預設 summary 的慣例是先逐幀算 dB 再取平均。優先用 TA 原始 log 或 TA 確認 QP22/27/32 的聚合方法和 10-bit 內部 PSNR 取樣口徑，再定稿。建議逐幀 Y-PSNR 等權平均作主要指標（待確認），pooled MSE 保留作診斷。參考 ITU-T HSTP-VID-WPOM §5。 |
| 色彩 | `prepare_input.py` 使用官方 BT.601 係數之反矩陣和 `16/256, 128/256, 128/256`，YUV bytes 除以 255、UV nearest 複製、RGB clip 到 [0,1] 再 `np.rint` 轉 8-bit PNG。重建有 RGB clamp 和 YUV clamp，使用相同 BT.601 矩陣，UV 左上取樣，乘 255 後 `.astype(uint8)` 截斷；不是 round-to-nearest，也不硬裁到 legal YUV 範圍。這是既有 limited-range 風格的矩陣慣例，TA raw YUV 不含 matrix/range metadata，不能從 720p 推定。先比較兩種 rounding 的 round-trip 損失，再確認正式政策。 |
| 序列和 GOP | TA loader 依編號讀 PNG、`shuffle=False`。`--full_seq --gop 32 --test_seq_len 120` 排程 32+32+32+24，I-frame 1/33/65/97，I/P 都使用指定的模型 QP（I 為 DCVC-DC）；HM/VTM LDB `IntraPeriod=-1`、GOPSize=8、internal 10-bit。720p 是外部輸入／重建尺寸，內部 padding 會去除；未打開 `--test_crop`。正式仍需逐幀報告、封包數、EOF 與重建 byte count 檢查。解碼器由 loader 控制迴圈仍依賴 RGB input 及尺寸，並無獨立通用 player；其中 `last_gop_size` 沒有賦值但目前 32+32+32+24 排程不會觸發該分支，改 GOP 需再確認。 |
| 續跑 | `run_full.sh` 只用非空 `.bin` 和編碼端重建大小當作跳過條件；需改成對 input/checkpoint/config/frames 有關聯的完成標記，在解碼、檔案、幀數驗證和 metrics 寫入成功後才標記。 |
| Baseline | 腳本有 HM/VTM QP37 與 log parser。正式前確認組員是否已有結果；需驗證 encoder 版本、LDB cfg、summary 每片 120 幀，避免 HM build 腳本覆寫 TA cfg（目前會以來源樹 cfg 複製到同名路徑）。 |
| PCHIP | 現有程式以 PSNR 為自變數，在共同區間積分 log-rate，拒絕零重疊及重複 PSNR；建議顯式 `extrapolate=False`、再檢查曲線碼率單調及重疊寬度／比例。`all_rd_points.csv` 正式輸出需對應為 `results.csv`。 |

參考：<https://arxiv.org/html/2508.02072v2>、<https://github.com/NYCU-MAPL/HyTIP>、<https://www.itu.int/dms_pub/itu-t/opb/tut/T-TUT-ASC-2020-HSTP1-PDF-E.pdf>。

### 執行紀錄

- 助教 ZIP 上傳完成後通過 `unzip -t`，三支影片均與 TA SHA-256 相符。TA metadata 和 18 筆 reference CSV 與組員 bundle 版本相同。TA 的 HM/VTM README 明確指示取 encoder `a` summary，VTM README 特別指出其 10-bit 內部結果與 8-bit 重建後重算值有差異；應保留 TA 原數字並揭露 codec 的評估精度差異。
- Conda prefix 安裝與本地 codec extensions 編譯完成，`pip check` 通過。套件版本詳見 `logs/pip-freeze.txt` 與 `logs/conda-explicit.txt`。
- 第一次 GPU smoke（`bundle/results/smoke_a6000_qp32/`）完成原片驗證與轉檔，A6000 可見；模型入口讀 `user_info/key.yml` 時碰到未加引號的 `*` 佔位字，PyYAML 將其視為無效 alias，尚未到 codec 編碼。已將解出版本的純星號佔位字換成有效空字串，測試模式的 Comet 維持 disabled，保留第一輪完整 log。
- 第二次 smoke（`bundle/results/smoke_a6000_qp32_retry/`）通過 checkpoint 初始化後，由於新監測 wrapper 以 import 呼叫 `main()`，原程式只在 `__main__` 初始化的 `log_level` 尚未定義。改以 `runpy.run_path(..., run_name="__main__")` 執行原入口並保留外層 GPU 計量，未改模型。
- TA 原版及 bundle 的 HM/VTM cfg 逐一比對一致。用人工定義的兩條曲線驗證 PCHIP 的 -25% 已知比例及無重疊拒絕行為，沒有產生作業 BD-rate。
- 第三次 smoke（`bundle/results/smoke_a6000_qp32_verified/`）成功。A6000、Torch 2.1.2+cu121，TestSeq3 幀 1–2、QP32、GOP2。兩個 checkpoint strict loading、C++ entropy coding、兩次獨立執行、YUV byte compare 與逐幀報告檢查均通過。選用 PyTorch CUDA `grid_sample` fallback，未建置選用的自訂 motion compensation kernel；同一環境下再測正式時間。
- bitstream 40,987 bytes，含兩個 SPS、I/P 封包，SPS 皆為 1280×720；9,836.880 kbps、約 0.177895 bpp。兩份 2,764,800-byte YUV 相同，原始 Y 對解碼 Y 的逐幀平均 41.3268 dB，pooled 41.2604 dB，原生 RGB-PSNR 38.7466 dB。此兩幀實驗的 I-frame 比例 1/2，僅驗證流程。
- 編／解端程序耗時 4.43／4.28 秒（包含 import、模型載入及輸出）；PyTorch peak allocated 3566／3518 MiB，reserved 4514／4344 MiB。詳細摘要、原始輸出及指令同目錄保存。
- Round-trip 樣本為每支影片前兩幀，沿用 `prepare_input.convert_frame` 和 `RGB2YUV_v2` 的 BT.601，Y-PSNR 為逐幀平均。截斷 vs round-to-nearest：TestSeq1 50.701 vs 57.284 dB，TestSeq2 48.879 vs 53.297 dB，TestSeq3 51.003 vs 70.609 dB。完整數值與 GOP 32、尾 GOP 24 的靜態 loader 排程驗證於 `verification.json`。
- Phase 1、Phase 2 完成，Phase 3 靜態審查完成。影片、兩份權重與 TA reference points 齊全；TA 檔案只含 encoder 建置腳本和 cfg，未找到現成 HM/VTM executable 或 QP37 本地結果。未執行 Phase 4–6。

### 等待評估方法確認後

1. 保留完整 .bin 碼率，固定色彩矩陣及 quantization；建議 BT.601 成對轉換與 round-to-nearest，對原始 Y 與獨立解碼的 8-bit Y 做逐幀 PSNR，另存 pooled Y-PSNR。TA 已公布 anchors 按其原 encoder summary 使用，註記精度差異。再對每片 120 幀跑純色彩 round-trip 記錄轉換上限。
2. 確認組員有無 HM/VTM QP37 結果。有則匯入經驗證的原始 log，否則分別使用正確版本與原版 TA LDB cfg 補六組，不重新執行既有 anchors。
3. 每支影片先用短片選幾個 QP 探索範圍，例如 0/16/32/48/63，調整並用一個 32 幀 GOP 確認 I-frame 開銷與六組重疊。保存 pilot 及四個正式操作點的選擇理由。
4. 完成 12 組 120 幀編解碼、封包/EOF/逐幀數及一致性驗證、逐組完成標記、真實 bitstream、必要重建、環境/命令/耗時/顯存紀錄。保留兩份 8-bit 重建的上限約 3.71 GiB，可用 hash 留證後依需求保留其中一份。
5. 輸出 `results.csv`、每片一圖、`bd_rate.csv`、時間與環境統計及可重現 README。六筆 PCHIP 僅用共同 PSNR 範圍，記錄 dB 界線及比例，過窄則回 pilot 調點。

## 2026-12-06（Asia/Taipei）｜背景 QP37 與 HyTIP pilot

- 使用者已授權開始背景實驗。工作站以專案專用 tmux socket `logs/overnight.tmux` 執行三個 detached sessions。HM/VTM 各自依序跑三支原片的 QP37，編譯各限兩個 jobs 並降低 CPU 優先權。HyTIP 逐次只用 A6000，先過兩幀驗證，再跑每片前 12 幀、QP 0/16/32/48/63，共 15 組 pilot。沒有啟動 12 組完整 HyTIP 實驗。
- baseline 以 `overnight/baseline.sh` 在專案內取得並核對 HM-18.0 `fb4486d5ab5d0cd3b6a71659c7d5eb4509f2a4ce`、VTM-24.0 `ca331de230f27e0489df9d2fa6c006e2dcd2ed89`，直接引用 `ta_package/` 的原版 cfg。VTM 官方該版 CMake 建置目標是 `EncoderApp`，初次嘗試的 `EncoderAppStatic` 已更正。HM 第一次已編譯成功，但執行中的腳本與編輯重疊導致 shell 變數錯誤，在重用建置後成功開始編碼。每組保存實際命令、原始 log、bitstream 與有 checksum 的完成標記；完整結果才能續跑時跳過。
- 已查核上述兩個精確版本的 `TEncAnalyze.h`／`Analyze.h` 與 encoder option，預設皆為逐幀 PSNR（dB）算術平均。兩套 TA LDB cfg 均沒有啟用 MSE-based PSNR。保留 10-bit encoder summary 原數值，HyTIP 使用 8-bit 解碼輸出。
- 在抽出的 `HyTIP.py` 加入 `--round_yuv`，使編碼端與獨立解碼端的 8-bit YUV 輸出在乘 255 後採 nearest rounding。未啟用時保留舊有截斷行為。背景 pilot 開啟這個參數，從完整 bitstream 算 kbps，比較原片和獨立解碼的 Y 平面，保留逐幀平均、pooled PSNR、時間和顯存；確認 encoder/decoder YUV、幀序和封包數相符才寫完成標記。
- 01:57 確認 `qp37-hm`、`qp37-vtm`、`hytip-pilot` 三個 tmux 工作已啟動。HM 開始 TestSeq1 編碼，VTM 正在編譯，A6000 已使用約 4.2 GiB，pilot 正在等待顯存用量低於 2 GiB，每分鐘複查、最多等 8 小時。離開 Codex 不會停止這些 tmux 工作。
- 持續寫入 `logs/hm_qp37_background.log`、`logs/vtm_qp37_background.log`、`logs/hytip_pilot_background.log`。結果位於 `bundle/results/baselines/` 及 `bundle/results/pilot_round_yuv_12frames/`；`exit_code` 記錄工作狀態或退出碼，個別完成結果為 `*.done.json`。

### 2026-12-06 16:51｜背景實驗完成核對

- HM-18.0 QP37 3/3 組於 02:52 完成，VTM-24.0 QP37 3/3 組於 05:04 完成。逐組重驗 120 幀 summary、bitstream 及 log checksum，全部通過。
- HyTIP 兩幀取整驗證與 15/15 組、每組 12 幀的 pilot 於 02:05 完成。三個工作均以 exit code 0 結束。Pilot CSV 位於 `bundle/results/pilot_round_yuv_12frames/pilot_rd.csv`。
- 短片 pilot QP 0–63 的 Y-PSNR 範圍依序為 33.12–36.88、30.23–33.51、40.02–43.31 dB，與兩種 baseline 都有重疊。尚待同一 32 幀 GOP 複核後選定各片四點，並驗證 120 幀完整輸出。12 組正式 HyTIP、RD 圖和 BD-rate 尚未執行。

### 2026-12-06 17:20｜繼續 32 幀複核與正式實驗

- 啟動專案 tmux session `hytip-reproduction`。順序為 15 組 32 幀 GOP 複核、按兩種 anchor PSNR 覆蓋挑選每片四點、12 組完整 120 幀編解碼，最後自動產生 CSV、三張 RD 圖與 PCHIP 比較。
- `HyTIP.py` 改由 loader batch 長度控制最後一個 GOP，移除引用未定義 `last_gop_size` 的分支。`trainer.py` 解碼加上 EOF 檢查。`overnight/formal.sh` 及 `measure_run.py` 保留指令、指紋、逐幀原片 Y 與解碼結果、重建一致性、I-frame 索引、時間及峰值顯存。PCHIP 顯式關閉外插，並檢查每組曲線單調和至少 1 dB 重疊。
- 三支各 120 幀的無壓縮 BT.601 luma round-trip 均完成。截斷→取整的逐幀平均分別為 TestSeq1 50.561→56.686 dB，TestSeq2 49.277→54.486 dB，TestSeq3 51.023→70.537 dB。完整測量見 `logs/full_color_roundtrip.json`。
- 重現環境、指令和評估細節已整理至 `README.md`。背景工作仍在 `logs/hytip_formal_background.log` 記錄進度。

- 15/15 組 32 幀 pilot 通過。正式使用 QP：TestSeq1 [0, 16, 32, 63]、TestSeq2 [0, 16, 32, 63]、TestSeq3 [0, 16, 32, 63]。詳見 `selection.json`。

- 正式 HyTIP 12/12 組通過 120 幀及重建驗證，已產生 36 筆 RD 數據、三張曲線、六筆 PCHIP BD-rate 和時間統計，見 `bundle/results/reproduction/report/`。
