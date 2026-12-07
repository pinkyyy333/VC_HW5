# HyTIP 期末專題｜給組員的結果與重現包

本包可直接用來看結果、做簡報，也可在有 NVIDIA GPU 的 Linux 工作站重跑。正式測試已完成三支影片各四個 HyTIP 點，以及 HM-18.0、VTM-24.0 各三個 QP37 點。三支影片的正式 HyTIP QP 均為 0、16、32、63。

## 先看這些檔案

| 用途 | 路徑 |
| --- | --- |
| 36 個正式 RD 點，適合放簡報 Part III | `results/report/results.csv` |
| 六筆 BD-rate、PSNR 重疊範圍與覆蓋率 | `results/report/bd_rate.csv` |
| 三張 RD 曲線 | `results/report/TestSeq1_RD.png`、`TestSeq2_RD.png`、`TestSeq3_RD.png` |
| 結果討論與計時 | `results/report/analysis.md`、`results/report/timing.csv` |
| 12 幀／32 幀試測與選點 | `results/pilot12_rd.csv`、`results/pilot32_rd.csv`、`results/selection.json` |
| HyTIP 正式原始日誌、bitstream、逐幀報表和測量 JSON | `results/full120/` |
| QP37 原始日誌、bitstream、結果校驗值 | `bundle/results/baselines/` |
| 作業要求及實驗沿革 | `FinalProject.pdf`、`PROGRESS.md` |

`results/report/results.csv` 中的 `artifact` 欄指向組內資料夾或 log，可從包根目錄開啟。各組的 `original_commands.txt` 保留當時使用的指令和原機路徑，若在另一台機器重跑，使用下面的流程。正式實驗用 120 幀；短片 pilot 只用來選點。

| 影片 | HyTIP 相對 HEVC | HyTIP 相對 VVC |
| --- | ---: | ---: |
| TestSeq1 | +224.58% | +436.65% |
| TestSeq2 | +6.43% | +26.63% |
| TestSeq3 | +12.62% | +58.99% |

正 BD-rate 代表在共同 Y-PSNR 範圍內，HyTIP 平均需要較多碼率。TestSeq1 的 HyTIP 最低實測碼率為 1,837.48 kbps，RD 圖從該點起畫。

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
