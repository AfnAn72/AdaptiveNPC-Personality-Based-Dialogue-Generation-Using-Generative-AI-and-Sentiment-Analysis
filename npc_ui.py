import queue
import threading
import tkinter as tk
from pathlib import Path
from tkinter import ttk

from npc_dialogue import (
    LocalKnowledgeBase,
    NPC_CHARACTERS,
    filter_dialogue,
    generate_npc_dialogue,
    speak_dialogue,
)


class NPCChatWindow:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self._knowledge_base = LocalKnowledgeBase(
            Path(__file__).resolve().with_name("npc_knowledge.json")
        )
        self._character_id = "shopkeeper"
        self._character_choice = tk.StringVar(
            value=NPC_CHARACTERS[self._character_id].title
        )
        self._character_header = tk.StringVar(
            value=self._current_character_header()
        )
        self.root.title("The Wayfarer's Rest - NPC Dialogue")
        self.root.geometry("1040x820")
        self.root.minsize(780, 650)
        self.root.configure(bg="#0b100e")

        self._speech_queue: queue.Queue[tuple[str, str] | None] = queue.Queue()
        self._speech_errors: queue.Queue[str] = queue.Queue()
        self._speech_state: queue.Queue[bool] = queue.Queue()
        self._voice_enabled = tk.BooleanVar(value=True)
        self._is_talking = False
        self._animation_phase = 0
        self._scene_phase = 0
        self._scene_line = tk.StringVar(
            value=NPC_CHARACTERS[self._character_id].greeting
        )
        self._status = tk.StringVar(
            value="Choose an NPC and ask about the village, quests, or anything else."
        )

        self._build_widgets()
        self._speech_thread = threading.Thread(
            target=self._speech_worker,
            name="npc-speech",
            daemon=True,
        )
        self._speech_thread.start()
        self.root.protocol("WM_DELETE_WINDOW", self._close)

        greeting = NPC_CHARACTERS[self._character_id].greeting
        self._append_message(self._current_character_name(), greeting, "npc")
        self._queue_speech(greeting, self._character_id)
        self.root.after(200, self._show_speech_errors)
        self.root.after(200, self._show_speech_state)
        self.root.after(120, self._animate_portrait)
        self.root.after(500, self._animate_scene)

    def _current_character_name(self) -> str:
        return NPC_CHARACTERS[self._character_id].name

    def _current_character_header(self) -> str:
        character = NPC_CHARACTERS[self._character_id]
        return f"{character.name}, {character.title}"

    def _build_widgets(self) -> None:
        content = tk.Frame(self.root, bg="#0b100e", padx=24, pady=18)
        content.grid(row=0, column=0, sticky="nsew")
        content.columnconfigure(0, weight=1)
        content.rowconfigure(3, weight=1)
        self.root.columnconfigure(0, weight=1)
        self.root.rowconfigure(0, weight=1)

        header = tk.Frame(
            content,
            bg="#17211c",
            padx=18,
            pady=12,
            highlightbackground="#3b5142",
            highlightthickness=1,
        )
        header.grid(row=0, column=0, sticky="ew", pady=(0, 12))
        header.columnconfigure(1, weight=1)

        portrait = tk.Canvas(
            header,
            width=72,
            height=72,
            bg="#17211c",
            highlightthickness=0,
        )
        portrait.grid(row=0, column=0, rowspan=2, padx=(0, 14))
        self._portrait = portrait
        self._draw_character_portrait()

        tk.Label(
            header,
            text="THE WAYFARER'S REST",
            bg="#17211c",
            fg="#d7b66f",
            font=("Segoe UI", 9, "bold"),
        ).grid(row=0, column=1, sticky="sw")
        tk.Label(
            header,
            textvariable=self._character_header,
            bg="#17211c",
            fg="#f0eadc",
            font=("Segoe UI", 17, "bold"),
        ).grid(row=1, column=1, sticky="nw")
        tk.Label(
            header,
            text="NORTHERN WAYSTATION  |  SAFE ZONE",
            bg="#17211c",
            fg="#8fa18e",
            font=("Segoe UI", 8, "bold"),
        ).grid(row=0, column=2, rowspan=2, padx=(12, 0), sticky="e")
        tk.Label(
            header,
            text="TALK TO",
            bg="#17211c",
            fg="#8fa18e",
            font=("Segoe UI", 8, "bold"),
        ).grid(row=2, column=1, sticky="w", pady=(10, 0))
        character_selector = ttk.Combobox(
            header,
            textvariable=self._character_choice,
            values=tuple(character.title for character in NPC_CHARACTERS.values()),
            state="readonly",
            width=24,
        )
        character_selector.grid(row=2, column=2, sticky="e", pady=(10, 0))
        character_selector.bind("<<ComboboxSelected>>", self._on_character_selected)

        self._scene = tk.Canvas(
            content,
            height=174,
            bg="#15211e",
            highlightbackground="#3b5142",
            highlightthickness=1,
            borderwidth=0,
        )
        self._scene.grid(row=1, column=0, sticky="ew", pady=(0, 13))
        self._scene.bind("<Configure>", self._on_scene_resize)
        self._draw_scene()

        log_header = tk.Frame(content, bg="#0b100e")
        log_header.grid(row=2, column=0, sticky="ew", pady=(0, 7))
        tk.Label(
            log_header,
            text="YOUR CONVERSATION",
            bg="#0b100e",
            fg="#d7b66f",
            font=("Segoe UI", 9, "bold"),
        ).pack(side="left")
        tk.Label(
            log_header,
            text="A quiet corner of the northern road",
            bg="#0b100e",
            fg="#718071",
            font=("Segoe UI", 9),
        ).pack(side="right")

        history_frame = tk.Frame(
            content,
            bg="#101713",
            highlightbackground="#3b5142",
            highlightthickness=1,
        )
        history_frame.grid(row=3, column=0, sticky="nsew")
        history_frame.columnconfigure(0, weight=1)
        history_frame.rowconfigure(0, weight=1)
        self._history = tk.Text(
            history_frame,
            wrap="word",
            state="disabled",
            padx=20,
            pady=14,
            font=("Segoe UI", 11),
            bg="#101713",
            fg="#dedbce",
            insertbackground="#d7b66f",
            selectbackground="#46594a",
            highlightthickness=0,
            borderwidth=0,
        )
        self._history.grid(row=0, column=0, sticky="nsew")
        scrollbar = tk.Scrollbar(
            history_frame,
            orient="vertical",
            command=self._history.yview,
            bg="#263229",
            troughcolor="#101713",
            activebackground="#52664f",
            borderwidth=0,
            highlightthickness=0,
        )
        scrollbar.grid(row=0, column=1, sticky="ns")
        self._history.configure(yscrollcommand=scrollbar.set)
        self._history.tag_configure(
            "player_label",
            foreground="#91bdf0",
            font=("Segoe UI", 9, "bold"),
            spacing1=8,
        )
        self._history.tag_configure(
            "npc_label",
            foreground="#d7b66f",
            font=("Segoe UI", 9, "bold"),
            spacing1=8,
        )
        self._history.tag_configure(
            "player_message",
            foreground="#dce5f4",
            lmargin1=12,
            rmargin=24,
            spacing3=4,
        )
        self._history.tag_configure(
            "npc_message",
            foreground="#e4dfd1",
            lmargin1=12,
            rmargin=24,
            spacing3=4,
        )

        prompt_bar = tk.Frame(content, bg="#0b100e")
        prompt_bar.grid(row=4, column=0, sticky="ew", pady=(10, 0))
        tk.Label(
            prompt_bar,
            text="QUICK QUESTIONS",
            bg="#0b100e",
            fg="#7f907f",
            font=("Segoe UI", 8, "bold"),
        ).pack(side="left", padx=(0, 10))
        for prompt in (
            "Tell me about a quest",
            "Where is the market?",
            "Tell me a story",
        ):
            tk.Button(
                prompt_bar,
                text=prompt,
                command=lambda value=prompt: self._send_prompt(value),
                bg="#17211c",
                fg="#d7dece",
                activebackground="#263a2d",
                activeforeground="#f0eadc",
                font=("Segoe UI", 8),
                relief="flat",
                borderwidth=0,
                padx=10,
                pady=5,
                cursor="hand2",
            ).pack(side="left", padx=(0, 7))

        controls = tk.Frame(content, bg="#0b100e")
        controls.grid(row=5, column=0, sticky="ew", pady=(9, 0))
        controls.columnconfigure(0, weight=1)

        self._message = tk.Entry(
            controls,
            font=("Segoe UI", 11),
            bg="#17211c",
            fg="#f0eadc",
            insertbackground="#d7b66f",
            relief="flat",
            highlightbackground="#3b5142",
            highlightcolor="#c49a52",
            highlightthickness=1,
            borderwidth=0,
        )
        self._message.grid(row=0, column=0, sticky="ew", padx=(0, 10), ipady=11, ipadx=12)
        self._message.bind("<Return>", self._on_enter)

        send_button = tk.Button(
            controls,
            text="SEND",
            command=self._send_message,
            bg="#c49a52",
            fg="#1b1b15",
            activebackground="#dfbd78",
            activeforeground="#1b1b15",
            font=("Segoe UI", 9, "bold"),
            relief="flat",
            borderwidth=0,
            padx=25,
            pady=11,
            cursor="hand2",
        )
        send_button.grid(row=0, column=1)

        voice_toggle = tk.Checkbutton(
            controls,
            text="Voice replies",
            variable=self._voice_enabled,
            bg="#0b100e",
            fg="#aab5a5",
            activebackground="#0b100e",
            activeforeground="#e4dfd1",
            selectcolor="#17211c",
            font=("Segoe UI", 9),
            relief="flat",
            borderwidth=0,
        )
        voice_toggle.grid(row=1, column=0, columnspan=2, sticky="w", pady=(8, 0))

        footer = tk.Frame(content, bg="#0b100e")
        footer.grid(row=6, column=0, sticky="ew", pady=(8, 0))
        footer.columnconfigure(0, weight=1)
        tk.Label(
            footer,
            textvariable=self._status,
            bg="#0b100e",
            fg="#8fa18e",
            font=("Segoe UI", 9),
            anchor="w",
        ).grid(row=0, column=0, sticky="ew")
        tk.Label(
            footer,
            text="ENTER TO SEND  ·  EXIT TO CLOSE",
            bg="#0b100e",
            fg="#657364",
            font=("Segoe UI", 8, "bold"),
        ).grid(row=0, column=1, sticky="e")
        self._message.focus_set()

    def _append_message(self, speaker: str, message: str, role: str) -> None:
        if role == "npc":
            self._scene_line.set(message)
            self._draw_scene()
        self._history.configure(state="normal")
        self._history.insert(tk.END, f"{speaker}\n", f"{role}_label")
        self._history.insert(tk.END, f"{message}\n\n", f"{role}_message")
        self._history.configure(state="disabled")
        self._history.see(tk.END)

    def _on_scene_resize(self, _event: tk.Event) -> None:
        self._draw_scene()

    def _draw_scene(self) -> None:
        if not hasattr(self, "_scene"):
            return
        canvas = self._scene
        width = max(canvas.winfo_width(), 780)
        height = max(canvas.winfo_height(), 150)
        ground = int(height * 0.72)
        canvas.delete("all")
        canvas.create_rectangle(0, 0, width, height, fill="#192a2b", outline="")

        moon_x, moon_y = int(width * 0.83), int(height * 0.23)
        canvas.create_oval(
            moon_x - 17, moon_y - 17, moon_x + 17, moon_y + 17,
            fill="#e6d9a8",
            outline="",
        )
        for index, (x_ratio, y_ratio) in enumerate(
            ((0.09, 0.2), (0.18, 0.33), (0.39, 0.16), (0.57, 0.27), (0.7, 0.13))
        ):
            x, y = int(width * x_ratio), int(height * y_ratio)
            radius = 2 if (index + self._scene_phase) % 2 == 0 else 1
            canvas.create_oval(
                x - radius, y - radius, x + radius, y + radius,
                fill="#e7d9a6",
                outline="",
            )

        canvas.create_polygon(
            0, ground,
            int(width * 0.17), int(height * 0.37),
            int(width * 0.32), ground,
            int(width * 0.51), int(height * 0.32),
            int(width * 0.69), ground,
            int(width * 0.86), int(height * 0.41),
            width, ground,
            width, height,
            0, height,
            fill="#243a33",
            outline="",
        )
        canvas.create_polygon(
            0, int(height * 0.86),
            int(width * 0.3), ground,
            int(width * 0.56), int(height * 0.82),
            int(width * 0.78), ground,
            width, int(height * 0.84),
            width, height,
            0, height,
            fill="#17271f",
            outline="",
        )

        cabin_x = int(width * 0.78)
        cabin_y = int(height * 0.49)
        canvas.create_rectangle(
            cabin_x, cabin_y, cabin_x + 85, ground + 8,
            fill="#493b30",
            outline="#c49a52",
        )
        canvas.create_polygon(
            cabin_x - 10, cabin_y + 3,
            cabin_x + 42, cabin_y - 32,
            cabin_x + 96, cabin_y + 3,
            fill="#302b28",
            outline="#c49a52",
        )
        canvas.create_rectangle(
            cabin_x + 12, cabin_y + 20, cabin_x + 31, cabin_y + 39,
            fill="#e8b75f",
            outline="#d9b66f",
        )
        canvas.create_rectangle(
            cabin_x + 49, cabin_y + 28, cabin_x + 67, ground + 8,
            fill="#2a2723",
            outline="#806348",
        )

        for tree_x in (int(width * 0.07), int(width * 0.94)):
            canvas.create_rectangle(
                tree_x - 3, ground - 28, tree_x + 3, height,
                fill="#45392b",
                outline="",
            )
            for offset, size, color in ((0, 20, "#314b3d"), (-12, 14, "#365443"), (11, 13, "#294438")):
                canopy_y = ground - 27 - size * 1.4 + offset
                canvas.create_polygon(
                    tree_x, canopy_y - size,
                    tree_x - size, canopy_y + size,
                    tree_x + size, canopy_y + size,
                    fill=color,
                    outline="",
                )

        npc_x = int(width * 0.27)
        npc_y = int(height * 0.34)
        bob = 2 if self._is_talking and self._scene_phase % 2 else 0
        if self._character_id == "shopkeeper":
            skin, clothes, hair = "#e8b58b", "#8f3f32", "#6b3f27"
        elif self._character_id == "warrior":
            skin, clothes, hair = "#d89c72", "#59656a", "#4b3428"
        else:
            skin, clothes, hair = "#d3b7c7", "#574678", "#9fa4b7"

        canvas.create_oval(
            npc_x - 42, npc_y + 38, npc_x + 42, height + 12,
            fill=clothes,
            outline="#d7b66f",
            width=2,
        )
        canvas.create_oval(
            npc_x - 26, npc_y - bob, npc_x + 26, npc_y + 53 - bob,
            fill=skin,
            outline=hair,
            width=2,
        )
        if self._character_id == "wizard":
            canvas.create_polygon(
                npc_x - 32, npc_y + 7 - bob,
                npc_x + 32, npc_y + 7 - bob,
                npc_x, npc_y - 48 - bob,
                fill="#4f426d",
                outline="#d7b66f",
                width=2,
            )
            canvas.create_oval(
                npc_x - 22, npc_y - 5 - bob, npc_x + 22, npc_y + 7 - bob,
                fill="#74608f",
                outline="#d7b66f",
            )
        elif self._character_id == "warrior":
            canvas.create_arc(
                npc_x - 29, npc_y - 14 - bob, npc_x + 29, npc_y + 21 - bob,
                start=0, extent=180,
                fill="#778286",
                outline="#d3c7a6",
                width=2,
            )
        else:
            canvas.create_arc(
                npc_x - 29, npc_y - 13 - bob, npc_x + 29, npc_y + 25 - bob,
                start=0, extent=180,
                fill=hair,
                outline=hair,
            )
        eye_y = npc_y + 23 - bob
        canvas.create_oval(npc_x - 11, eye_y, npc_x - 7, eye_y + 4, fill="#2d251d", outline="")
        canvas.create_oval(npc_x + 7, eye_y, npc_x + 11, eye_y + 4, fill="#2d251d", outline="")
        mouth_y = npc_y + 37 - bob
        if self._is_talking and self._scene_phase % 2 == 0:
            canvas.create_oval(
                npc_x - 5, mouth_y, npc_x + 5, mouth_y + 7,
                fill="#7c3030",
                outline="",
            )
        else:
            canvas.create_line(
                npc_x - 4, mouth_y + 3, npc_x + 4, mouth_y + 3,
                fill="#7c3030",
                width=2,
            )

        fire_x = int(width * 0.48)
        fire_y = ground + 3
        flame = "#f3c35f" if self._scene_phase % 2 == 0 else "#e78942"
        canvas.create_line(
            fire_x - 15, fire_y + 8, fire_x + 16, fire_y - 1,
            fill="#79573a",
            width=5,
        )
        canvas.create_line(
            fire_x - 14, fire_y - 1, fire_x + 16, fire_y + 8,
            fill="#79573a",
            width=5,
        )
        canvas.create_polygon(
            fire_x, fire_y - 3,
            fire_x - 9, fire_y + 12,
            fire_x, fire_y + 8,
            fire_x + 8, fire_y + 12,
            fill=flame,
            outline="#f2d18a",
        )

        canvas.create_text(
            18, 15,
            text="THE NORTHERN WAYSTATION",
            anchor="nw",
            fill="#e6d5a4",
            font=("Segoe UI", 9, "bold"),
        )
        canvas.create_text(
            int(width * 0.42), int(height * 0.3),
            text=self._scene_line.get(),
            anchor="w",
            width=int(width * 0.33),
            justify="left",
            fill="#f1eadb",
            font=("Segoe UI", 10),
        )

    def _animate_scene(self) -> None:
        if not self.root.winfo_exists():
            return
        self._scene_phase = (self._scene_phase + 1) % 2
        self._draw_scene()
        self.root.after(450 if self._is_talking else 900, self._animate_scene)

    def _send_prompt(self, prompt: str) -> None:
        self._message.delete(0, tk.END)
        self._message.insert(0, prompt)
        self._send_message()

    def _draw_character_portrait(self) -> None:
        self._portrait.delete("all")
        breath = 1 if self._animation_phase % 2 == 0 else 0
        bob = breath if self._is_talking else 0

        self._portrait.create_oval(
            3, 3, 69, 69,
            fill="#c49a52",
            outline="#e4c47f",
            width=2,
        )

        if self._character_id == "shopkeeper":
            skin = "#e8b58b"
            hair = "#6b3f27"
            cloth = "#8f3f32"
            self._portrait.create_arc(
                13, 48 - bob, 59, 72 - bob,
                start=0, extent=180,
                fill=cloth,
                outline=cloth,
            )
            self._portrait.create_oval(
                18, 18 - bob, 54, 54 - bob,
                fill=skin,
                outline=hair,
                width=2,
            )
            self._portrait.create_polygon(
                16, 24 - bob, 56, 24 - bob, 50, 14 - bob, 22, 14 - bob,
                fill=hair,
                outline=hair,
            )
        elif self._character_id == "warrior":
            skin = "#d89c72"
            hair = "#4b3428"
            cloth = "#59656a"
            self._portrait.create_arc(
                12, 47 - bob, 60, 72 - bob,
                start=0, extent=180,
                fill=cloth,
                outline="#c8c0ad",
                width=2,
            )
            self._portrait.create_oval(
                18, 18 - bob, 54, 54 - bob,
                fill=skin,
                outline="#3f4648",
                width=2,
            )
            self._portrait.create_polygon(
                14, 25 - bob, 58, 25 - bob, 52, 15 - bob, 20, 15 - bob,
                fill="#707a7e",
                outline="#c8c0ad",
            )
            self._portrait.create_rectangle(
                34, 14 - bob, 38, 23 - bob,
                fill="#c8c0ad",
                outline="#c8c0ad",
            )
        else:
            skin = "#d3b7c7"
            hair = "#9fa4b7"
            cloth = "#574678"
            self._portrait.create_arc(
                12, 47 - bob, 60, 72 - bob,
                start=0, extent=180,
                fill=cloth,
                outline="#d7b66f",
            )
            self._portrait.create_oval(
                19, 19 - bob, 53, 55 - bob,
                fill=skin,
                outline="#726789",
                width=2,
            )
            self._portrait.create_polygon(
                13, 24 - bob, 59, 24 - bob, 49, 8 - bob, 23, 8 - bob,
                fill="#4f426d",
                outline="#d7b66f",
            )
            self._portrait.create_polygon(
                24, 40 - bob, 48, 40 - bob, 42, 58 - bob, 36, 64 - bob, 30, 58 - bob,
                fill=hair,
                outline=hair,
            )

        eye_y = 34 - bob
        self._portrait.create_oval(27, eye_y, 31, eye_y + 4, fill="#2d251d", outline="")
        self._portrait.create_oval(41, eye_y, 45, eye_y + 4, fill="#2d251d", outline="")

        mouth_y = 44 - bob
        if self._is_talking and self._animation_phase % 2 == 0:
            self._portrait.create_oval(32, mouth_y, 40, mouth_y + 7, fill="#7c3030", outline="")
        else:
            self._portrait.create_line(33, mouth_y + 3, 39, mouth_y + 3, fill="#7c3030", width=2)

    def _animate_portrait(self) -> None:
        if not getattr(self.root, "winfo_exists", lambda: False)():
            return
        self._animation_phase = (self._animation_phase + 1) % 2
        self._draw_character_portrait()
        self.root.after(240 if self._is_talking else 800, self._animate_portrait)

    def _on_character_selected(self, _event: object) -> None:
        self._character_id = next(
            character_id
            for character_id, character in NPC_CHARACTERS.items()
            if character.title == self._character_choice.get()
        )
        self._character_header.set(self._current_character_header())
        self._is_talking = False
        self._draw_character_portrait()
        greeting = NPC_CHARACTERS[self._character_id].greeting
        self._append_message(self._current_character_name(), greeting, "npc")
        self._queue_speech(greeting, self._character_id)
        self._status.set(f"Now speaking with {self._current_character_name()}.")

    def _send_message(self) -> None:
        player_text = self._message.get().strip()
        if not player_text:
            return

        self._message.delete(0, tk.END)
        self._append_message("Player", player_text, "player")

        if player_text.lower() in {"exit", "quit"}:
            reply = "Safe travels, friend."
            self._append_message(self._current_character_name(), reply, "npc")
            self._queue_speech(reply, self._character_id)
            self._status.set("Conversation ended. You can close this window.")
            self._message.configure(state="disabled")
            return

        if player_text.casefold().startswith("learn:"):
            try:
                learned_fact = self._knowledge_base.add_fact(
                    player_text[len("learn:"):].strip()
                )
            except ValueError as error:
                reply = str(error)
            else:
                reply = f"I'll remember: {learned_fact}"
        else:
            reply = generate_npc_dialogue(
                player_text,
                self._knowledge_base,
                character_id=self._character_id,
            )

        reply = filter_dialogue(reply)
        self._append_message(self._current_character_name(), reply, "npc")
        self._queue_speech(reply, self._character_id)
        self._status.set("Reply ready.")
        self._message.focus_set()

    def _on_enter(self, _event: object) -> str:
        self._send_message()
        return "break"

    def _queue_speech(self, message: str, character_id: str) -> None:
        if self._voice_enabled.get():
            self._speech_queue.put((character_id, message))

    def _speech_worker(self) -> None:
        while True:
            queued_speech = self._speech_queue.get()
            try:
                if queued_speech is None:
                    return
                character_id, message = queued_speech
                character = NPC_CHARACTERS[character_id]
                try:
                    self._speech_state.put(True)
                    speak_dialogue(
                        message,
                        character.voice,
                        character.speech_rate,
                    )
                except ModuleNotFoundError as error:
                    if error.name == "pyttsx3":
                        self._speech_errors.put(
                            "Voice is unavailable. Install it with: python -m pip install pyttsx3"
                        )
                    else:
                        self._speech_errors.put(f"Voice playback failed: {error}")
                except Exception as error:
                    self._speech_errors.put(f"Voice playback failed: {error}")
                finally:
                    self._speech_state.put(False)
            finally:
                self._speech_queue.task_done()

    def _show_speech_errors(self) -> None:
        while True:
            try:
                self._status.set(self._speech_errors.get_nowait())
            except queue.Empty:
                break
        self.root.after(200, self._show_speech_errors)

    def _show_speech_state(self) -> None:
        while True:
            try:
                is_talking = self._speech_state.get_nowait()
            except queue.Empty:
                break
            self._is_talking = is_talking
        self.root.after(100, self._show_speech_state)

    def _close(self) -> None:
        self._speech_queue.put(None)
        self.root.destroy()


def main() -> None:
    root = tk.Tk()
    NPCChatWindow(root)
    root.mainloop()


if __name__ == "__main__":
    main()
