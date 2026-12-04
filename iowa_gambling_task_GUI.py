from __future__ import annotations

import csv
import json
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
import tkinter as tk
from tkinter import ttk, messagebox

APP_TITLE = "Iowa Gambling Task"
N_TRIALS = 100
INITIAL_BALANCE = 2000
DATA_DIR = Path(__file__).resolve().parent / "igt_data"

#10-draw schedule consistent with the traditional deck-level payoff structure. C losses use the original varied magnitudes (25, 75, 25, 75, 50), not five $50 losses.
DECKS = {"A": {"reward": 100, "losses": {3: 150, 5: 300, 7: 200, 9: 250, 10: 350},
          "kind": "disadvantageous", "frequency": "frequent"},
          "B": {"reward": 100, "losses": {9: 1250},
          "kind": "disadvantageous", "frequency": "infrequent"},
          "C": {"reward": 50, "losses": {3: 25, 5: 75, 7: 25, 9: 75, 10: 50},
          "kind": "advantageous", "frequency": "frequent"},
          "D": {"reward": 50, "losses": {10: 250},
          "kind": "advantageous", "frequency": "infrequent"}}
COLORS = {"felt": "#0B493C", "felt_dark": "#07382F", "gold": "#D8B66A", "cream": "#F5F0E4", "ink": "#17211D", "muted": "#B9C9C1", "red": "#A83232", "green": "#1C7A54", "panel": "#104F42", "blue": "#244F78", "purple": "#5C477A"}
DECK_ACCENTS = {"A": "#B84B42", "B": "#315F91", "C": "#287B60", "D": "#8A6A32"}

CSV_FIELDS = ["session_id", "participant_id", "trial", "block_20", "phase_40_60", "deck", "deck_draw_number", "deck_cycle_position", "reward", "penalty", "net_outcome", "balance_before", "balance_after", "cumulative_reward", "cumulative_penalty", "choice_timestamp_utc", "response_time_ms", "previous_deck", "switched_deck", "previous_net_outcome", "deck_A_count", "deck_B_count", "deck_C_count", "deck_D_count", "advantageous_count", "disadvantageous_count", "net_score_CplusD_minus_AplusB", "feedback"]

def outcome_for(deck: str, deck_draw_number: int) -> dict:
    #Return the deterministic outcome for this deck's next draw.
    if deck not in DECKS:
        raise ValueError(f"Unknown deck: {deck}")
    position = ((deck_draw_number - 1) % 10) + 1
    reward = DECKS[deck]["reward"]
    penalty = DECKS[deck]["losses"].get(position, 0)
    return {"deck": deck, "draw_number": deck_draw_number, "position": position, "reward": reward, "penalty": penalty, "net": reward - penalty}

def validate_schedule():
    expected = {"A": -250, "B": -250, "C": 250, "D": 250}
    for deck, net in expected.items():
        total = sum(outcome_for(deck, i)["net"] for i in range(1, 11))
        assert total == net, (deck, total, net)
    assert [outcome_for("C", i)["penalty"] for i in range(1, 11)] == [0, 0, 25, 0, 75, 0, 25, 0, 75, 50]

class IowaGamblingGUI:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title(APP_TITLE)
        self.root.geometry("1120x790")
        self.root.minsize(980, 700)
        self.root.configure(bg=COLORS["felt_dark"])
        self.session_id = str(uuid.uuid4())
        self.started_at = None
        self.choice_started = None
        self.participant_id = ""
        self.trial = 0
        self.balance = INITIAL_BALANCE
        self.cumulative_reward = 0
        self.cumulative_penalty = 0
        self.deck_counts = {d: 0 for d in DECKS}
        self.rows = []
        self.previous_deck = ""
        self.previous_net = None
        self.finished = False
        self.card_regions = {}
        self._show_intro()

    def _clear(self):
        for widget in self.root.winfo_children():
            widget.destroy()

    def _show_intro(self):
        self._clear()
        outer = tk.Frame(self.root, bg=COLORS["felt_dark"], padx=40, pady=28)
        outer.pack(fill="both", expand=True)
        tk.Label(outer, text="IOWA", font=("Georgia", 36, "bold"), fg=COLORS["gold"], bg=COLORS["felt_dark"]).pack(pady=(25, 0))
        tk.Label(outer, text="GAMBLING TASK", font=("Georgia", 20, "bold"), fg=COLORS["cream"], bg=COLORS["felt_dark"]).pack(pady=(0, 20))
        panel = tk.Frame(outer, bg=COLORS["cream"], padx=34, pady=28, highlightthickness=2, highlightbackground=COLORS["gold"])
        panel.pack(fill="x", padx=90)
        instructions = ("In this task, you will choose cards from four different decks.\n\n"
                        "Each card will earn you money. Some cards may also cause you to lose money.\n"
                        "You may choose from any deck on each turn and may change decks whenever you wish.\n\n"
                        "Your goal is to make as much money as possible and avoid losing money.\n"
                        "After each choice, the amount won and any amount lost will be shown.\n\n"
                        "You begin with $2,000. The task will end automatically.")
        tk.Label(panel, text=instructions, justify="left", anchor="w", font=("Arial", 13), fg=COLORS["ink"], bg=COLORS["cream"], wraplength=800, lineSpacing=6).pack(fill="x", pady=(0, 22))
        tk.Label(panel, text="Anonymous participant code", font=("Arial", 11, "bold"), fg=COLORS["ink"], bg=COLORS["cream"]).pack(anchor="w")
        self.pid_entry = tk.Entry(panel, font=("Arial", 13), width=34, relief="solid", bd=1)
        self.pid_entry.pack(anchor="w", pady=(7, 18), ipady=5)
        self.pid_entry.focus_set()
        self.start_button = tk.Button(panel, text="START", command=self.start_task, font=("Arial", 12, "bold"), bg=COLORS["felt"], fg="white", activebackground=COLORS["felt_dark"], activeforeground="white", relief="flat", padx=36, pady=12, cursor="hand2")
        self.start_button.pack(anchor="w")
        tk.Label(outer, text="Please make each choice independently.", font=("Arial", 10), fg=COLORS["muted"], bg=COLORS["felt_dark"]).pack(pady=18)

    def start_task(self):
        pid = self.pid_entry.get().strip()
        if not pid:
            messagebox.showwarning("Participant code", "Please enter an anonymous participant code.")
            return
        self.participant_id = pid
        self.started_at = datetime.now(timezone.utc).isoformat(timespec="milliseconds")
        self._show_game()
        self._start_response_clock()

    def _show_game(self):
        self._clear()
        self.root.configure(bg=COLORS["felt"])
        header = tk.Frame(self.root, bg=COLORS["felt_dark"], padx=24, pady=14)
        header.pack(fill="x")
        tk.Label(header, text="IOWA GAMBLING TASK", font=("Georgia", 20, "bold"), fg=COLORS["gold"], bg=COLORS["felt_dark"]).pack(side="left")
        tk.Label(header, text="Choose one card", font=("Arial", 12), fg=COLORS["cream"], bg=COLORS["felt_dark"]).pack(side="right")

        info = tk.Frame(self.root, bg=COLORS["felt"], padx=28, pady=16)
        info.pack(fill="x")
        self.balance_label = tk.Label(info, text=f"YOUR BALANCE   ${self.balance:,}", font=("Arial", 20, "bold"), fg=COLORS["cream"], bg=COLORS["felt"], padx=15, pady=8)
        self.balance_label.pack(side="left")
        self.total_label = tk.Label(info, text="Make as much money as you can", font=("Arial", 11), fg=COLORS["muted"], bg=COLORS["felt"])
        self.total_label.pack(side="right", padx=12)

        self.canvas = tk.Canvas(self.root, bg=COLORS["felt"], highlightthickness=0)
        self.canvas.pack(fill="both", expand=True, padx=26, pady=(0, 8))
        self.canvas.bind("<Configure>", lambda _e: self._draw_decks())
        self.canvas.bind("<Button-1>", self._on_canvas_click)
        self._draw_decks()

        self.feedback_panel = tk.Frame(self.root, bg=COLORS["cream"], padx=20, pady=12, highlightthickness=1, highlightbackground=COLORS["gold"])
        self.feedback_panel.pack(fill="x", padx=30, pady=(0, 18))
        self.feedback_title = tk.Label(self.feedback_panel, text="Your last card result will appear here.", font=("Arial", 13, "bold"), fg=COLORS["ink"], bg=COLORS["cream"], anchor="w")
        self.feedback_title.pack(fill="x")
        self.feedback_detail = tk.Label(self.feedback_panel, text="Select a deck to turn over its next card.", font=("Arial", 11), fg="#46534D", bg=COLORS["cream"], anchor="w")
        self.feedback_detail.pack(fill="x", pady=(4, 0))

        footer = tk.Frame(self.root, bg=COLORS["felt_dark"], padx=20, pady=8)
        footer.pack(fill="x", side="bottom")
        tk.Label(footer, text="A     B     C     D  ·  Select any deck on each turn", font=("Arial", 10), fg=COLORS["muted"], bg=COLORS["felt_dark"]).pack()

    def _draw_decks(self):
        if not hasattr(self, "canvas") or not self.canvas.winfo_exists():
            return
        c = self.canvas
        c.delete("all")
        width = max(c.winfo_width(), 900)
        height = max(c.winfo_height(), 380)
        margin = 28
        gap = 24
        card_w = (width - 2 * margin - 3 * gap) / 4
        card_h = min(300, height - 50)
        top = max(25, (height - card_h) / 2 - 5)
        self.card_regions.clear()

        for idx, deck in enumerate(("A", "B", "C", "D")):
            x0 = margin + idx * (card_w + gap)
            x1 = x0 + card_w
            accent = DECK_ACCENTS[deck]
            #subtle shadow and stacked card edges
            for offset in (10, 6, 3):
                c.create_rectangle(x0 + offset, top + offset, x1 + offset, top + card_h + offset, fill="#062D26", outline="#062D26", width=1)
            c.create_rectangle(x0, top, x1, top + card_h, fill=COLORS["cream"], outline=COLORS["gold"], width=3)
            c.create_rectangle(x0 + 10, top + 10, x1 - 10, top + card_h - 10, fill=accent, outline=COLORS["gold"], width=2)
            #patterned card back
            for inset in range(22, int(min(card_w, card_h) / 2), 14):
                c.create_rectangle(x0 + inset, top + inset, x1 - inset, top + card_h - inset, outline="#E9D7AA", width=1)
            cx = (x0 + x1) / 2
            cy = top + card_h * 0.43
            c.create_oval(cx - 43, cy - 43, cx + 43, cy + 43, fill=COLORS["cream"], outline=COLORS["gold"], width=3)
            c.create_text(cx, cy - 3, text=deck, font=("Georgia", 42, "bold"), fill=accent)
            c.create_text(cx, top + card_h * 0.72, text=f"DECK {deck}", font=("Georgia", 17, "bold"), fill=COLORS["cream"])
            c.create_text(cx, top + card_h * 0.82, text="CLICK TO DRAW", font=("Arial", 9, "bold"), fill="#F2E6C7")
            c.create_text(cx, top + card_h + 27, text=f"Cards selected: {self.deck_counts[deck]}", font=("Arial", 10), fill=COLORS["cream"])
            self.card_regions[deck] = (x0, top, x1, top + card_h + 36)

    def _on_canvas_click(self, event):
        if self.finished:
            return
        for deck, (x0, y0, x1, y1) in self.card_regions.items():
            if x0 <= event.x <= x1 and y0 <= event.y <= y1:
                self.choose(deck)
                return

    def _start_response_clock(self):
        self.choice_started = time.perf_counter()

    def choose(self, deck: str):
        if self.finished or deck not in DECKS:
            return
        response_ms = round((time.perf_counter() - self.choice_started) * 1000, 3)
        self.trial += 1
        self.deck_counts[deck] += 1
        result = outcome_for(deck, self.deck_counts[deck])
        before = self.balance
        self.balance += result["net"]
        self.cumulative_reward += result["reward"]
        self.cumulative_penalty += result["penalty"]
        timestamp = datetime.now(timezone.utc).isoformat(timespec="milliseconds")
        adv = self.deck_counts["C"] + self.deck_counts["D"]
        disadv = self.deck_counts["A"] + self.deck_counts["B"]
        net_score = adv - disadv

        if result["penalty"]:
            msg = (f"You gained ${result['reward']:,} and lost "
                   f"${result['penalty']:,}.")
            detail = f"Net result: {result['net']:+,} dollars."
            color = COLORS["red"]
        else:
            msg = f"You gained ${result['reward']:,}. No penalty on this card."
            detail = f"Net result: +${result['net']:,}."
            color = COLORS["green"]

        self.feedback_title.config(text=msg, fg=color)
        self.feedback_detail.config(text=detail)
        self.balance_label.config(text=f"YOUR BALANCE   ${self.balance:,}")
        self._draw_decks()

        row = {"session_id": self.session_id, 
               "participant_id": self.participant_id,
               "trial": self.trial, 
               "block_20": ((self.trial - 1) // 20) + 1,
               "phase_40_60": "first_40" if self.trial <= 40 else "last_60",
               "deck": deck, 
               "deck_draw_number": self.deck_counts[deck],
               "deck_cycle_position": result["position"],
               "reward": result["reward"], 
               "penalty": result["penalty"],
               "net_outcome": result["net"], 
               "balance_before": before,
               "balance_after": self.balance, 
               "cumulative_reward": self.cumulative_reward,
               "cumulative_penalty": self.cumulative_penalty,
               "choice_timestamp_utc": timestamp, 
               "response_time_ms": response_ms,
               "previous_deck": self.previous_deck,
               "switched_deck": int(bool(self.previous_deck and self.previous_deck != deck)),
               "previous_net_outcome": self.previous_net,
               "deck_A_count": self.deck_counts["A"], 
               "deck_B_count": self.deck_counts["B"],
               "deck_C_count": self.deck_counts["C"], 
               "deck_D_count": self.deck_counts["D"],
               "advantageous_count": adv, 
               "disadvantageous_count": disadv,
               "net_score_CplusD_minus_AplusB": net_score,
               "feedback": msg + " " + detail}
        self.rows.append(row)
        self.previous_deck = deck
        self.previous_net = result["net"]

        if self.trial >= N_TRIALS:
            self.finish()
        else:
            self._start_response_clock()

    def finish(self):
        self.finished = True
        self._save_data()
        self.canvas.unbind("<Button-1>")
        self.feedback_title.config(text="Task completed. Thank you for participating.", fg=COLORS["green"])
        counts = self.deck_counts
        net_score = counts["C"] + counts["D"] - counts["A"] - counts["B"]
        self.feedback_detail.config(text=(f"Final balance: ${self.balance:,}   |   "
                                          f"A: {counts['A']}  B: {counts['B']}  "
                                          f"C: {counts['C']}  D: {counts['D']}   |   "
                                          f"Net choice score: {net_score}   |   "
                                          f"Data saved in: {DATA_DIR}"))
        self.total_label.config(text="Completed")
        messagebox.showinfo("Task completed",
                            f"Final balance: ${self.balance:,}\n"
                            f"Net choice score (C+D)-(A+B): {net_score}\n\n"
                            f"Data saved to:\n{DATA_DIR}")

    def _save_data(self):
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        safe_pid = "".join(ch for ch in self.participant_id
                           if ch.isalnum() or ch in "-_")[:40] or "participant"
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        stem = f"igt_{safe_pid}_{stamp}_{self.session_id[:8]}"
        csv_path = DATA_DIR / f"{stem}.csv"
        json_path = DATA_DIR / f"{stem}_session.json"
        with csv_path.open("w", newline="", encoding="utf-8-sig") as f:
            writer = csv.DictWriter(f, fieldnames=CSV_FIELDS)
            writer.writeheader()
            writer.writerows(self.rows)
        meta = {"session_id": self.session_id,
                "participant_id": self.participant_id,
                "task": "Iowa Gambling Task",
                "protocol": "traditional_igt_100_trial",
                "implementation_schedule": "10_card_cycle_repeated_per_deck",
                "started_at_utc": self.started_at,
                "completed_at_utc": datetime.now(timezone.utc).isoformat(timespec="milliseconds"),
                "n_trials": N_TRIALS,
                "initial_balance": INITIAL_BALANCE,
                "final_balance": self.balance,
                "deck_counts": self.deck_counts,
                "net_choice_score_CplusD_minus_AplusB":
                self.deck_counts["C"] + self.deck_counts["D"] -
                self.deck_counts["A"] - self.deck_counts["B"],
                "deck_schedule": DECKS,
                "research_note": ("Traditional IGT payoff magnitudes and deck-level expected outcomes are used. "
                                  "The per-deck 10-card sequence is repeated to permit 100 selections from any "
                                  "deck; this is a commonly used implementation convention, not a verbatim "
                                  "reconstruction of the full original 40-card schedule.")}
        json_path.write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
        self.saved_paths = (csv_path, json_path)

if __name__ == "__main__":
    validate_schedule()
    root = tk.Tk()
    app = IowaGamblingGUI(root)
    root.mainloop()
