from __future__ import annotations

import csv
import json
import os
import time
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
import tkinter as tk
from tkinter import ttk, messagebox

APP_TITLE = "Iowa Gambling Task (IGT)"
N_TRIALS = 100
INITIAL_BALANCE = 2000
DATA_DIR = Path(__file__).resolve().parent / "igt_data"

#Published 10-card schedule commonly reproduced from the original IGT. Each value is the loss applied IN ADDITION to the guaranteed reward. The C-deck loss amounts follow the 50/50/50/50/50 values in the ten-draw table reproduced by Worthy, Pang & Byrne (2013), Table 1.
DECKS = {"A": {"reward": 100, "losses": {3: 150, 5: 300, 7: 200, 9: 250, 10: 350},
          "class": "disadvantageous", "loss_frequency": "frequent"},
          "B": {"reward": 100, "losses": {9: 1250},
          "class": "disadvantageous", "loss_frequency": "infrequent"},
          "C": {"reward": 50, "losses": {3: 50, 5: 50, 7: 50, 9: 50, 10: 50},
          "class": "advantageous", "loss_frequency": "frequent"},
          "D": {"reward": 50, "losses": {10: 250},
          "class": "advantageous", "loss_frequency": "infrequent"}}

CSV_FIELDS = ["session_id", "participant_id", "trial", "block_20", "learning_phase", "deck", "deck_draw_number", "reward", "penalty", "net_outcome", "balance_before", "balance_after", "cumulative_reward", "cumulative_penalty", "choice_timestamp_utc", "response_time_ms", "deck_A_count", "deck_B_count", "deck_C_count", "deck_D_count", "advantageous_count", "disadvantageous_count", "net_score_CplusD_minus_AplusB", "feedback_text"]

@dataclass
class TrialResult:
    deck: str
    draw_number: int
    reward: int
    penalty: int
    net: int

def outcome_for(deck: str, deck_draw_number: int) -> TrialResult:
    #Return the deterministic outcome for a deck's next draw (cycle 1..10).
    if deck not in DECKS:
        raise ValueError(f"Unknown deck: {deck}")
    position = ((deck_draw_number - 1) % 10) + 1
    reward = DECKS[deck]["reward"]
    penalty = DECKS[deck]["losses"].get(position, 0)
    return TrialResult(deck, deck_draw_number, reward, penalty, reward - penalty)

class IGTApp:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title(APP_TITLE)
        self.root.geometry("940x700")
        self.root.minsize(820, 620)
        self.session_id = str(uuid.uuid4())
        self.participant_id = ""
        self.trial = 0
        self.balance = INITIAL_BALANCE
        self.cum_reward = 0
        self.cum_penalty = 0
        self.deck_counts = {d: 0 for d in DECKS}
        self.rows: list[dict] = []
        self.choice_started = None
        self.finished = False
        self._build_setup()

    def _build_setup(self):
        self.setup = ttk.Frame(self.root, padding=24)
        self.setup.pack(fill="both", expand=True)
        ttk.Label(self.setup, text="IOWA GAMBLING TASK", font=("Arial", 22, "bold")).pack(pady=(15, 8))
        ttk.Label(self.setup, text=("You will see four decks of cards. Choose one card at a time from any deck.\n"
                                    "Every card wins some money. Sometimes a card also causes a loss.\n"
                                    "You may switch decks whenever you wish. Try to win as much as possible.\n"
                                    "The task ends after 100 choices; the number of choices is not shown during play."), justify="center", font=("Arial", 12)).pack(pady=18)
        ttk.Label(self.setup, text="Participant code (anonymous):").pack(pady=(12, 4))
        self.pid_var = tk.StringVar()
        ttk.Entry(self.setup, textvariable=self.pid_var, width=32, font=("Arial", 12)).pack()
        ttk.Label(self.setup, text="Starting balance: $2,000", font=("Arial", 11, "bold")).pack(pady=14)
        ttk.Button(self.setup, text="Start task", command=self.start, width=22).pack(pady=16)
        ttk.Label(self.setup, text="Please do not use external notes or calculators during the task.", foreground="#555555").pack(pady=8)

    def start(self):
        pid = self.pid_var.get().strip()
        if not pid:
            messagebox.showwarning("Participant code required", "Enter an anonymous participant code.")
            return
        self.participant_id = pid
        self.setup.destroy()
        self._build_game()
        self._begin_choice_timer()

    def _build_game(self):
        self.game = ttk.Frame(self.root, padding=18)
        self.game.pack(fill="both", expand=True)
        ttk.Label(self.game, text="Choose one card from any deck", font=("Arial", 18, "bold")).pack(pady=8)
        self.balance_label = ttk.Label(self.game, text=f"Current balance: ${self.balance:,}", font=("Arial", 16, "bold"))
        self.balance_label.pack(pady=8)
        self.progress = ttk.Label(self.game, text="", font=("Arial", 10), foreground="#555555")
        self.progress.pack(pady=2)
        deck_frame = ttk.Frame(self.game)
        deck_frame.pack(fill="x", expand=False, pady=25)
        self.deck_buttons = {}
        for deck in ("A", "B", "C", "D"):
            frame = ttk.Frame(deck_frame, padding=10, relief="ridge")
            frame.pack(side="left", expand=True, fill="both", padx=8)
            ttk.Label(frame, text=f"DECK {deck}", font=("Arial", 17, "bold")).pack(pady=18)
            ttk.Label(frame, text="Click to draw a card", font=("Arial", 10)).pack(pady=8)
            btn = ttk.Button(frame, text=f"Choose {deck}", command=lambda d=deck: self.choose(d))
            btn.pack(pady=15, ipadx=12, ipady=8)
            self.deck_buttons[deck] = btn
        self.feedback = tk.Text(self.game, height=7, wrap="word", font=("Arial", 12), state="disabled", relief="solid", borderwidth=1)
        self.feedback.pack(fill="x", pady=12)
        self.feedback.tag_configure("gain", foreground="#16733b", font=("Arial", 12, "bold"))
        self.feedback.tag_configure("loss", foreground="#b22222", font=("Arial", 12, "bold"))
        self.feedback.tag_configure("neutral", foreground="#222222")
        ttk.Label(self.game, text="Your task is to maximize your final balance.", font=("Arial", 10), foreground="#555555").pack(pady=4)

    def _begin_choice_timer(self):
        self.choice_started = time.perf_counter()

    def choose(self, deck: str):
        if self.finished:
            return
        response_ms = round((time.perf_counter() - self.choice_started) * 1000, 3)
        self.trial += 1
        self.deck_counts[deck] += 1
        result = outcome_for(deck, self.deck_counts[deck])
        before = self.balance
        self.balance += result.net
        self.cum_reward += result.reward
        self.cum_penalty += result.penalty
        timestamp = datetime.now(timezone.utc).isoformat(timespec="milliseconds")
        adv = self.deck_counts["C"] + self.deck_counts["D"]
        disadv = self.deck_counts["A"] + self.deck_counts["B"]
        net_score = adv - disadv
        if result.penalty:
            msg = f"You won ${result.reward:,} and lost ${result.penalty:,}. Net outcome: -${result.penalty-result.reward:,}."
            tag = "loss"
        else:
            msg = f"You won ${result.reward:,}. No loss on this card. Net outcome: +${result.reward:,}."
            tag = "gain"
        self._set_feedback(msg, tag)
        self.balance_label.config(text=f"Current balance: ${self.balance:,}")
        self.progress.config(text=f"Block {((self.trial-1)//20)+1} of 5")
        row = {"session_id": self.session_id, 
               "participant_id": self.participant_id,
               "trial": self.trial, 
               "block_20": ((self.trial-1)//20)+1,
               "learning_phase": "initial_learning_1_40" if self.trial <= 40 else "later_phase_41_100",
               "deck": deck, 
               "deck_draw_number": self.deck_counts[deck],
               "reward": result.reward, 
               "penalty": result.penalty, 
               "net_outcome": result.net,
               "balance_before": before, 
               "balance_after": self.balance,
               "cumulative_reward": self.cum_reward, 
               "cumulative_penalty": self.cum_penalty,
               "choice_timestamp_utc": timestamp, 
               "response_time_ms": response_ms,
               "deck_A_count": self.deck_counts["A"], 
               "deck_B_count": self.deck_counts["B"],
               "deck_C_count": self.deck_counts["C"], 
               "deck_D_count": self.deck_counts["D"],
               "advantageous_count": adv,
               "disadvantageous_count": disadv,
               "net_score_CplusD_minus_AplusB": net_score, 
               "feedback_text": msg}
        self.rows.append(row)
        if self.trial >= N_TRIALS:
            self.finish()
        else:
            self._begin_choice_timer()

    def _set_feedback(self, text: str, tag: str):
        self.feedback.config(state="normal")
        self.feedback.delete("1.0", "end")
        self.feedback.insert("end", text, tag)
        self.feedback.config(state="disabled")

    def finish(self):
        self.finished = True
        for btn in self.deck_buttons.values():
            btn.config(state="disabled")
        self._save_data()
        counts = self.deck_counts
        net_score = counts["C"] + counts["D"] - counts["A"] - counts["B"]
        summary = ("Task completed.\n\n"
                   f"Final balance: ${self.balance:,}\n"
                   f"Deck choices — A: {counts['A']}, B: {counts['B']}, C: {counts['C']}, D: {counts['D']}\n"
                   f"Net choice score (C+D)-(A+B): {net_score}\n\n"
                   f"Data saved in: {DATA_DIR}\n"
                   "Thank you for participating.")
        self._set_feedback(summary, "neutral")
        self.progress.config(text="Completed — 100 choices")

    def _save_data(self):
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        safe_pid = "".join(c for c in self.participant_id if c.isalnum() or c in "-_-")[:40] or "participant"
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        base = f"igt_{safe_pid}_{stamp}_{self.session_id[:8]}"
        csv_path = DATA_DIR / f"{base}.csv"
        json_path = DATA_DIR / f"{base}_session.json"
        with csv_path.open("w", newline="", encoding="utf-8-sig") as f:
            writer = csv.DictWriter(f, fieldnames=CSV_FIELDS)
            writer.writeheader()
            writer.writerows(self.rows)
        meta = {"session_id": self.session_id, 
                "participant_id": self.participant_id,
                "started_or_saved_at_utc": datetime.now(timezone.utc).isoformat(),
                "task": "Iowa Gambling Task", 
                "profile": "10_card_payoff_cycle",
                "n_trials": N_TRIALS, 
                "initial_balance": INITIAL_BALANCE,
                "final_balance": self.balance, 
                "deck_counts": self.deck_counts,
                "net_choice_score_CplusD_minus_AplusB": self.deck_counts["C"] + self.deck_counts["D"] - self.deck_counts["A"] - self.deck_counts["B"],
                "deck_schedule": DECKS,
                "important_note": "This is a repeated 10-card schedule implementation. Confirm exact intended version before research deployment."}
        json_path.write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
        self.saved_paths = (csv_path, json_path)

def run_self_tests():
    #Basic integrity checks for the programmed ten-card payoff cycle.
    expected = {"A": -250, "B": -250, "C": 250, "D": 250}
    for deck, net_expected in expected.items():
        total = sum(outcome_for(deck, i).net for i in range(1, 11))
        assert total == net_expected, (deck, total, net_expected)
    assert sum(1 for i in range(1, 11) if outcome_for("A", i).penalty) == 5
    assert sum(1 for i in range(1, 11) if outcome_for("B", i).penalty) == 1
    assert sum(1 for i in range(1, 11) if outcome_for("C", i).penalty) == 5
    assert sum(1 for i in range(1, 11) if outcome_for("D", i).penalty) == 1

if __name__ == "__main__":
    run_self_tests()
    root = tk.Tk()
    IGTApp(root)
    root.mainloop()
