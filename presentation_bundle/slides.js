/* ==========================================================================
   AQC_final OpenSlide Deck Controller & Interactive Classroom SWAP Demo
   ========================================================================== */

(function () {
  const slides = Array.from(document.querySelectorAll(".slide"));
  const progressBar = document.getElementById("progress-bar");
  const counterEl = document.getElementById("slide-counter");
  const prevBtn = document.getElementById("btn-prev");
  const nextBtn = document.getElementById("btn-next");
  const playPauseBtn = document.getElementById("btn-video-toggle");

  let currentSlide = 0;

  function getActiveVideo() {
    return slides[currentSlide].querySelector("video");
  }

  function updateSlideVideos() {
    slides.forEach((slide, idx) => {
      const vid = slide.querySelector("video");
      if (!vid) return;
      if (idx === currentSlide) {
        vid.currentTime = 0;
        vid.play().catch(() => {});
      } else {
        vid.pause();
      }
    });

    if (playPauseBtn) {
      const activeVid = getActiveVideo();
      playPauseBtn.style.display = activeVid ? "inline-block" : "none";
      playPauseBtn.textContent = "⏯ 暫停/播放動畫 (Space)";
    }
  }

  function renderSlideState() {
    slides.forEach((slide, idx) => {
      slide.classList.remove("active", "prev");
      if (idx === currentSlide) {
        slide.classList.add("active");
      } else if (idx < currentSlide) {
        slide.classList.add("prev");
      }
    });

    const pct = ((currentSlide + 1) / slides.length) * 100;
    progressBar.style.width = `${pct}%`;
    counterEl.textContent = `${currentSlide + 1} / ${slides.length}`;
    updateSlideVideos();
  }

  function nextStepOrSlide() {
    const hiddenSteps = slides[currentSlide].querySelectorAll(
      ".reveal-step:not(.visible)"
    );
    if (hiddenSteps.length > 0) {
      hiddenSteps[0].classList.add("visible");
      return;
    }
    if (currentSlide < slides.length - 1) {
      currentSlide += 1;
      renderSlideState();
    }
  }

  function prevStepOrSlide() {
    const visibleSteps = slides[currentSlide].querySelectorAll(
      ".reveal-step.visible"
    );
    if (visibleSteps.length > 0) {
      visibleSteps[visibleSteps.length - 1].classList.remove("visible");
      return;
    }
    if (currentSlide > 0) {
      currentSlide -= 1;
      renderSlideState();
    }
  }

  function toggleActiveVideo() {
    const vid = getActiveVideo();
    if (!vid) return;
    if (vid.paused) {
      vid.play().catch(() => {});
    } else {
      vid.pause();
    }
  }

  // Click video directly to pause/play (convenient during live Q&A)
  document.querySelectorAll("video").forEach((vid) => {
    vid.addEventListener("click", (e) => {
      e.preventDefault();
      if (vid.paused) {
        vid.play().catch(() => {});
      } else {
        vid.pause();
      }
    });
  });

  // Keyboard shortcuts
  document.addEventListener("keydown", (e) => {
    if (e.key === "ArrowRight" || e.key === "PageDown") {
      e.preventDefault();
      nextStepOrSlide();
    } else if (e.key === "ArrowLeft" || e.key === "PageUp") {
      e.preventDefault();
      prevStepOrSlide();
    } else if (e.code === "Space") {
      const vid = getActiveVideo();
      if (vid) {
        e.preventDefault();
        toggleActiveVideo();
      } else {
        e.preventDefault();
        nextStepOrSlide();
      }
    } else if (e.key === "Home") {
      currentSlide = 0;
      renderSlideState();
    } else if (e.key === "End") {
      currentSlide = slides.length - 1;
      renderSlideState();
    }
  });

  if (prevBtn) prevBtn.addEventListener("click", prevStepOrSlide);
  if (nextBtn) nextBtn.addEventListener("click", nextStepOrSlide);
  if (playPauseBtn) playPauseBtn.addEventListener("click", toggleActiveVideo);

  // =========================================================================
  // Slide 3 Interactive Classroom SWAP Stepper (SVG Animation)
  // =========================================================================
  const swapStates = [
    {
      title: "狀態 0：初始座位（遠距離 CNOT 觸發紅框警告！）",
      desc: "q0（小明）想和 q3（小華）講悄悄話（CNOT），但中間隔著 q1、q2，硬體直接亮紅燈禁止！",
      seats: ["q0", "q1", "q2", "q3"],
      alert: "BLOCKED! CNOT(q0, q3) 距離 = 3 格，無法直接執行",
      alertColor: "#fc6255",
      highlightEdge: -1,
      blockedArc: true,
      swaps: 0,
      cnots: 0,
      fidelity: 98,
    },
    {
      title: "狀態 1：第 1 次換座位 — SWAP(q0, q1)",
      desc: "q0 與鄰座 q1 交換座位，往 q3 靠近一步。代價：1 個 SWAP = 3 個 CNOT 閘！",
      seats: ["q1", "q0", "q2", "q3"],
      alert: "已插入 SWAP #1 → 額外 +3 CNOT，錯誤率開始上升",
      alertColor: "#f0ac5f",
      highlightEdge: 0,
      blockedArc: false,
      swaps: 1,
      cnots: 3,
      fidelity: 91,
    },
    {
      title: "狀態 2：第 2 次換座位 — SWAP(q0, q2)",
      desc: "q0 再與 q2 交換座位！現在 q0 終於坐到 q3 旁邊了，但已經多花了 6 個 CNOT。",
      seats: ["q1", "q2", "q0", "q3"],
      alert: "已插入 SWAP #2 → 累計 +6 CNOT，準確率繼續下降",
      alertColor: "#f0ac5f",
      highlightEdge: 1,
      blockedArc: false,
      swaps: 2,
      cnots: 6,
      fidelity: 84,
    },
    {
      title: "狀態 3：相鄰成功！執行 CNOT(q0, q3)",
      desc: "兩人終於相鄰，成功講完悄悄話！但也多付出了 2 次 SWAP（6 個 CNOT）與 16% 的保真度折損。",
      seats: ["q1", "q2", "q0", "q3"],
      alert: "CNOT(q0, q3) 執行成功！（共 7 個雙位元閘）",
      alertColor: "#83c167",
      highlightEdge: 2,
      blockedArc: false,
      swaps: 2,
      cnots: 7,
      fidelity: 82,
    },
  ];

  function applySwapDemoStep(stepIdx) {
    const st = swapStates[stepIdx];
    if (!st) return;

    document.querySelectorAll(".swap-step-btn").forEach((b, i) => {
      b.classList.toggle("active", i === stepIdx);
    });

    const titleEl = document.getElementById("demo-step-title");
    const descEl = document.getElementById("demo-step-desc");
    const alertEl = document.getElementById("demo-svg-alert");
    const blockedArc = document.getElementById("demo-blocked-arc");
    const cnotEl = document.getElementById("demo-cnot-count");
    const swapEl = document.getElementById("demo-swap-count");
    const fidText = document.getElementById("demo-fid-text");
    const fidBar = document.getElementById("demo-fid-bar");

    if (titleEl) titleEl.textContent = st.title;
    if (descEl) descEl.textContent = st.desc;
    if (alertEl) {
      alertEl.textContent = st.alert;
      alertEl.setAttribute("fill", st.alertColor);
    }
    if (blockedArc) {
      blockedArc.style.opacity = st.blockedArc ? "1" : "0";
    }

    st.seats.forEach((label, i) => {
      const txt = document.getElementById(`seat-label-${i}`);
      const circle = document.getElementById(`seat-circle-${i}`);
      if (txt) txt.textContent = label;
      if (circle) {
        const isTarget = label === "q0" || label === "q3";
        circle.setAttribute(
          "stroke",
          stepIdx === 3 && isTarget
            ? "#83c167"
            : isTarget
            ? "#58c4dd"
            : "#64748b"
        );
      }
    });

    for (let e = 0; e < 3; e++) {
      const edge = document.getElementById(`demo-edge-${e}`);
      if (!edge) continue;
      if (e === st.highlightEdge) {
        edge.setAttribute("stroke", stepIdx === 3 ? "#83c167" : "#f0ac5f");
        edge.setAttribute("stroke-width", "8");
      } else {
        edge.setAttribute("stroke", "#475569");
        edge.setAttribute("stroke-width", "5");
      }
    }

    if (swapEl) swapEl.textContent = `${st.swaps} 次`;
    if (cnotEl) cnotEl.textContent = `${st.cnots} 個`;
    if (fidText) fidText.textContent = `${st.fidelity}%`;
    if (fidBar) {
      fidBar.style.width = `${st.fidelity}%`;
      fidBar.style.background =
        st.fidelity >= 90
          ? "#83c167"
          : st.fidelity >= 84
          ? "#f0ac5f"
          : "#fc6255";
    }
  }

  document.querySelectorAll(".swap-step-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      applySwapDemoStep(Number(btn.dataset.step));
    });
  });

  // Init
  applySwapDemoStep(0);
  renderSlideState();
})();
