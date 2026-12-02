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
├── README.md                    # 專案說明與執行指南
├── src/
│   ├── __init__.py
│   ├── topology.py              # 5q / IBM Q20 Tokyo / 27q Falcon / 127q Eagle Heavy-Hex 拓撲與 D / D_noise
│   ├── sabre_router.py          # 純 Python / NetworkX 手刻 SABRE 與 Noise-Aware SABRE 核心實作
│   └── benchmarks.py            # QFT / GHZ / Grover / QAOA / Random 電路生成器與多進程平行評測
├── notebooks/
│   └── colab_runner.ipynb       # Google Colab 一鍵同步、平行評測與 Matplotlib 繪圖入口
├── tests/
│   └── test_sabre.py            # 單元測試與 5-qubit / 27-qubit 硬體拓撲合規性驗證
└── results/                     # CSV 實驗數據與對比圖表輸出目錄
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
   - 匯出 `results/benchmark_27q.csv`、`results/benchmark_127q.csv` 並繪製 `results/comparison_27q.png`、`results/comparison_127q.png`
