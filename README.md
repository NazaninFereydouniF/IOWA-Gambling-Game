<div align="center">

# 🃏 Iowa Gambling Task (IGT)

### A Beautiful Desktop Implementation of the Classic Decision-Making Experiment 🧠💰

[![Python](https://img.shields.io/badge/Python-3.9%2B-blue?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/)
[![Tkinter](https://img.shields.io/badge/GUI-Tkinter-green?style=for-the-badge&logo=windowsterminal&logoColor=white)](#)
[![No Dependencies](https://img.shields.io/badge/Dependencies-Zero-orange?style=for-the-badge&logo=checkmarx&logoColor=white)](#)
[![Platform](https://img.shields.io/badge/Platform-Windows%20%7C%20macOS%20%7C%20Linux-lightgrey?style=for-the-badge&logo=windows&logoColor=white)](#)
[![License](https://img.shields.io/badge/License-MIT-purple?style=for-the-badge&logo=open-source-initiative&logoColor=white)](LICENSE)

*Can you learn which decks make you rich — and which ones ruin you?*

[✨ Features](#-features) • [🎮 Gameplay](#-gameplay) • [🚀 Quick Start](#-quick-start) • [📊 Data](#-data--research-output) • [🔬 Science](#-scientific-background)

</div>

---

## 🧠 About The Project

The **Iowa Gambling Task**, developed by Bechara et al., is one of the most famous paradigms in **neuropsychology, behavioral economics, and decision neuroscience**.

This repo provides a **reproducible, zero-dependency, casino-style desktop game** built with pure Python + Tkinter — perfect for teaching, lab demos, and behavioral research pilots.

> 💡 You start with **$2,000**. Every card wins. Sometimes it also punishes. Learn to maximize profit in **100 hidden trials**.

---

## ✨ Features

| Feature | Description |
|---------|-------------|
| 🎰 **Casino Felt UI** | Elegant green-felt table, gold accents, and card-back design |
| 🖱️ **Click-to-Draw** | Interactive canvas decks A, B, C, D with live counters |
| 🧪 **100-Trial Protocol** | Classic IGT: self-paced, switch freely, no trial counter shown |
| 📈 **Live Feedback** | Instant gain/loss display + running balance |
| ⏱️ **Response Times** | Millisecond-precision decision time logging |
| 💾 **Auto-Save Research Data** | Trial-level `CSV` + session `JSON` in `./igt_data/` |
| 📦 **Zero Install Pain** | Only Python 3.9+ needed — no pip packages! |
| ✅ **Self-Validating** | Built-in `validate_schedule()` checks payoff integrity |

---

## 🎮 Gameplay

1. Enter an anonymous **participant code**
2. Click **START** with $2,000 balance
3. Pick any deck on each turn — A, B, C or D
4. Observe: `You gained $100 and lost $250`
5. Adapt your strategy. Chase long-term profit, not short-term thrill!
6. Task auto-completes after 100 choices with final score dialog.

### 🂡 Deck Payoff Schedule — 10-Card Cycle Repeated

| Deck | Type | Win / Card | Losses in 10-draw cycle | Net / 10 draws |
|------|------|------------|-------------------------|----------------|
| **A** | 🔴 Disadvantageous, Frequent | $100 | 3:$150, 5:$300, 7:$200, 9:$250, 10:$350 | **-$250** |
| **B** | 🔵 Disadvantageous, Rare | $100 | 9:$1,250 | **-$250** |
| **C** | 🟢 Advantageous, Frequent | $50 | 3:$25, 5:$75, 7:$25, 9:$75, 10:$50 | **+$250** |
| **D** | 🟡 Advantageous, Rare | $50 | 10:$250 | **+$250** |

> Each deck has an independent counter. Choosing A advances only A's sequence.

---

## 🚀 Quick Start

```bash
# 1. Clone the repository
git clone https://github.com/NazaninFereydouniF/IOWA-Gambling-Game
cd iowa-gambling-task

# 2. Run — no installation needed!
python iowa_gambling_task_GUI.py
```

**Requirements:** `Python 3.9+` with Tkinter (included by default on Windows/macOS, `sudo apt install python3-tk` on Linux).

---

## 📊 Data & Research Output

Every session creates two files in `./igt_data/`:

```text
igt_data/
├── igt_P01_20241201_143022_a1b2c3d4.csv
└── igt_P01_20241201_143022_a1b2c3d4_session.json
```

**CSV columns include:** `trial, block_20, deck, reward, penalty, net_outcome, balance_before/after, response_time_ms, switched_deck, net_score_CplusD_minus_AplusB` and more.

**Key metric:**
```text
Net Choice Score = (C + D) - (A + B)
Positive score → healthy advantageous learning ✨
```

---

## 🔬 Scientific Background

Traditional IGT distinguishes **immediate high rewards (A/B)** from **long-term profitable choices (C/D)**. This code implements the widely-used **10-card payoff-cycle convention**, auditable via the saved JSON `deck_schedule`. It is ideal for education and piloting — validate fully before clinical use.

---

<div align="center">

### ⭐ If you find this useful, please give it a star!
**Built with ❤️ in Python for science, teaching & curiosity.**

</div>
