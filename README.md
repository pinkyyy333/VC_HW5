# HyTIP 期末專題｜給組員的結果與重現包

**實驗、圖表與數據都已完成。** 做簡報或寫報告可以直接取用下列檔案。重跑的環境與指令放在後半部。

## 做報告從這裡開始

| 簡報放哪裡 | 可直接取用 |
| --- | --- |
| Part I 論文介紹 | [HyTIP 論文](https://arxiv.org/abs/2508.02072) · [官方程式](https://github.com/NYCU-MAPL/HyTIP) |
| Part II 實驗設定 | 下方的「設定摘要」，以及 [作業要求](FinalProject.pdf) |
| Part II 結果圖 | [TestSeq1（複雜場景）](results/report/TestSeq1_RD.png) · [TestSeq2（快速運動）](results/report/TestSeq2_RD.png) · [TestSeq3（一般場景）](results/report/TestSeq3_RD.png) |
| Part II 結果表和討論 | 下方的 BD-rate 表 · [實驗分析](results/report/analysis.md) · [編解碼時間與顯存](results/report/timing.csv) |
| Part III 原始數據（不用口頭報告） | [36 個正式 RD 點](results/report/results.csv) · [六筆 BD-rate 與共同 PSNR 區間](results/report/bd_rate.csv) |

**設定摘要。** 三支影片均為 1280×720、8-bit YUV420，每支 120 幀，幀率依序 50、50、60 fps。HyTIP 每支測 QP 0、16、32、63，共 12 組，碼率取實際 bitstream，畫質以解碼結果的 Y-PSNR 衡量。HEVC／VVC 沿用助教的 HM-18.0／VTM-24.0 LDB 設定，QP22、27、32 用助教數據，QP37 是本組補跑的六組。

**可放進簡報的 BD-rate 表。** 正值代表在共同 Y-PSNR 區間內，HyTIP 平均需要更多碼率。

| 影片 | HyTIP 相對 HEVC | HyTIP 相對 VVC |
| --- | ---: | ---: |
| TestSeq1 | +224.58% | +436.65% |
| TestSeq2 | +6.43% | +26.63% |
| TestSeq3 | +12.62% | +58.99% |

**上台可以這樣講。** 先用一張設定頁交代資料和基準，接著依序看三張 RD 圖，再用上表收尾。

- **怎麼看圖。** 橫軸是對數刻度的 bitrate（kbps），縱軸是 Y-PSNR（dB）。同一個 Y-PSNR 下，越靠左表示需要的碼率越低。
- **哪支差異最大。** TestSeq1 差距最大，TestSeq2 最接近基準。TestSeq1 的 HyTIP 最低實測點是 QP 0、1,837.48 kbps、33.25 dB，低於 1,000 kbps 的區域沒有 HyTIP 實測點。它和兩種基準仍有 33.25–36.98 dB 的共同區間可比較。
- **怎麼和論文對照。** 本作業用 Y-PSNR、HM-18.0 和 VTM-24.0，論文主要用 RGB 指標比較 VTM-17.0。這次 HyTIP 每支片有四個 I-frame，基準 LDB 只有首幀是 I-frame。把這些列為實驗設定差異，避免把差距歸因到單一因素。

### 想核對數字時

- [12 幀試測](results/pilot12_rd.csv)、[32 幀試測](results/pilot32_rd.csv) 和 [選點理由](results/selection.json) 說明四個 QP 怎麼選。
- [HyTIP 正式紀錄](results/full120/) 和 [HM／VTM QP37 紀錄](bundle/results/baselines/) 有原始 log 與 bitstream。正式 CSV 的 `artifact` 欄指向對應紀錄。
- [完整進度紀錄](PROGRESS.md) 有驗證過程與實驗沿革。

## 重新產出圖表

看現有 CSV、PNG、Markdown 可直接開啟。若要用既有實測結果重畫，在專案根目錄建立下方 Conda 環境，然後執行：

```bash
bash regenerate_plots.sh
```

新圖和數據輸出在 `results/regenerated/`。這一步只用 CSV 和已附的 HM/VTM 日誌，不需要原始影片、權重或 GPU。

## 從原始影片重跑

準備 Linux x86-64、Conda、C++ 編譯器、CMake、Git、unzip，以及 NVIDIA CUDA 可用的工作站。原測試使用 RTX A6000、Python 3.10.9、PyTorch 2.1.2（CUDA 12.1）。已編譯的套件、Conda 環境、兩份原始重建 YUV 和轉換用 PNG 沒有打包。

1. 將助教的 `FinalProject.zip` 放到根目錄，執行 `bash prepare_inputs.sh FinalProject.zip`。也可直接放三支原片到 `bundle/input/`，再執行 `(cd bundle/input && sha256sum -c ../experiment/ta/SHA256SUMS)`。
2. 將兩份權重放到 `bundle/HyTIP/models/`：
   - `PSNR-RGB.pth.tar`（324,365,046 bytes），可從 [HyTIP ModelWeights release](https://github.com/NYCU-MAPL/HyTIP/releases/tag/ModelWeights) 下載。
   - `cvpr2023_image_psnr.pth.tar`（124,096,679 bytes），使用組內提供的 I-frame 權重，或查看 `bundle/experiment/download_weight.sh` 記錄的 DCVC-DC 來源。
   - 放好後執行 `sha256sum -c weights.sha256`，核對是否為正式試驗使用的版本。
3. 建立隔離 Conda 環境並編譯本地 codec：

   ```bash
   conda create --prefix "$PWD/.conda-env" --file logs/conda-explicit.txt
   .conda-env/bin/python -m pip install -r logs/pip-freeze.txt
   .conda-env/bin/python -m pip install wheel==0.48.0
   .conda-env/bin/python -m pip install --no-deps --no-build-isolation -e bundle/HyTIP
   ```

4. 選擇空閒 GPU。從 `nvidia-smi -L` 複製 UUID，執行 `export HYTIP_GPU_UUID=GPU-你的裝置UUID`。用少量影格確認模型能載入及編解碼一致，再執行正式流程。

   ```bash
   HYTIP_ROUND_YUV=1 bash checks/run_smoke.sh "$PWD/bundle/results/teammate_smoke"
   nice -n 5 bash overnight/formal.sh
   ```

   `formal.sh` 會先跑 32 幀複核和選點，再跑 120 幀並輸出新結果到 `bundle/results/reproduction/`。若要補跑缺少的 QP37，用 `bash overnight/baseline.sh hm` 和 `bash overnight/baseline.sh vtm`。包內已有完整的 QP37，正式流程會核對並沿用它們。QP22、27、32 讀助教 CSV。

## 實驗口徑

本包以組員提供的 HyTIP 程式和公開 PSNR-RGB 權重為基底，bundle README 記錄的上游 commit 為 `8e2ea5d778c0d8f272cd45a494aacc305096c1d2`。公版程式的訓練流程較 ICCV 版更新。 [HyTIP 原始碼](https://github.com/NYCU-MAPL/HyTIP) · [論文](https://arxiv.org/abs/2508.02072)

- HyTIP 用完整 bitstream 算 kbps。Y-PSNR 比較原片與獨立解碼的 8-bit Y 平面，逐幀算 dB 再平均。色彩轉換沿用 BT.601，輸出量化採四捨五入。
- HyTIP 為 GOP 32，每片有四個 I-frame。HM/VTM 為助教原版 LDB 設定，只有第一幀是 I-frame，Y-PSNR 引用 encoder summary。
- 每個 BD-rate 使用 PCHIP 對 log bitrate 積分。積分限制在兩條曲線有共同 Y-PSNR 的範圍。
- 實驗數據和程式已整理好。若用於正式提交，按作業要求確認組別編號，把 ZIP 命名為 `{groupID}_final.zip`，注意 ZIP 內不要多包一層資料夾。
