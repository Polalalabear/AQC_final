# AQC_final: SABRE & Noise-Aware SABRE Qubit Mapping Benchmark Suite

完整復現 ASPLOS '19 經典論文 **SABRE**（Gushu Li, Yufei Ding, Yuan Xie, *"Tackling the Qubit Mapping Problem for NISQ-Era Quantum Devices"*, arXiv:1809.02573），並建立與基準演算法（`BasicSwap`、`StochasticSwap`、Qiskit 內建 `SabreSwap`）及 **雜訊感知改良版（Noise-Aware SABRE）** 的量化對比實驗管線。

---

## 演算法核心與論文參數

本專案嚴格對齊論文 Section IV–V 的數學定義與預設超參數：

- **距離矩陣預處理（Section IV-A）**：使用 Floyd-Warshall 演算法計算耦合圖全點對最短路徑（APSP）矩陣 $D$（$O(N^3)$）。
- **前瞻與衰減啟發式函數（Section IV-D, Eq. 2）**：
  $$H = \max(\text{decay}(\text{SWAP}.q_1), \text{decay}(\text{SWAP}.q_2)) \cdot \left( \frac{1}{|F|} \sum_{g \in F} D[\pi(g.q_1)][\pi(g.q_2)] + W \cdot \frac{1}{|E|} \sum_{g \in E} D[\pi(g.q_1)][\pi(g.q_2)] \right)$$
- **預設參數（Section V）**：
  - Extended Set 大小：$|E| = 20$
  - 前瞻權重：$W = 0.5$
  - 衰減增量：$\delta = 0.001$（每 5 個搜尋步或每次執行雙位元閘後重置為 `1.0`）
  - 雙向遍歷搜尋（Section IV-C2）：每次試驗執行 3 次遍歷（Forward $\rightarrow$ Backward $\rightarrow$ Forward），預設 5 次隨機初始映射取最佳解。
- **Noise-Aware SABRE 改良實驗組**：
  - 將邊權重設為負對數保真度 $w(u, v) = -\ln(1 - \epsilon_{uv})$，透過 Floyd-Warshall 建構雜訊加權距離矩陣 $D_{\text{noise}}$。
  - 在候選 SWAP 評分中加入該邊 SWAP 雜訊懲罰（$-3\ln(1 - \epsilon_{uv})$），並在多次雙向試驗中以最大化預期保真度（Estimated Fidelity $\mathcal{F}_{\text{est}} = \prod_g (1 - \epsilon_g)$）為擇優準則。

---

## 專案目錄結構

```text
AQC_final/
├── 1809.02573v2.pdf             # SABRE 原始論文 (Li et al., ASPLOS '19)
├── requirements.txt             # 相依套件版本鎖定 (qiskit>=1.2, networkx, numpy, pandas, matplotlib)
├── pyproject.toml               # pytest 設定
├── README.md                    # 專案說明與執行指南
├── src/
│   ├── __init__.py
│   ├── topology.py              # 5q / IBM Q20 Tokyo / 27q Falcon / 127q Eagle Heavy-Hex 拓撲與 D / D_noise
│   ├── sabre_router.py          # 純 Python / NetworkX 手刻 SABRE 與 Noise-Aware SABRE 核心實作
│   └── benchmarks.py            # QFT / GHZ / Grover / QAOA / Random 電路生成器與多進程平行評測
├── notebooks/
│   └── colab_runner.ipynb       # Google Colab 一鍵同步、平行評測與繪圖入口
├── tests/
│   └── test_sabre.py            # 單元測試與 5-qubit / 27-qubit 硬體拓撲合規性驗證
├── scripts/                     # 簡報素材與文件 PDF 的產生腳本
├── results/                     # CSV 實驗數據與 127q 對比圖
│   ├── benchmark_27q.csv        # 27q 主實驗（5 種 router × 5 種 benchmark）
│   ├── benchmark_127q.csv       # 127q 擴展性實驗
│   ├── ablation_decay_27q.csv   # decay δ 消融實驗
│   ├── ablation_weight_27q.csv  # 前瞻權重 W 消融實驗
│   └── exp_{swaps,depth,fidelity}_comparison_127q.png
├── presentation_bundle/         # 期末報告簡報（23 頁）
│   ├── index.html               # 簡報本體：瀏覽器直接開啟
│   ├── styles.css / slides.js   # 版面與逐步動畫
│   ├── speaker_notes.md         # 每頁講稿
│   ├── AQC_SABRE_slides_editable.pptx  # 可在 PowerPoint / Keynote 編輯的版本
│   └── images/                  # 簡報用圖：exp_*_comparison.png（27q）、exp_*_comparison_127q.png
└── docs/
    ├── presentation_script.md   # 完整逐頁腳本與動畫說明
    └── presentation_design_guide.{tex,pdf}
```

---

## 本地安裝與執行

### 1. 安裝相依套件
```bash
pip install -r requirements.txt
```

### 2. 執行單元測試（含 5-qubit 與 27-qubit 拓撲合規性驗證）
```bash
pytest -v tests/test_sabre.py
```

### 3. 執行本地平行評測管線
```bash
# 27-qubit IBM Falcon Heavy-Hex 評測
python -m src.benchmarks --topology ibm_heavy_hex_27q --qubits 5 10 15 20 27 --workers 4 --output results/benchmark_27q.csv

# 127-qubit IBM Eagle Heavy-Hex 擴展性評測
python -m src.benchmarks --topology ibm_heavy_hex_127q --qubits 20 40 65 95 127 --trials 3 --workers 4 --output results/benchmark_127q.csv
```

---

## Google Colab 雲端平行執行

1. 在 Google Colab 開啟 `notebooks/colab_runner.ipynb`（或直接從 GitHub 載入 `Polalalabear/AQC_final`）。
2. 依序執行所有儲存格，Notebook 將自動：
   - `git clone` / `git pull` 同步最新程式碼並安裝 `requirements.txt`
   - 執行 `pytest` 驗證
   - 呼叫 `src/benchmarks.py` 多進程平行跑完 27-qubit 與 127-qubit 實驗
   - 匯出 `results/benchmark_27q.csv`、`results/benchmark_127q.csv`
   - 繪製 `exp_swaps_comparison.png`、`exp_depth_comparison.png`、`exp_fidelity_comparison.png`（27q）及對應的 `*_127q.png`，存到 `presentation_bundle/images/`（127q 圖另存一份在 `results/`）
   - 把 `results/` 與 `presentation_bundle/images/` 打包成 `colab_results.zip` 下載；解壓後覆蓋回 repo 對應資料夾，簡報圖表就會更新

---

## 如何觀看簡報

簡報在 `presentation_bundle/`，共 23 頁，主題是「用純演算法大幅減少量子電路需要的 SWAP 次數」。操作方式：`←` `→` 或空白鍵翻頁，`N` 開關講稿，`F` 全螢幕，網址加 `#頁碼`（例如 `#16`）可直接跳頁。

### 方法一：線上觀看（GitHub Pages，推薦）

GitHub 檔案頁面只會顯示 HTML 原始碼，不會執行，所以要線上看動畫需要開啟 GitHub Pages（只需設定一次）：

1. 到 repo 的 **Settings → Pages**。
2. **Source** 選 **Deploy from a branch**，Branch 選 `main`、資料夾選 `/ (root)`，按 **Save**。
3. 等一兩分鐘部署完成後，簡報網址是：

   **https://polalalabear.github.io/AQC_final/presentation_bundle/**

之後每次合併進 `main`，網頁會自動更新。

### 方法二：本機開啟

```bash
git clone https://github.com/Polalalabear/AQC_final.git
# 直接用瀏覽器開啟（Chrome / Edge / Safari / Firefox 皆可）
open AQC_final/presentation_bundle/index.html        # macOS
start AQC_final\presentation_bundle\index.html       # Windows
```

不需要安裝任何套件；字型從 Google Fonts 載入，離線時會改用系統字型。

### 方法三：PowerPoint 可編輯版

下載 [`presentation_bundle/AQC_SABRE_slides_editable.pptx`](presentation_bundle/AQC_SABRE_slides_editable.pptx)（在 GitHub 檔案頁按 **Download raw file**）。文字、公式、圖示都是可個別編輯的物件，講稿在備忘稿欄位，逐步出現的內容改成點擊淡入動畫。會移動或變色的動畫（XOR 交換、SABRE 步驟、空間扭曲、原子搬移）在 pptx 中只保留最後一格靜態畫面，完整動畫請看 HTML 版。

> pptx 是從 HTML 版匯出的；在 PowerPoint 裡修改不會同步回 HTML，反之亦然。

講稿全文另見 [`presentation_bundle/speaker_notes.md`](presentation_bundle/speaker_notes.md)，逐頁腳本與動畫設計見 [`docs/presentation_script.md`](docs/presentation_script.md)。
