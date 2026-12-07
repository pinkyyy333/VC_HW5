# Test Sequences

依據 `FinalProject.pptx` 第 11 頁，沿用 A1 現有影片及幀率設定。

| 檔案 | 類型 | 原始影片 | 幀率 | 時長 |
|---|---|---|---:|---:|
| TestSeq1.yuv | complex scene（複雜畫面） | Mobcal | 50 fps | 2.4 秒 |
| TestSeq2.yuv | fast motion（快速運動） | ParkRun | 50 fps | 2.4 秒 |
| TestSeq3.yuv | normal（一般畫面） | FourPeople | 60 fps | 2 秒 |

共同規格：每支連續 **120 frames、1280 × 720、8-bit planar YUV 4:2:0（yuv420p／I420；Y、U、V 順序）**。
每支大小 **165,888,000 bytes**，三支共 **497,664,000 bytes**。
取自各原始 Y4M 的 0-based 第 10–129 幀，未縮放、插幀或有損轉碼。
FPS 採目前 A1 設定；簡報未指定固定 FPS。HEVC 與 VVC 對同一支序列須使用相同幀率。

## 附件

- `metadata.csv`、`metadata.json`：來源 URL、格式、幀率、裁切範圍、大小及 SHA-256。
- `SHA256SUMS`：三支 YUV 的完整性校驗碼。

已逐支確認檔案大小、SHA-256，以及全部 120 幀與本機原始 Y4M 對應影格逐 byte 相同。

## 播放及校驗

Raw YUV 沒有檔頭，不會內嵌解析度或 FPS；播放器及編碼器須明確指定。於本資料夾執行：

```bash
sha256sum -c SHA256SUMS
ffplay -f rawvideo -pixel_format yuv420p -video_size 1280x720 -framerate 50 TestSeq1.yuv
ffplay -f rawvideo -pixel_format yuv420p -video_size 1280x720 -framerate 50 TestSeq2.yuv
ffplay -f rawvideo -pixel_format yuv420p -video_size 1280x720 -framerate 60 TestSeq3.yuv
```

如需從原始來源重建，製作程式及環境檔位於上一層 A1；在 A1 目錄執行：

```bash
python prepare_a1.py --source-dir sources --output-dir "Test Sequences" --no-previews
```

原始影片與既有 A1_dataset 保留於 A1 目錄，未納入本交付資料夾。
