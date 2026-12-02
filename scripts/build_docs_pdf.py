"""Compile docs/presentation_design_guide.pdf mirroring docs/presentation_design_guide.tex.

Uses ReportLab with Microsoft JhengHei (Traditional Chinese) and Matplotlib
mathtext (300 DPI) so the PDF builds cleanly even on machines without a local
XeLaTeX installation, while docs/presentation_design_guide.tex remains 100%
XeLaTeX / Overleaf compatible.
"""

from __future__ import annotations

import io
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import cm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    HRFlowable,
    Image,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)


def render_math_img(tex: str, fontsize: int = 12, width_cm: float = 16.0) -> Image:
    fig = plt.figure(figsize=(9.5, 1.05), dpi=300)
    fig.patch.set_alpha(0.0)
    fig.text(0.5, 0.5, tex, ha="center", va="center", fontsize=fontsize, color="#0F141E")
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=300, bbox_inches="tight", pad_inches=0.06, transparent=True)
    plt.close(fig)
    buf.seek(0)
    img = Image(buf)
    target_w = width_cm * cm
    scale = min(0.56, target_w / img.drawWidth)
    img.drawWidth *= scale
    img.drawHeight *= scale
    return img


def build_pdf() -> Path:
    pdfmetrics.registerFont(TTFont("MSJH", r"C:\Windows\Fonts\msjh.ttc", subfontIndex=0))
    pdfmetrics.registerFont(TTFont("MSJH-Bold", r"C:\Windows\Fonts\msjhbd.ttc", subfontIndex=0))

    root = Path(__file__).resolve().parent.parent
    out_pdf = root / "docs" / "presentation_design_guide.pdf"
    out_pdf.parent.mkdir(parents=True, exist_ok=True)

    doc = SimpleDocTemplate(
        str(out_pdf),
        pagesize=A4,
        leftMargin=2.0 * cm,
        rightMargin=2.0 * cm,
        topMargin=1.8 * cm,
        bottomMargin=1.8 * cm,
        title="AQC_final 專題簡報撰寫與視覺設計要點",
        author="Polalalabear / AQC_final",
    )

    c_dark = colors.HexColor("#0F141E")
    c_sabre = colors.HexColor("#1B7A94")
    c_muted = colors.HexColor("#556070")
    c_light = colors.HexColor("#F4F7FB")
    c_redbg = colors.HexColor("#FFF2F1")
    c_border = colors.HexColor("#D5DEE8")

    s_title = ParagraphStyle("Title", fontName="MSJH-Bold", fontSize=18, leading=24, alignment=1, textColor=c_dark, spaceAfter=4)
    s_sub = ParagraphStyle("Sub", fontName="MSJH", fontSize=10.5, leading=15, alignment=1, textColor=c_muted, spaceAfter=4)
    s_meta = ParagraphStyle("Meta", fontName="MSJH", fontSize=8.6, leading=13, alignment=1, textColor=c_muted, spaceAfter=8)
    s_h1 = ParagraphStyle("H1", fontName="MSJH-Bold", fontSize=12.8, leading=18, textColor=c_sabre, spaceBefore=10, spaceAfter=4)
    s_body = ParagraphStyle("Body", fontName="MSJH", fontSize=9.4, leading=14.8, textColor=c_dark, spaceAfter=4)
    s_bullet = ParagraphStyle("Bullet", fontName="MSJH", fontSize=9.3, leading=14.5, textColor=c_dark, leftIndent=14, firstLineIndent=-8, spaceAfter=3)
    s_cell = ParagraphStyle("Cell", fontName="MSJH", fontSize=8.2, leading=11.8, textColor=c_dark)
    s_cell_b = ParagraphStyle("CellB", fontName="MSJH-Bold", fontSize=8.2, leading=11.8, textColor=colors.white)

    story = [
        Paragraph("AQC_final 專題簡報撰寫與視覺設計要點", s_title),
        Paragraph("15 分鐘量子計算初學者導覽：SABRE 復現、雜訊感知改良與 3Blue1Brown 動畫整合", s_sub),
        Paragraph(
            "對應論文：Gushu Li et al. (ASPLOS '19, arXiv:1809.02573)　|　簡報目錄：presentation_bundle/　|　動畫腳本：scripts/render_3b1b_animations.py",
            s_meta,
        ),
        HRFlowable(width="100%", thickness=1.2, color=c_sabre, spaceAfter=8),
    ]

    # 1. Audience & Narrative
    story.append(Paragraph("1. 聽眾定位與核心敘事原則", s_h1))
    story.append(
        Paragraph(
            "本簡報專為 <b>15 分鐘、對象為量子計算初學者</b> 的專題報告設計，讓未修過量子力學的聽眾也能直觀掌握「量子編譯器位元映射（Qubit Mapping）」的動機、演算法巧思與實驗成效。",
            s_body,
        )
    )
    for b in [
        "• <b>貫穿全場的生活化比喻（教室換座位）</b>：學生＝邏輯量子位元；兩個人講悄悄話＝雙位元閘（CNOT，限相鄰座位）；沿路換座位＝插入 SWAP（1 SWAP = 3 CNOT）；傳話越換越易錯＝硬體雜訊累積與退相干；施工爛路＝3%–6% 高錯誤率熱點連線。",
        "• <b>先看動畫，再給專有名詞與公式</b>：避免滿版純文字與裸公式；先播放 3Blue1Brown 色彩同步動畫建立直覺，再於下一頁以色塊拆解公式意義。",
        "• <b>主動式互動停格</b>：所有 &lt;video&gt; 均設定 muted、loop、controls 並支援空白鍵（Space）或點擊暫停，搭配 OpenSlide 分層揭露（Fragment）引導台下互動。",
    ]:
        story.append(Paragraph(b, s_bullet))

    # 2. 5-Part Structure
    story.append(Paragraph("2. 五段式簡報架構與 15 分鐘時間配置（共 14 頁）", s_h1))
    slide_rows = [
        [Paragraph(h, s_cell_b) for h in ["頁碼", "章節與主題", "時長", "互動 / 媒體", "核心傳達重點"]],
        ["1", "封面與全場比喻總覽", "0:45", "靜態總覽", "破題「幫量子電腦排座位」，預告三大亮點"],
        ["2", "一、鄰座講悄悄話的教室", "1:00", "27q 耦合圖", "IBM 27q Heavy-Hex 稀疏連線與雜訊熱點"],
        ["3", "一、遠距離互動的代價", "1:15", "SVG 四步點擊", "紅框警告 → SWAP 鏈 → 準確率條即時下滑"],
        ["4", "二、NP-Complete 組合爆炸", "1:00", "數據對比", "27! ≈ 10^28；BKA 吃爆 378 GB vs SABRE O(N)"],
        ["5", "二、先看動畫再懂公式", "1:30", "01_sabre...mp4", "35 秒動畫：藍色現在、橘色未來三步、平滑 SWAP"],
        ["6", "二、色塊拆解啟發式公式", "1:00", "3 階段揭露", "拆解 Front (F)、Extended (E)、Decay (δ=0.001)"],
        ["7", "二、雙向遍歷最佳化開局", "0:30", "3 階段揭露", "Forward → Backward → Forward 倒推黃金開局"],
        ["8", "三、幾何最短路徑的盲點", "1:00", "公式色塊", "指出高雜訊施工路段，引出 w = -ln(1 - ε)"],
        ["9", "三、雜訊空間扭曲動畫", "1:30", "02_noise...mp4", "18 秒動畫：紅邊拉長變形、綠線優雅繞道"],
        ["10", "觀念防雷卡（Myth-Busting）", "1:15", "3 階段紅綠揭露", "進入數據前一次破解初學者三大常見誤區"],
        ["11", "四、四項實驗指標白話翻譯", "0:45", "4 階段揭露", "SWAP 數、2Q 增加率、電路深度、預期保真度"],
        ["12", "四、27q SWAP 與深度對比", "1:00", "2 階段揭露", "五組完整對比：手刻 SABRE 狂省 66.5% SWAP"],
        ["13", "四、保真度、消融與 127q", "1:15", "2 階段揭露", "Grover/QFT 4.5–4.8x 提升；127q 6.68 秒完賽"],
        ["14", "五、總結與 2026 前沿彩蛋", "1:45", "03_super...mp4", "資工搜尋 × 應數圖論；中性原子光學鑷子收尾"],
    ]
    tbl_data = [slide_rows[0]] + [[Paragraph(c, s_cell) for c in r] for r in slide_rows[1:]]
    t1 = Table(tbl_data, colWidths=[1.0 * cm, 4.1 * cm, 1.2 * cm, 2.8 * cm, 7.8 * cm], repeatRows=1)
    t1.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), c_dark),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, c_light]),
                ("BACKGROUND", (0, 10), (-1, 10), c_redbg),
                ("GRID", (0, 0), (-1, -1), 0.4, c_border),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("TOPPADDING", (0, 0), (-1, -1), 3.5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3.5),
            ]
        )
    )
    story.append(t1)

    # 3. 3b1b Visual Spec
    story.append(Paragraph("3. 3Blue1Brown (Manim) 統一視覺與圖表規範", s_h1))
    pal_rows = [
        [Paragraph(h, s_cell_b) for h in ["語意角色", "Hex 色碼", "視覺定位與使用位置"]],
        ["BasicSwap / 誤區 / 雜訊熱點", "#FC6255 (亮紅)", "基準曲線、紅框警告、高雜訊施工邊、誤解防雷卡"],
        ["StochasticSwap / 衰減因子", "#9A72AC (紫)", "隨機基準曲線、公式中 max(decay) 區塊"],
        ["原生 SABRE / Front Layer", "#58C4DD (3b1b 藍)", "原生 SABRE 曲線、現在任務距離公式區塊"],
        ["Noise-Aware SABRE / 真實原理", "#83C167 (3b1b 綠)", "雜訊感知曲線、安全繞道路徑、防雷卡真實原理"],
        ["關鍵標註箭頭 / Look-Ahead", "#F0AC5F (金橘)", "折線圖關鍵下降箭頭、未來三步 Extended Set"],
        ["文字與虛線格線", "#ECECEC / #444444", "深色背景文字與 alpha=0.4 虛線格線"],
    ]
    t2 = Table([pal_rows[0]] + [[Paragraph(c, s_cell) for c in r] for r in pal_rows[1:]], colWidths=[4.6 * cm, 3.2 * cm, 9.1 * cm], repeatRows=1)
    t2.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), c_dark),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, c_light]),
                ("GRID", (0, 0), (-1, -1), 0.4, c_border),
                ("TOPPADDING", (0, 0), (-1, -1), 3.5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3.5),
            ]
        )
    )
    story.append(t2)
    story.append(Spacer(1, 5))
    for b in [
        "• <b>投影圖表版面</b>：figsize=(10, 5.5)、300 DPI、隱藏上/右邊框（axes.spines.top/right = False）；標題 18pt 粗體、座標軸 14pt、刻度與圖例 12pt。",
        "• <b>透明匯出與無縫覆蓋</b>：plt.savefig(..., bbox_inches='tight', transparent=True)，且 Colab 匯出檔名與 presentation_bundle/index.html 完全一致，解壓覆蓋即可即時更新。",
        "• <b>三支 1080p Manim 動畫</b>：01_sabre_formula_sync.mp4（35s 公式與藍橘節點同步）、02_noise_space_warp.mp4（18s 紅邊物理拉長繞道）、03_superconducting_vs_neutral_atom.mp4（15s 超導 SWAP vs 光學鑷子）。",
    ]:
        story.append(Paragraph(b, s_bullet))

    # 4. Formula Breakdown
    story.append(Paragraph("4. 核心數學公式之色塊拆解呈現法", s_h1))
    story.append(Paragraph("面對初學者先以動畫建立直覺，再將 SABRE Eq. (2) 拆為「紫色衰減 ×（藍色現在距離 ＋ 橘色未來三步距離）」：", s_body))
    story.append(
        render_math_img(
            r"$H = \max(\mathrm{decay}(q_1),\mathrm{decay}(q_2)) \cdot \left[\frac{1}{|F|}\sum_{g\in F} D[\pi(g.q_1)][\pi(g.q_2)] + W\cdot\frac{1}{|E|}\sum_{g\in E} D[\pi(g.q_1)][\pi(g.q_2)]\right]$",
            fontsize=11.5,
        )
    )
    story.append(Paragraph("Noise-Aware SABRE 將邊權重替換為負對數保真度，並以預期保真度作為多次雙向試驗擇優準則：", s_body))
    story.append(
        render_math_img(
            r"$w_{\mathrm{noise}}(u,v) = -\ln(1 - \epsilon_{uv}), \qquad \mathcal{F}_{\mathrm{est}} = \prod_{g \in \mathcal{C}_{\mathrm{routed}}} (1 - \epsilon_g)$",
            fontsize=12,
        )
    )

    # 5. Myth-Busting
    story.append(Paragraph("5. 初學者三大觀念防雷卡（Myth-Busting）設計", s_h1))
    story.append(Paragraph("放置於 Slide 10（實驗數據之前），左紅（常見誤解）先拋問題、點擊揭露右綠（真實原理）：", s_body))
    myths = [
        (
            "誤區一：演算法能讓「單次交換」變快？",
            "不是讓交換變快，而是減少交換總次數。單一 SWAP 速度由晶片物理決定，軟體無法改變；SABRE 靠路線規劃大幅減少換位次數，縮短總電路深度以避免退相干。",
            "過場金句：「這裡大家常會有一個誤會，以為我們是讓交換變快，其實剛好相反……」",
        ),
        (
            "誤區二：走「最短路徑」就一定最準確？",
            "最短的路可能正在「施工」（高錯誤率連線）。實體晶片各邊品質不一，Noise-Aware SABRE 寧願多換一次座位繞遠路，也要避開壞連線以換取更高預期保真度。",
            "過場金句：「走步數最短的路就一定最準嗎？剛才的空間扭曲已經給我們答案了！」",
        ),
        (
            "誤區三：SABRE 算出來的就是「絕對最少」的換法？",
            "這是 NP-Complete 組合爆炸問題，SABRE 求的是「又快又好」的近似最佳解。在 127-qubit 晶片硬算全域最佳解需耗時數天，SABRE 在幾秒內即可逼近最佳解。",
            "過場金句：「在 127-qubit 硬找完美解會算到天荒地老，SABRE 求的是工程上最實用的黃金平衡！」",
        ),
    ]
    for title_m, truth_m, quote_m in myths:
        box = Table(
            [
                [
                    Paragraph(
                        f'<font color="#FC6255"><b>[誤解] {title_m}</b></font><br/>'
                        f'<font color="#2E7D32"><b>[正解]</b></font> {truth_m}<br/>'
                        f'<font color="#556070">{quote_m}</font>',
                        s_body,
                    )
                ]
            ],
            colWidths=[16.9 * cm],
        )
        box.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, -1), c_light),
                    ("BOX", (0, 0), (-1, -1), 0.7, c_border),
                    ("LINEBEFORE", (0, 0), (0, -1), 3.5, c_sabre),
                    ("LEFTPADDING", (0, 0), (-1, -1), 10),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 10),
                    ("TOPPADDING", (0, 0), (-1, -1), 6),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                ]
            )
        )
        story.append(box)
        story.append(Spacer(1, 5))

    # 6. Experimental Highlights
    story.append(Paragraph("6. 實驗結果呈現要點與誠實研究討論（Colab 真實數據）", s_h1))
    for b in [
        "• <b>IBM 27-qubit Falcon Heavy-Hex（5–27q 平均）</b>：純 Python 手刻 SABRE(decay) 平均僅需 <b>83.84 SWAPs / 深度 289.8</b>，較 Qiskit BasicSwap（250.64 SWAPs）狂省 <b>66.5%</b>（QFT-27 達 <b>79.7%</b>），且略優於 Qiskit 官方 Rust 版 SabreSwap（87.44 SWAPs / 深度 314.0）。",
        "• <b>Noise-Aware SABRE 保真度優勢</b>：於雜訊敏感密集糾纏電路顯著提升——<b>Grover-20q 4.80×</b>、<b>QFT-27q 4.48×</b>、<b>Random-20q 3.35×</b>、<b>GHZ-27q +16.8%</b>。",
        "• <b>IBM 127-qubit Eagle 擴展性與延伸討論</b>：127-qubit 滿載實測手刻 SABRE 僅耗時 <b>6.68 秒</b>，平均深度 <b>2793.4</b> 優於官方版（2869.6）；口頭報告並誠實指出，在 127q 超稀疏大圖上固定雜訊權重易造成過度繞道，未來可朝「依拓撲直徑自適應調整雜訊權重」優化。",
    ]:
        story.append(Paragraph(b, s_bullet))

    doc.build(story)
    return out_pdf


if __name__ == "__main__":
    p = build_pdf()
    print(f"Generated PDF: {p} ({p.stat().st_size:,} bytes)")
