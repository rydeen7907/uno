import os
import random
import tkinter as tk
from tkinter import messagebox, simpledialog, filedialog
from PIL import Image, ImageTk, ImageDraw, ImageFont
from collections import namedtuple


class UnoConfig:
    """ゲームの設定や定数を保持するクラス"""
    COLORS = ["RED", "YELLOW", "GREEN", "BLUE"]
    CARD_TYPES = {
        "NUMBER": [str(i) for i in range(10)],
        "ACTION": ["SKIP", "REVERSE", "DRAW_TWO"],
        "WILD": ["WILD", "WILD_DRAW_FOUR"]
    }
    
    # ソート順の定義
    COLOR_ORDER = {color: i for i, color in enumerate(COLORS + ["WILD"])}
    TYPE_ORDER = {
        **{t: i for i, t in enumerate(CARD_TYPES["NUMBER"])},
        **{t: i + 10 for i, t in enumerate(CARD_TYPES["ACTION"])},
        **{t: i + 20 for i, t in enumerate(CARD_TYPES["WILD"])}
    }
    
    # スコア計算用の点数
    CARD_SCORES = {
        **{str(i): i for i in range(10)},
        "SKIP": 20, "REVERSE": 20, "DRAW_TWO": 20,
        "WILD": 50, "WILD_DRAW_FOUR": 50
    }

Card = namedtuple("Card", ["color", "type", "image_path"])

# --- テーマ定義 ---
THEMES = {
    "Default": {
        "bg": "#F0F0F0", # SystemButtonFaceの代替
        "text": "black",
        "log_bg": "white",
        "log_text": "black",
        "highlight": "seagreen"
    },
    "Dark": {
        "bg": "#2E2E2E",
        "text": "white",
        "log_bg": "#1C1C1C",
        "log_text": "white",
        "highlight": "#FFD700"
    },
    # 他のテーマもここに追加可能
    "Sakura": {
        "bg": "#FFF0F5",        # LavenderBlush (背景)
        "text": "#8B008B",        # DarkMagenta (テキスト)
        "log_bg": "#FFF5EE",      # SeaShell (ログ背景)
        "log_text": "black",
        "highlight": "#FF69B4"     # HotPink (ハイライト)
    },
    "Ocean": {
        "bg": "#E0F7FA",        # Light Cyan
        "text": "#004D40",        # Dark Teal
        "log_bg": "#B2EBF2",      # Pale Cyan
        "log_text": "black",
        "highlight": "#009688"     # Teal
    },
    "Forest": {
        "bg": "#F1F8E9",        # Light Green
        "text": "#33691E",        # Dark Green
        "log_bg": "#E8F5E9",      # Lighter Green
        "log_text": "black",
        "highlight": "#8BC34A"     # Light Green (for highlight)
    },
}


class Player:
    """プレイヤーを表すクラス"""
    def __init__(self, name, is_cpu=False):
        self.name = name
        self.hand = []
        self.is_cpu = is_cpu
        
    def __str__(self): 
        return self.name

    def sort_hand(self):
        """手札を色、種類でソートする"""
        self.hand.sort(key=lambda card: (UnoConfig.COLOR_ORDER[card.color], UnoConfig.TYPE_ORDER[card.type]))

class Game:
    """UNOゲームのロジックを管理するクラス"""
    def __init__(self, player_info, start_player_index=0):
        self.players = [Player(name, is_cpu) for name, is_cpu in player_info]
        self.draw_pile = []
        self.discard_pile = []
        self.current_player_index = start_player_index
        self.game_direction = 1  # 1: 時計回り, -1: 反時計回り
        self.current_color = None # ワイルドカードで選ばれた色
        self.is_challenge_possible = False # チャレンジ可能かどうかのフラグ

        self._create_deck()
        self._deal_cards()
        self._start_game()

    def _create_deck(self):
        """UNOの山札を作成する"""
        deck = []
        # 色付きカード
        for color in UnoConfig.COLORS:
            # 数字カード: 0は1枚、1-9は2枚
            deck.append(Card(color, "0", f"images/{color}_0.png"))
            for type_val in UnoConfig.CARD_TYPES["NUMBER"][1:]: # 1-9
                deck.extend([Card(color, type_val, f"images/{color}_{type_val}.png")] * 2)
            # アクションカード: 各2枚
            for type_val in UnoConfig.CARD_TYPES["ACTION"]:
                path = f"images/{color}_{type_val}.png"
                deck.extend([Card(color, type_val, path)] * 2)
        # ワイルドカード
        for _ in range(4):
            deck.append(Card("WILD", "WILD", "images/WILD.png"))
            deck.append(Card("WILD", "WILD_DRAW_FOUR", "images/WILD_DRAW_FOUR.png"))
        self.draw_pile = deck
        random.shuffle(self.draw_pile)

    def _deal_cards(self):
        """各プレイヤーに7枚ずつカードを配る"""
        for _ in range(7):
            for player in self.players:
                player.hand.append(self.draw_pile.pop())
        for player in self.players:
            player.sort_hand()

    def _start_game(self):
        """最初の捨て札を決定する"""
        # 最初のカードが特殊カードでないようにする
        first_card = self.draw_pile.pop()
        while first_card.color == "WILD":
            self.draw_pile.append(first_card)
            random.shuffle(self.draw_pile)
            first_card = self.draw_pile.pop()
        
        self.discard_pile.append(first_card)
        self.current_color = first_card.color

    def get_current_player(self):
        """現在のプレイヤーを返す"""
        return self.players[self.current_player_index]

    def get_top_card(self):
        """捨て札の一番上のカードを返す"""
        return self.discard_pile[-1] if self.discard_pile else None

    def is_playable(self, card):
        """そのカードがプレイ可能か判定する"""
        top_card = self.get_top_card()
        return (card.color == "WILD" or
                card.color == self.current_color or
                card.type == top_card.type)

    def can_challenge(self, player):
        """WILD_DRAW_FOURが不正に使われたか（チャレンジ可能か）を判定する"""
        # プレイヤーの手札に、現在の色と同じ色のカード（ワイルドを除く）があるかチェック
        for card in player.hand:
            if card.color == self.current_color:
                return True # 不正なプレイ（チャレンジ成功）
        return False # 正当なプレイ（チャレンジ失敗）

    def play_card(self, player, card, chosen_color=None):
        """カードをプレイし、効果を適用する"""
        # 引いたカードを直接プレイする場合、手札にないことがあるため 'card not in player.hand' のチェックを調整
        if player != self.get_current_player() or not self.is_playable(card):
            return False

        if card in player.hand:
            player.hand.remove(card)
        self.discard_pile.append(card)
        
        # ワイルドカードの色処理
        if card.color == "WILD":
            self.current_color = chosen_color
        else:
            self.current_color = card.color

        drew_player = self._apply_card_effect_and_proceed_turn(card)
        return drew_player

    def _apply_special_card_effect(self, card):
        """特殊カードの効果を処理する"""
        if card.type == "REVERSE":
            self.game_direction *= -1 # プレイの向きを反転
            self.next_turn() # 次のプレイヤーへ

        elif card.type == "SKIP":
            self.next_turn() # 次のプレイヤーのターンを飛ばす
            self.next_turn() # さらに次のプレイヤーにターンを移す

        elif card.type == "DRAW_TWO":
            self.next_turn() # 次のプレイヤーにターンを移す
            self.draw_cards_for_player(self.get_current_player(), 2) # そのプレイヤーが2枚引く
            self.next_turn() # そのプレイヤーのターンを飛ばす

    def _apply_card_effect_and_proceed_turn(self, card):
        """カードの効果を適用し、ターンを進める"""
        drew_player = None
        if card.type == "REVERSE":
            # 2人プレイの場合はスキップと同じ効果
            if len(self.players) == 2:
                self.next_turn(skip=True)
                # 2人プレイのリバースはスキップなので、drew_playerはNoneのまま
                return
            self.game_direction *= -1
            self.next_turn()
        elif card.type == "SKIP":
            self.next_turn(skip=True)
        elif card.type == "DRAW_TWO":
            drew_player = self.next_turn(draw_two=True)
        elif card.type == "WILD_DRAW_FOUR":
            # このカードの効果はGUI側でチャレンジ処理と合わせて行われる
            self.next_turn()
        else: # 通常カード、WILDカード
            self.next_turn()
        return drew_player

    def next_turn(self, skip=False, draw_two=False) -> Player | None:
        """次のプレイヤーにターンを移す"""
        if draw_two:
            # 次のプレイヤーにターンを移す
            self.current_player_index = (self.current_player_index + self.game_direction) % len(self.players)
            player_to_draw = self.get_current_player()
            # そのプレイヤーが2枚引く
            self.draw_cards_for_player(player_to_draw, 2)
            # 2人プレイでなければ、そのプレイヤーのターンをスキップする
            if len(self.players) > 2:
                self.current_player_index = (self.current_player_index + self.game_direction) % len(self.players)
            return player_to_draw
        else:
            skip_count = 2 if skip else 1
            self.current_player_index = (self.current_player_index + self.game_direction * skip_count) % len(self.players)

        # 山札が尽きたら捨て札をシャッフルして山札に
        if not self.draw_pile:
            self._reshuffle_discard_pile()
        return None

    def draw_card_for_current_player(self):
        """現在のプレイヤーが山札からカードを1枚引く"""
        if self.draw_pile:
            card = self.draw_pile.pop()
            self.get_current_player().hand.append(card)
            return card
        return None

    def draw_cards_for_player(self, player, num_cards):
        """指定されたプレイヤーが指定枚数カードを引く"""
        for _ in range(num_cards):
            if self.draw_pile:
                player.hand.append(self.draw_pile.pop())
            else:
                self._reshuffle_discard_pile()
                if self.draw_pile:
                    player.hand.append(self.draw_pile.pop())
                else:
                    break # 引くカードがもうない
        player.sort_hand()

    def _reshuffle_discard_pile(self):
        """捨て札を山札に戻してシャッフルする"""
        if len(self.discard_pile) > 1:
            top = self.discard_pile.pop()
            self.draw_pile.extend(self.discard_pile)
            random.shuffle(self.draw_pile)
            self.discard_pile = [top]

    def check_winner(self):
        """勝者を判定する"""
        for player in self.players:
            if not player.hand:
                return player
        return None

# --- 2. GUI (View/Controller) ---

class UnoApp(tk.Tk):
    """UNOゲームのGUIアプリケーション"""
        
    def __init__(self):
        super().__init__()
        self.withdraw() # ウィジェット配置中のちらつきを防ぐために一度隠す
        self.title("UNO Game")
        self.geometry("1200x700") # 横幅を広げる
        
        self.game = None # ゲームインスタンスは後から作成
        self.card_images = {} # 画像オブジェクトを保持するための辞書
        self.original_player_info = None
        self.player_can_only_pass = False # カードを引いた直後かどうかを管理するフラグ
        self.uno_declared = False # 現在のプレイヤーがUNOと宣言したか
        self.game_over_flag = False # ゲーム終了処理中かどうかを管理するフラグ
        
        self.scores = {}
        self.current_theme = tk.StringVar(value="Default")

        self.bind('<Escape>', lambda event: self.quit()) # Escキーで終了
        self.stats = None
        self._opponent_widgets = {} # 相手プレイヤーのウィジェットを保持
        self._player_card_widgets = [] # 自分の手札ウィジェットを保持
        self._after_jobs = [] # afterのジョブIDを管理するリスト

        self._setup_gui()
        self.after(1, self.apply_theme) # ウィジェット作成後にテーマとGUI更新を適用
        self.deiconify() # すべての準備ができたらウィンドウを表示

    def _setup_gui(self):
        """GUIウィジェットをセットアップする"""
        # --- メインレイアウト ---
        self.main_frame = tk.Frame(self)
        self.main_frame.pack(fill=tk.BOTH, expand=True)

        # --- メニューバー ---
        menu_bar = tk.Menu(self)
        self.config(menu=menu_bar)

        # Gameメニュー
        game_menu = tk.Menu(menu_bar, tearoff=0)
        menu_bar.add_cascade(label="Game", menu=game_menu)
        game_menu.add_command(label="New Game", command=self._setup_new_game)
        game_menu.add_command(label="Statistics", command=self._show_statistics)
        game_menu.add_command(label="Save Log", command=self._save_log)
        game_menu.add_separator()
        game_menu.add_command(label="Exit", command=self.quit)

        self.config(menu=menu_bar)
        theme_menu = tk.Menu(menu_bar, tearoff=0)
        menu_bar.add_cascade(label="Theme", menu=theme_menu)
        for theme_name in THEMES:
            theme_menu.add_radiobutton(
                label=theme_name,
                variable=self.current_theme,
                command=self.apply_theme
            )

        # Helpメニュー
        help_menu = tk.Menu(menu_bar, tearoff=0)
        menu_bar.add_cascade(label="Help", menu=help_menu)
        help_menu.add_command(label="Rules", command=self._show_rules)
        
        # --- 右側のログエリアを先に配置して幅を固定 ---
        log_frame = tk.Frame(self.main_frame, width=250)
        log_frame.pack(side=tk.RIGHT, fill=tk.Y, padx=(0, 10), pady=10)
        log_frame.pack_propagate(False)

        # --- 左側のゲームフレームを配置 ---
        self.game_frame = tk.Frame(self.main_frame)
        self.game_frame.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=10, pady=10)

        # --- ログエリア ---
        self.log_label = tk.Label(log_frame, text="Game Log", font=("Arial", 12, "bold"))
        self.log_label.pack()
        self.log_text_frame = tk.Frame(log_frame)
        self.log_text_frame.pack(fill=tk.BOTH, expand=True)
        self.log_text = tk.Text(self.log_text_frame, state=tk.DISABLED, wrap=tk.WORD, font=("Arial", 9))
        self.log_text.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar = tk.Scrollbar(self.log_text_frame, command=self.log_text.yview)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        self.log_text.config(yscrollcommand=scrollbar.set)
        
        # ログの色分け用タグを設定
        self.log_text.tag_config("play", foreground="#0000FF") # 青 (カードプレイ)
        self.log_text.tag_config("draw", foreground="#E67E22") # オレンジ (カードをひく)
        self.log_text.tag_config("special", foreground="#8E44AD") # 紫 (イベント)
        self.log_text.tag_config("winner", foreground="#27AE60", font=("Arial", 9, "bold")) # 緑・太字 (ラウンド終了)
        self.log_text.tag_config("penalty", foreground="#C0392B") # 赤 (ペナルティ)
        self.log_text.tag_config("challenge_success", foreground="#27AE60") # 緑 (チャレンジ成功)
        self.log_text.tag_config("challenge_fail", foreground="#C0392B") # 赤 (チャレンジ失敗)

        # --- ゲームエリア ---
        # 上部：相手プレイヤーの情報
        self.opponent_frame = tk.Frame(self.game_frame, pady=10)
        self.opponent_frame.pack(side=tk.TOP, fill=tk.X)

        # 中央：山札と捨て札
        self.table_frame = tk.Frame(self.game_frame, pady=20)
        self.table_frame.pack()

        # 山札
        self.draw_pile_button = tk.Button(self.table_frame, command=self.on_draw_pile_click)
        self.draw_pile_button.pack(side=tk.LEFT, padx=20)

        # 捨て札 (クリックで手札のカードを表示)
        self.discard_pile_label = tk.Label(self.table_frame)
        self.discard_pile_label.pack(side=tk.LEFT, padx=20)

        # パスボタンとUNOボタンを先に定義
        self.pass_button = tk.Button(self.game_frame, text="Pass Turn", command=self.on_pass_click, state=tk.DISABLED)
        self.uno_button = tk.Button(self.game_frame, text="UNO!", font=("Arial", 14, "bold"), bg="aquamarine", command=self.on_uno_click, state=tk.DISABLED)
        self.challenge_button = tk.Button(self.game_frame, text="Challenge", font=("Arial", 12, "bold"), bg="orange", command=self.on_challenge_click, state=tk.DISABLED)

        # --- 下部ウィジェット (下から順にpackしていく) ---

        # 手札用のスクロール可能なコンテナ
        hand_container = tk.Frame(self.game_frame)
        hand_container.pack(side=tk.BOTTOM, fill=tk.X, pady=10)

        hand_canvas = tk.Canvas(hand_container, height=140) # カードの高さ + α
        hand_scrollbar = tk.Scrollbar(hand_container, orient=tk.HORIZONTAL, command=hand_canvas.xview)
        
        self.player_frame = tk.Frame(hand_canvas) # 実際のカードボタンはこのフレームに
        
        hand_canvas.configure(xscrollcommand=hand_scrollbar.set)
        hand_canvas.create_window((0, 0), window=self.player_frame, anchor="nw")

        hand_scrollbar.pack(side=tk.BOTTOM, fill=tk.X)
        hand_canvas.pack(side=tk.LEFT, fill=tk.X, expand=True)
        self.hand_canvas = hand_canvas # 後でscrollregionを更新するために保持

        # 自分の名前ラベル
        self.my_name_label = tk.Label(self.game_frame, text="", font=("Arial", 12, "bold"))
        self.my_name_label.pack(side=tk.BOTTOM)

        # アクションボタン用フレーム (ソートボタンなど)
        self.action_frame = tk.Frame(self.game_frame)
        self.action_frame.pack(side=tk.BOTTOM, pady=5)

        # UNOボタンとパスボタンを配置
        self.uno_button.pack(side=tk.BOTTOM, pady=5)
        self.challenge_button.pack(side=tk.BOTTOM, pady=5)
        self.pass_button.pack(side=tk.BOTTOM)

        # 情報表示ラベル
        self.info_frame = tk.Frame(self.game_frame)
        self.info_frame.pack(side=tk.BOTTOM, pady=10)
        self.info_label_prefix = tk.Label(self.info_frame, text="Current Color: ", font=("Arial", 14))
        self.info_label_prefix.pack(side=tk.LEFT)
        self.info_label_color = tk.Label(self.info_frame, text="", font=("Arial", 14, "bold"))
        self.info_label_color.pack(side=tk.LEFT)

        # update_guiを呼び出す前にウィジェットを初期化
        self.update_gui()


        # ソートボタン (action_frame作成後に定義)
        self.sort_button = tk.Button(self.action_frame, text="Sort Hand", command=self.on_sort_click)
        self.sort_button.pack(side=tk.LEFT, padx=5)


    def apply_theme(self):
        """選択されたテーマをGUI全体に適用する"""
        theme = THEMES[self.current_theme.get()]
        bg_color = theme["bg"]
        fg_color = theme["text"]

        self.config(bg=bg_color)
        self.main_frame.config(bg=bg_color)
        self.game_frame.config(bg=bg_color)
        self.log_label.config(bg=bg_color, fg=fg_color)
        
        # すべてのラベルとフレームの背景色を再帰的に設定
        widgets_to_style = [
            self.opponent_frame, self.table_frame, self.player_frame, self.info_frame, self.info_label_prefix, self.info_label_color, self.action_frame, self.hand_canvas
        ]
        # Frameには'fg'オプションがないため、try-exceptで安全に設定
        for widget in widgets_to_style:
            widget.config(bg=bg_color)
            if 'fg' in widget.keys():
                widget.config(fg=fg_color)
            for child in widget.winfo_children():
                child.config(bg=bg_color)
                if 'fg' in child.keys():
                    child.config(fg=fg_color)
        
        # ログの背景色とテキスト色もテーマに合わせる
        self.log_text.config(bg=theme["log_bg"], fg=theme["log_text"])

        self.update_gui() # テーマ変更後にUIを再描画

    def add_log(self, message, tag=None):
        """Adds a message to the game log."""
        self.log_text.config(state=tk.NORMAL)
        self.log_text.insert(tk.END, message + "\n", tag)
        self.log_text.config(state=tk.DISABLED)
        self.log_text.see(tk.END)

    def _schedule_after(self, delay, func):
        """afterメソッドをラップし、ジョブIDを管理する"""
        job_id = self.after(delay, func)
        self._after_jobs.append(job_id)
        return job_id

    def _cancel_all_after_jobs(self):
        """予約されているすべてのafterジョブをキャンセルする"""
        for job_id in self._after_jobs:
            self.after_cancel(job_id)
        self._after_jobs.clear()
        self.add_log("Cancelling all scheduled jobs.", "info")


    def _initialize_stats(self, player_info):
        """統計情報を初期化する"""
        if not player_info:
            return None
        stats = {
            "cards_played": {},
            "wins": {name: 0 for name, _ in player_info},
            "draws": {name: 0 for name, _ in player_info},
            "challenges": {"success": 0, "fail": 0}
        }
        # 全カードの種類を初期化
        for card in self.game.draw_pile + [card for p in self.game.players for card in p.hand]:
             card_key = f"{card.color}_{card.type}"
             stats["cards_played"][card_key] = 0
        return stats

    def update_gui(self):
        """ゲームの状態に合わせてGUIを更新する"""
        if not self.game:
            self.info_label_prefix.config(text="Please start a New Game from the Game menu.")
            # ゲームが開始されていない場合、不要なウィジェットを隠す
            for widget in self.table_frame.winfo_children():
                widget.pack_forget()
            for widget in self.player_frame.winfo_children():
                widget.pack_forget()
            for name in self._opponent_widgets:
                self._opponent_widgets[name]["frame"].pack_forget()
            return

        current_player = self.game.get_current_player()
        
        # 情報ラベルの更新
        theme = THEMES[self.current_theme.get()]
        color_map = {'RED': '#FF5555', 'YELLOW': '#FFAA00', 'GREEN': '#55AA55', 'BLUE': '#5555FF'}
        current_color_str = self.game.current_color
        display_color = color_map.get(current_color_str, theme["text"])
        self.info_label_prefix.config(text="Current Color: ")
        self.info_label_color.config(text=current_color_str, fg=display_color)


        # 表示を確実にする
        self.draw_pile_button.pack(side=tk.LEFT, padx=20) 

        # 山札の画像
        self._set_image_to_widget(self.draw_pile_button, "images/CARD_BACK.png", (100, 150))

        # 捨て札の画像
        top_card = self.game.get_top_card()
        if top_card:
            self._set_image_to_widget(self.discard_pile_label, top_card.image_path, (100, 150))

        # 表示を確実にする
        self.discard_pile_label.pack(side=tk.LEFT, padx=20) 

        # --- 相手プレイヤーの表示 ---
        # まず、表示されていない可能性のあるウィジェットをすべて隠す
        current_opponent_names = {p.name for p in self.game.players if p != current_player}
        for name, widgets in self._opponent_widgets.items():
            if name not in current_opponent_names:
                widgets["frame"].pack_forget()

        # 表示順に相手プレイヤーのリストを作成
        opponent_order = []
        num_players = len(self.game.players)
        for i in range(1, num_players):
            opponent_index = (self.game.current_player_index + i * self.game.game_direction) % num_players
            opponent_order.append(self.game.players[opponent_index])

        # 相手プレイヤーのウィジェットを初期化/更新
        for i, player in enumerate(opponent_order):
            if player.name not in self._opponent_widgets:
                p_frame = tk.Frame(self.opponent_frame)
                p_frame.pack(side=tk.LEFT, padx=10, anchor=tk.N)
                name_label = tk.Label(p_frame, font=("Arial", 10, "bold"))
                name_label.pack()
                card_area = tk.Frame(p_frame)
                card_area.pack()
                self._opponent_widgets[player.name] = {
                    "frame": p_frame,
                    "name_label": name_label,
                    "card_area": card_area,
                    "card_labels": []
                }
            else:
                self._opponent_widgets[player.name]["frame"].pack(side=tk.LEFT, padx=10, anchor=tk.N) # 再表示

            widgets = self._opponent_widgets[player.name]
            score_text = f"{player.name} ({self.scores.get(player.name, 0)} pts)"
            
            # 次のプレイヤーをハイライト
            is_next_player = (i == 0)
            name_color = theme["highlight"] if is_next_player else theme["text"]
            widgets["name_label"].config(text=score_text, fg=name_color)


            # カード枚数の差分だけウィジェットを生成/破棄
            num_cards = len(player.hand)
            num_labels = len(widgets["card_labels"])
            for i in range(num_cards, num_labels):
                widgets["card_labels"].pop().place_forget() # placeを使っているのでplace_forget
            for i in range(num_labels, num_cards):
                card_label = tk.Label(widgets["card_area"])
                widgets["card_labels"].append(card_label)

            for i, card_label in enumerate(widgets["card_labels"]):
                self._set_image_to_widget(card_label, "images/CARD_BACK.png", (30, 45))
                # placeを使用してカードを重ねる (x座標をずらす)
                card_label.place(x=i * 10, y=0) # 10ピクセルずつずらして重ねる

        # 現在のプレイヤーの手札
        my_score_text = f"Your Hand ({current_player.name} - {self.scores.get(current_player.name, 0)} pts)"
        # 現在のプレイヤーをハイライト
        self.my_name_label.config(text=my_score_text, fg=theme["highlight"])
        
        # 自分の手札ウィジェットを再利用
        num_cards = len(current_player.hand)
        num_widgets = len(self._player_card_widgets)

        for i in range(num_cards, num_widgets):
            self._player_card_widgets.pop().destroy()

        for i in range(num_widgets, num_cards):
            card_button = tk.Button(self.player_frame)
            card_button.pack(side=tk.LEFT, padx=2)
            self._player_card_widgets.append(card_button)

        for i, card in enumerate(current_player.hand):
            self._player_card_widgets[i].config(command=lambda c=card: self.on_card_click(c))
            self._set_image_to_widget(self._player_card_widgets[i], card.image_path, (80, 120))

        # 手札フレームのサイズ変更をキャンバスに通知し、スクロール範囲を更新
        self.player_frame.update_idletasks()
        self.hand_canvas.config(scrollregion=self.hand_canvas.bbox("all"))

        # 勝敗判定
        winner = self.game.check_winner()
        if winner:
            self._handle_game_over(winner)
            # _handle_game_over内で askyesno を呼び出すため、ここでは何もしない
            return # GUI更新を一度停止
        
        # パスボタンの状態を更新
        if self.player_can_only_pass:
            self.pass_button.config(state=tk.NORMAL)
        else:
            self.pass_button.config(state=tk.DISABLED)

        # UNOボタンの状態を更新
        if len(current_player.hand) == 2 and not self.player_can_only_pass:
            self.uno_button.config(state=tk.NORMAL)
        else:
            self.uno_button.config(state=tk.DISABLED)
            
        # チャレンジボタンの状態を更新
        if self.game.is_challenge_possible and not current_player.is_cpu:
            self.challenge_button.config(state=tk.NORMAL)
        else:
            self.challenge_button.config(state=tk.DISABLED)

        # CPUのターン処理
        if current_player.is_cpu and not self.game.check_winner():
            # 人間のプレイヤーがGUIの更新を見れるように少し待つ
            self._schedule_after(1000, self._handle_cpu_turn)

    def _initialize_stats(self, player_info):
        """統計情報を初期化する"""
        if not player_info:
            return None
        stats = {
            "total_rounds": 0,
            "cards_played": {},
            "wins": {name: 0 for name, _ in player_info},
            "draws": {name: 0 for name, _ in player_info},
            "challenges": {"success": 0, "fail": 0, "total_considered": 0}
        }
        # 全カードの種類を初期化
        # ゲームインスタンスがまだない可能性があるので、カードリストは静的に作成
        all_cards = []
        for color in UnoConfig.COLORS:
            for type_val in UnoConfig.CARD_TYPES["NUMBER"]:
                all_cards.append(Card(color, type_val, ""))
            for type_val in UnoConfig.CARD_TYPES["ACTION"]:
                all_cards.append(Card(color, type_val, ""))
        for type_val in UnoConfig.CARD_TYPES["WILD"]:
            all_cards.append(Card("WILD", type_val, ""))

        for card in all_cards:
             card_key = f"{card.color}_{card.type}"
             stats["cards_played"][card_key] = 0
        return stats

    def _set_image_to_widget(self, widget, image_path, size):
        """ウィジェットに画像を設定するヘルパー関数"""
        # 画像がキャッシュにない場合のみ読み込みまたは生成
        image_key = f"{image_path}_{size[0]}x{size[1]}"
        if image_key not in self.card_images:
            try:
                img = Image.open(image_path)
            except (FileNotFoundError, IOError):
                # 画像ファイルが見つからない場合、代替画像を生成
                img = self._create_fallback_image(image_path, size)

            img = img.resize(size, Image.LANCZOS)
            self.card_images[image_key] = ImageTk.PhotoImage(img)

        widget.config(image=self.card_images[image_key], width=size[0], height=size[1])

    def _create_fallback_image(self, image_path, size):
        """画像ファイルがない場合に代替のカード画像を生成する"""
        filename = os.path.basename(image_path).replace('.png', '')
        parts = filename.split('_')
        width, height = size

        # --- フォント設定 ---
        try:
            main_font = ImageFont.truetype("arialbd.ttf", int(height * 0.4))
            wild_font = ImageFont.truetype("arialbd.ttf", int(height * 0.3)) # WILD用
            corner_font = ImageFont.truetype("arialbd.ttf", int(height * 0.15))
            # 記号用のフォントを試す (Segoe UI Symbolは多くの記号をサポート)
            symbol_main_font = ImageFont.truetype("seguisym.ttf", int(height * 0.4))
            symbol_corner_font = ImageFont.truetype("seguisym.ttf", int(height * 0.15))
            use_symbol_font = True
        except IOError:
            main_font = ImageFont.load_default()
            corner_font = ImageFont.load_default()
            wild_font = main_font
            symbol_main_font = main_font # フォールバック
            symbol_corner_font = corner_font
            use_symbol_font = False

        # --- 色とテキストの定義 ---
        color_map = {'RED': '#FF5555', 'YELLOW': '#FFAA00', 'GREEN': '#55AA55', 'BLUE': '#5555FF'}
        card_color = color_map.get(parts[0], '#1C1C1C') # WILDは黒に近い色に
        symbol = "_".join(parts[1:]) if len(parts) > 1 else parts[0]

        # --- カード描画 ---
        card_img = Image.new('RGBA', size, (255, 255, 255, 0))
        draw = ImageDraw.Draw(card_img)
        
        # 角丸の背景
        draw.rounded_rectangle((0, 0, width, height), radius=width*0.1, fill=card_color)

        # --- シンボル描画 ---
        oval_margin_x = width * 0.15
        oval_margin_y = height * 0.1
        if filename == "CARD_BACK":
            draw.ellipse((oval_margin_x, oval_margin_y, width - oval_margin_x, height - oval_margin_y), fill='#FF5555')
            try:
                uno_font = ImageFont.truetype("arialbd.ttf", int(height * 0.3))
            except IOError:
                uno_font = main_font
            draw.text((width/2, height/2), "UNO", fill="white", font=uno_font, anchor="mm", stroke_width=2, stroke_fill="black")

        elif parts[0] == "WILD":
            if symbol == "WILD":
                # 背景に4色のカードを表現
                colors = ['#FF5555', '#FFAA00', '#55AA55', '#5555FF']
                for i, c in enumerate(colors):
                    offset = (i - 1.5) * 5
                    draw.rounded_rectangle((offset+5, offset+5, width-5+offset, height-5+offset), radius=width*0.1, fill=c, width=3)
                # 中央にWILDテキスト
                draw.text((width/2, height/2), "WILD", fill="white", font=wild_font, anchor="mm", stroke_width=3, stroke_fill="black")

            else: # WILD_DRAW_FOUR
                # 背景に4色のカードを表現
                colors = ['#FF5555', '#FFAA00', '#55AA55', '#5555FF']
                for i, c in enumerate(colors):
                    offset = (i - 1.5) * 5
                    draw.rounded_rectangle((offset+5, offset+5, width-5+offset, height-5+offset), radius=width*0.1, fill=c, width=3)
                # 中央に+4
                draw.text((width/2, height/2), "+4", fill="white", font=main_font, anchor="mm", stroke_width=3, stroke_fill="black")

        else: # 色付きカード
            text_color = card_color
            symbol_text = symbol
            font_to_use = main_font
            corner_font_to_use = corner_font

            if symbol in UnoConfig.CARD_TYPES["ACTION"]:
                if use_symbol_font:
                    symbol_map = { "DRAW_TWO": "+2", "REVERSE": "⟳", "SKIP": "🚫" }
                    symbol_text = symbol_map.get(symbol, symbol)
                    font_to_use = symbol_main_font
                    corner_font_to_use = symbol_corner_font
                else:
                    symbol_map = { "DRAW_TWO": "+2", "REVERSE": "REV", "SKIP": "SKIP" }
                    symbol_text = symbol_map.get(symbol, symbol)

                font_to_use = symbol_main_font
                corner_font_to_use = symbol_corner_font
            
            if symbol == "DRAW_TWO":
                symbol_text = "+2"
                # 背景に2枚のカードを表現
                for i in range(2): # 2枚重ねを表現
                    offset = (i - 0.5) * 5
                    draw.rounded_rectangle((offset+5, offset+5, width-5+offset, height-5+offset), radius=width*0.1, outline="white", width=2)
                # 中央と左上のシンボル
                draw.text((width/2, height/2), symbol_text, fill="white", font=main_font, anchor="mm", stroke_width=3, stroke_fill="black")
                draw.text((width*0.1, height*0.05), symbol_text, fill="white", font=corner_font, anchor="la", stroke_width=1, stroke_fill="black")
            else:
                # 通常カードと他のアクションカード
                draw.ellipse((oval_margin_x, oval_margin_y, width - oval_margin_x, height - oval_margin_y), fill="white")
                # 中央のシンボル
                draw.text((width/2, height/2), symbol_text, fill=text_color, font=font_to_use, anchor="mm", stroke_width=2, stroke_fill="black")
                # 左上のシンボル
                draw.text((width*0.1, height*0.05), symbol_text, fill="white", font=corner_font_to_use, anchor="la", stroke_width=1, stroke_fill="black")

        # 最終的な画像を作成 (透明部分をテーマの背景色で塗りつぶす)
        theme = THEMES[self.current_theme.get()]
        final_img = Image.new("RGB", size, theme["bg"])
        final_img.paste(card_img, (0, 0), card_img)

        return final_img

    def on_card_click(self, card, chosen_color_override=None):
        """手札のカードがクリックされたときの処理"""
        # アニメーションのためにカードの元の位置を取得
        original_widget = None
        for w in self._player_card_widgets:
            # Note: This is a simplistic way to find the widget. It might not be robust
            # if multiple identical cards are in hand, but for animation it's acceptable.
            if w.cget("image") == self.card_images.get(f"{card.image_path}_80x120"):
                original_widget = w
                break
        
        if original_widget:
            self._animate_play_card(original_widget, card, chosen_color_override)
        else: # アニメーションなしのフォールバック
            self._process_play_card(card, chosen_color_override)

    def _process_play_card(self, card, chosen_color_override=None, is_from_draw=False):
        player = self.game.get_current_player()

        if self.player_can_only_pass:
            messagebox.showinfo("Info", "You have already drawn a card. You must pass your turn.", parent=self)
            return

        if not self.game.is_playable(card):
            messagebox.showwarning("Invalid Move", "You can't play that card!")
            return

        chosen_color = chosen_color_override
        if card.color == "WILD" and chosen_color is None:
            # CPUからの色指定がなく、かつ人間プレイヤーの場合、ダイアログを表示
            chosen_color = self._ask_for_color()
            if not chosen_color: return # キャンセルされた場合

        is_going_to_uno = len(player.hand) == 2

        # ログ：カードプレイ
        self.add_log(f"{player.name} plays a {card.color} {card.type}.", "play")

        # 統計：カードプレイ回数を記録
        card_key = f"{card.color}_{card.type}"
        self.stats["cards_played"][card_key] = self.stats["cards_played"].get(card_key, 0) + 1

        # --- チャレンジロジック ---
        # WILD_DRAW_FOURがプレイされた場合の特別な処理
        if card.type == "WILD_DRAW_FOUR":
            self.game.is_challenge_possible = True # 次のプレイヤーがチャレンジ可能になる
            self.update_gui() # チャレンジボタンを有効にするためにGUIを更新

            challenger_index = (self.game.current_player_index + self.game.game_direction) % len(self.game.players)
            challenger = self.game.players[challenger_index]
            
            challenge = False
            if challenger.is_cpu:
                # GUIで設定された確率でチャレンジする
                self.add_log(f"{challenger.name} is considering challenging... (Probability: {int(self.challenge_probability * 100)}%)")
                if random.random() < self.challenge_probability:
                    challenge = True
                # CPUの思考時間を表現
                self.update()
                self._schedule_after(500, lambda: None) # 0.5秒待つ
            else:
                # 人間プレイヤーはチャレンジボタンでアクションするため、ここでは何もしない
                return # GUI更新でチャレンジボタンが表示されるのを待つ

            if challenge:
                self.add_log(f"{challenger.name} challenges!", "special")
                if self.game.can_challenge(player): # チャレンジ成功
                    if not challenger.is_cpu:
                        messagebox.showinfo("Challenge Successful!", f"{player.name} played illegally! {player.name} draws 4 cards.", parent=self)
                    if self.stats: self.stats["challenges"]["success"] += 1
                    self.add_log(f"Challenge successful! {player.name} draws 4.", "challenge_success")
                    self.game.play_card(player, card, chosen_color) # カードは場に出す
                    self.game.draw_cards_for_player(player, 4) # 不正プレイしたプレイヤーが4枚引く
                    # ターンはチャレンジしたプレイヤー(challenger)に移るが、play_card内で既に進んでいるので何もしない
                else: # チャレンジ失敗
                    if not challenger.is_cpu:
                        messagebox.showinfo("Challenge Failed!", f"{player.name} played legally! {challenger.name} draws 6 cards.", parent=self)
                    if self.stats: self.stats["challenges"]["fail"] += 1
                    self.add_log(f"Challenge failed! {challenger.name} draws 6.", "challenge_fail")
                    self.game.play_card(player, card, chosen_color) # カードは場に出す
                    # play_card内でターンがチャレンジャーに進んでいる
                    self.game.draw_cards_for_player(challenger, 6) # チャレンジャーが6枚引く
                    self.game.next_turn() # チャレンジャーのターンをスキップ
            else: # チャレンジしない
                self.add_log(f"{challenger.name} does not challenge.", "info")
                self.game.play_card(player, card, chosen_color) # カードを場に出す
                # play_card内でターンがチャレンジャーに進んでいる
                self.add_log(f"{challenger.name} draws 4 cards and is skipped.", "draw")
                self.game.draw_cards_for_player(challenger, 4) # 次のプレイヤーが4枚引く

            self.uno_declared = False
            self.player_can_only_pass = False
            self.game.is_challenge_possible = False
            self.update_gui()
            return

        # --- 通常のカードプレイ ---
        # カードをプレイ
        drew_player = self.game.play_card(player, card, chosen_color) # drew_playerにはカードを引いたプレイヤー(player) or Noneが入る
        if True: # play_cardが成功した場合は常にこのブロックを実行する
            # ペナルティチェック：残り1枚になるのにUNO宣言を忘れた場合
            if is_going_to_uno and not self.uno_declared:
                messagebox.showwarning("Penalty!", f"{player.name} forgot to say UNO! Draw 2 cards.")
                self.add_log(f"{player.name} forgot to say UNO! Draws 2.", "penalty")
                self.game.draw_cards_for_player(player, 2)
            
            # 次のターンのためにUNO宣言状態をリセット
            if drew_player:
                self.add_log(f"{drew_player.name} draws 2 cards and is skipped.", "draw")

            self.uno_declared = False
            self.player_can_only_pass = False
            self.update_gui()
        else:
            # このルートは通常通らないはず
            messagebox.showerror("Error", "An unexpected error occurred.")

    def on_draw_pile_click(self):
        """山札がクリックされたときの処理"""
        if self.player_can_only_pass:
            messagebox.showinfo("Info", "You have already drawn a card this turn.", parent=self)
            return

        # ドローアニメーション
        self._animate_draw_card()

    def _process_draw_card(self):
        """カードを引く実際の処理"""
        drawn_card = self.game.draw_card_for_current_player()
        player_name = self.game.get_current_player().name
        self.add_log(f"{player_name} draws a card.", "draw")
        # 統計：ドロー回数を記録
        if self.stats:
            self.stats["draws"][player_name] = self.stats["draws"].get(player_name, 0) + 1
        if not drawn_card:
            messagebox.showwarning("Empty Pile", "The draw pile is empty!")
            return

        # 引いたカードがプレイ可能かチェック
        if self.game.is_playable(drawn_card):
            play_it = messagebox.askyesno(
                "Playable Card Drawn",
                f"You drew a {drawn_card.color} {drawn_card.type}. Do you want to play it now?",
                parent=self
            )
            if play_it:
                # カードをプレイ
                # 引いたカードでUNOになる場合、UNO宣言が必要
                if len(self.game.get_current_player().hand) == 2:
                    messagebox.showinfo("UNO!", "You can play this card, but don't forget to press the 'UNO!' button first if you want to play it!", parent=self)
                self._process_play_card(drawn_card, is_from_draw=True) # アニメーションなしで直接処理
                return # ターンは on_card_click 内で進む

        # プレイしない、またはプレイできない場合
        self.player_can_only_pass = True
        messagebox.showinfo("Card Kept", f"You kept the {drawn_card.color} {drawn_card.type}. Press 'Pass Turn' to end your turn.", parent=self)
        self.update_gui()

    def on_pass_click(self):
        """パスボタンがクリックされたときの処理"""
        if not self.player_can_only_pass:
            return
        # 次のターンのために状態をリセット
        self.player_can_only_pass = False
        self.uno_declared = False
        self.add_log(f"{self.game.get_current_player().name} passes.", "info")
        self.game.next_turn()
        self.update_gui()

    def on_uno_click(self):
        """UNOボタンがクリックされたときの処理"""
        self.uno_declared = True
        player_name = self.game.get_current_player().name
        self.add_log(f"{player_name} declared UNO!", "special")
        messagebox.showinfo("UNO!", f"{player_name} declared UNO!", parent=self)
        self.update_gui()

    def on_challenge_click(self):
        """チャレンジボタンがクリックされたときの処理"""
        if not self.game.is_challenge_possible:
            return

        challenger = self.game.get_current_player()
        previous_player_index = (self.game.current_player_index - self.game.game_direction + len(self.game.players)) % len(self.game.players)
        previous_player = self.game.players[previous_player_index]

        self.add_log(f"{challenger.name} challenges!", "special")
        self.stats["challenges"]["total_considered"] += 1

        if self.game.can_challenge(previous_player): # チャレンジ成功
            messagebox.showinfo("Challenge Successful!", f"{previous_player.name} played illegally! {previous_player.name} draws 4 cards.", parent=self)
            self.stats["challenges"]["success"] += 1
            self.add_log(f"Challenge successful! {previous_player.name} draws 4.", "challenge_success")
            self.game.draw_cards_for_player(previous_player, 4)
            # ターンはチャレンジしたプレイヤー(自分)のまま
        else: # チャレンジ失敗
            messagebox.showinfo("Challenge Failed!", f"{previous_player.name} played legally! {challenger.name} draws 6 cards.", parent=self)
            self.stats["challenges"]["fail"] += 1
            self.add_log(f"Challenge failed! {challenger.name} draws 6.", "challenge_fail")
            self.game.draw_cards_for_player(challenger, 6)
            self.game.next_turn() # チャレンジャーのターンをスキップして次のプレイヤーへ

        # チャレンジの機会は終了
        self.game.is_challenge_possible = False
        self.update_gui()

        # 次のプレイヤーがCPUならターンを進める
        if self.game.get_current_player().is_cpu:
            self._schedule_after(1000, self._handle_cpu_turn)



    def on_sort_click(self):
        """ソートボタンがクリックされたときの処理"""
        current_player = self.game.get_current_player()
        current_player.sort_hand()
        self.update_gui()

    def _setup_new_game(self):
        """新しいゲームを開始するための設定ダイアログを表示する"""
        dialog = SetupDialog(self)
        self.wait_window(dialog)

        game_settings = getattr(dialog, 'game_settings', None)
        if game_settings:
            self.original_player_info = game_settings["player_info"]
            self.challenge_probability = game_settings["challenge_probability"]

            # スコアと統計を初期化
            self.scores = {name: 0 for name, _ in self.original_player_info}
            self.stats = self._initialize_stats(self.original_player_info)
            self.restart_game(is_first_game=True)

    def restart_game(self, is_first_game=False, start_player_index=0):
        """ゲームをリセットして再開する"""
        if not is_first_game:
            self.add_log("\n--- Restarting Game ---", "winner")
        
        self.game = Game(self.original_player_info, start_player_index=start_player_index)
        # ラウンドごとの統計をリセット
        if self.stats:
            for key in self.stats["cards_played"]:
                self.stats["cards_played"][key] = 0
            for name in self.stats["draws"]:
                self.stats["draws"][name] = 0
        self.player_can_only_pass = False
        self.uno_declared = False
        if is_first_game:
            self.add_log("--- Game Start! ---", "winner")
        self.add_log(f"First card is {self.game.get_top_card().color} {self.game.get_top_card().type}.", "info")
        self.update_gui()

    def _handle_game_over(self, winner):
        """ゲーム終了時のスコア計算と表示、再戦の確認を行う"""
        self.game_over_flag = True # ゲーム終了フラグを立てる
        if self.stats:
            self.stats["total_rounds"] += 1
        self.add_log(f"--- Winner is {winner.name}! ---", "winner")

        # スコア計算とログ表示
        round_score = 0
        self.add_log("--- Remaining Hand Scores ---", "info")
        for player in self.game.players:
            player_score = 0
            if player != winner:
                for card in player.hand:
                    player_score += UnoConfig.CARD_SCORES.get(card.type, 0)
            
            self.add_log(f"{player.name}: {player_score} points", "info")
            round_score += player_score
        
        self.scores[winner.name] += round_score
        if self.stats:
            self.stats["wins"][winner.name] += 1
        self.add_log(f"\n{winner.name} gets {round_score} points for this round.", "winner")

        # 総合優勝者のチェック (500点以上)
        if self.scores[winner.name] >= 500:
            final_message = f"Overall Winner is {winner.name}!\n\n"
            final_message += f"{winner.name} reached {self.scores[winner.name]} points (goal: 500).\n\n--- Final Scores ---\n"
            for name, score in self.scores.items():
                final_message += f"- {name}: {score} points\n"
            
            messagebox.showinfo("Game Over!", final_message, parent=self)
            
            if messagebox.askyesno("Save Log", "ゲームログを保存しますか？", parent=self):
                self._save_log()

            self.quit()
            self.destroy()
            return

        # ラウンドごとのスコア表示
        summary_message = f"Winner of this round is {winner.name}!\n\nRound Score: +{round_score} points for {winner.name}\n\n--- Total Scores ---\n"
        for name, score in self.scores.items():
            summary_message += f"- {name}: {score} points\n"

        # 勝者のインデックスを取得
        winner_index = self.game.players.index(winner)

        play_again = messagebox.askyesno("Round Over", f"{summary_message}\nPlay again?")
        if play_again:
            if messagebox.askyesno("Save Log", "このラウンドのログを保存しますか？", parent=self):
                self._save_log()
            self.game_over_flag = False # ゲームを再開するのでフラグをリセット
            self.restart_game(is_first_game=False, start_player_index=winner_index)
        else:
            if messagebox.askyesno("Save Log", "ゲームログを保存しますか？", parent=self):
                self._save_log()
            self.destroy() # quit()ではなくdestroy()を呼び出してウィンドウを閉じる

    def quit(self):
        """アプリケーションを終了する"""
        # ログ保存の確認を追加
        if self.game and messagebox.askyesno("Confirm Quit", "ゲームログを保存しますか？", parent=self):
            self._save_log()

        self._cancel_all_after_jobs()
        super().quit()

    def _handle_cpu_turn(self):
        """CPUのターンを自動で処理する"""
        # ゲーム終了処理中はCPUのターンを動かさない
        if self.game_over_flag:
            return

        # 前のプレイヤーがWILD_DRAW_FOURを出した場合のチャレンジ判定
        top_card = self.game.get_top_card()
        cpu_player = self.game.get_current_player()
        if top_card.type == "WILD_DRAW_FOUR" and self.game.is_challenge_possible:
            # CPUがチャレンジしない場合、ドロー4の効果を適用
            if not (random.random() < self.challenge_probability):
                self.game.is_challenge_possible = False
                self.add_log(f"{cpu_player.name} does not challenge. Draws 4 cards.", "draw")
                self.game.draw_cards_for_player(cpu_player, 4)
                self.game.next_turn() # ターンをスキップ
                self.update_gui()
                return

            self.game.is_challenge_possible = False # チャレンジ機会は一度きり

            # GUIで設定された確率でチャレンジ
            if random.random() < self.challenge_probability:
                self.add_log(f"{cpu_player.name} challenges!", "special")
                self.stats["challenges"]["total_considered"] += 1
                previous_player_index = (self.game.current_player_index - self.game.game_direction + len(self.game.players)) % len(self.game.players)
                previous_player = self.game.players[previous_player_index]

                if self.game.can_challenge(previous_player): # チャレンジ成功
                    self.add_log(f"Challenge successful! {previous_player.name} draws 4.", "challenge_success")
                    self.game.draw_cards_for_player(previous_player, 4)
                    # ターンはCPUのまま
                    self.stats["challenges"]["success"] += 1
                else: # チャレンジ失敗
                    self.add_log(f"Challenge failed! {cpu_player.name} draws 6.", "challenge_fail")
                    self.game.draw_cards_for_player(cpu_player, 6)
                    self.game.next_turn() # CPUはターンをスキップ
                    self.stats["challenges"]["fail"] += 1
                self.update_gui()
                return # チャレンジの結果、ターンが変わる可能性があるので一旦終了

        cpu = self.game.get_current_player()
        if not cpu.is_cpu or self.game.check_winner():
            return

        self.add_log(f"{cpu.name}'s turn...", "info")
        
        # 思考中メッセージを表示
        self.add_log(f"{cpu.name} is thinking...", "info")
        self.update_idletasks() # GUIを即時更新
        self._schedule_after(500, lambda: None) # 0.5秒の思考時間を表現

        # --- 戦略的なカード選択 ---
        playable_cards = [c for c in cpu.hand if self.game.is_playable(c)]

        card_to_play = None
        # --- 戦略的なカード選択ロジック ---
        if playable_cards:
            next_player_index = (self.game.current_player_index + self.game.game_direction) % len(self.game.players)
            next_player = self.game.players[next_player_index]
            
            # 1. 次のプレイヤーがUNO(手札1枚)の場合、ドローカードを最優先
            if len(next_player.hand) == 1:
                draw_cards = [c for c in playable_cards if c.type in ["WILD_DRAW_FOUR", "DRAW_TWO"]]
                if draw_cards:
                    # WILD_DRAW_FOURを優先
                    card_to_play = next((c for c in draw_cards if c.type == "WILD_DRAW_FOUR"), draw_cards[0])

            # 2. 上記以外で、次のプレイヤーの手札が少ない場合、攻撃カードを優先
            if not card_to_play and len(next_player.hand) <= 3:
                attack_cards = [c for c in playable_cards if c.type in ["DRAW_TWO", "WILD_DRAW_FOUR", "SKIP", "REVERSE"]]
                if attack_cards:
                    # WILD_DRAW_FOURは最後の手段として選択肢に入れる
                    non_wd4 = [c for c in attack_cards if c.type != "WILD_DRAW_FOUR"]
                    card_to_play = random.choice(non_wd4) if non_wd4 else random.choice(attack_cards)

            # 3. 通常のカード選択
            if not card_to_play:
                # ワイルドカードとWILD_DRAW_FOURを避ける（温存する）
                non_wild_cards = [c for c in playable_cards if c.color != "WILD"]
                if non_wild_cards:
                    # 手札に最も多い色のカードを優先して出す
                    hand_colors = [c.color for c in cpu.hand if c.color != "WILD"]
                    if hand_colors:
                        most_common_color = max(set(hand_colors), key=hand_colors.count)
                        cards_of_common_color = [c for c in non_wild_cards if c.color == most_common_color and c.type != "WILD_DRAW_FOUR"]
                        if cards_of_common_color:
                            # 同じ色の中で点数が高いものから出す
                            card_to_play = max(cards_of_common_color, key=lambda c: UnoConfig.CARD_SCORES.get(c.type, 0))

                    # 最も多い色のカードが出せない場合、出せるカードの中から点数が高いものを出す
                    if not card_to_play:
                        # WILD_DRAW_FOUR以外のカードで点数が最も高いものを出す
                        non_wd4_cards = [c for c in non_wild_cards if c.type != "WILD_DRAW_FOUR"]
                        if non_wd4_cards:
                            card_to_play = max(non_wd4_cards, key=lambda c: UnoConfig.CARD_SCORES.get(c.type, 0))
                        else: # 数字カードや通常のアクションカードがない場合
                            card_to_play = random.choice(non_wild_cards)

                else:
                    # ワイルドカードしか出せない場合、ランダムに選択
                    card_to_play = random.choice(playable_cards)

        # 4. プレイするカードがある場合
        if card_to_play:
            # UNO宣言が必要かチェック
            if len(cpu.hand) == 2:
                self.uno_declared = True
                self.add_log(f"{cpu.name} declared UNO!", "special")
                # CPUのUNO宣言はログに表示するだけで、ポップアップは不要
                # messagebox.showinfo("UNO!", f"{cpu.name} declared UNO!", parent=self)

            # ワイルドカードの場合、色を選択
            chosen_color = None
            if card_to_play.color == "WILD":
                # 手札（プレイするカードを除く）で最も多い色を選択
                other_cards = [c for c in cpu.hand if c != card_to_play]
                colors_in_hand = [c.color for c in other_cards if c.color != "WILD"]
                if colors_in_hand:
                    chosen_color = max(set(colors_in_hand), key=colors_in_hand.count)
                else:
                    chosen_color = random.choice(UnoConfig.COLORS)
                self.add_log(f"{cpu.name} chose {chosen_color}.", "special")

            # カードをプレイ（アニメーション付き）
            self.on_card_click(card_to_play, chosen_color_override=chosen_color) # CPUが選択した色を渡す

        # 5. プレイするカードがない場合
        else:
            self.add_log(f"{cpu.name} has no playable cards, drawing...", "draw")
            drawn_card = self.game.draw_card_for_current_player()
            if drawn_card:
                self.add_log(f"{cpu.name} drew a {drawn_card.color} {drawn_card.type}.", "draw")
                # 引いたカードがプレイ可能か
                if self.game.is_playable(drawn_card):
                    self.add_log(f"{cpu.name} plays the drawn card.", "play")
                    # 引いたカードがワイルドの場合、色を選択する
                    chosen_color = None
                    if drawn_card.color == "WILD":
                        other_cards = [c for c in cpu.hand if c != drawn_card]
                        colors_in_hand = [c.color for c in other_cards if c.color != "WILD"]
                        if colors_in_hand:
                            chosen_color = max(set(colors_in_hand), key=colors_in_hand.count)
                        else:
                            chosen_color = random.choice(UnoConfig.COLORS)
                    self._schedule_after(500, lambda: self.on_card_click(drawn_card, chosen_color_override=chosen_color)) # 少し待ってから出す
                else:
                    self.add_log(f"{cpu.name} passes.", "info")
                    self.game.next_turn()
                    self.update_gui()
            else: # 山札が空
                self.add_log(f"{cpu.name} passes.")
                self.game.next_turn()
                self.update_gui()

    def _animate_play_card(self, card_widget, card, chosen_color_override):
        """カードプレイのアニメーション"""
        card_widget.lift()
        
        # 画面中央の捨て札の位置を計算
        target_x = self.discard_pile_label.winfo_x() + self.table_frame.winfo_x()
        target_y = self.discard_pile_label.winfo_y() + self.table_frame.winfo_y()

        start_x = card_widget.winfo_x() + self.player_frame.winfo_x()
        start_y = card_widget.winfo_y() + self.player_frame.winfo_y()

        # アニメーション用のカードラベルを作成
        anim_card = tk.Label(self.game_frame)
        self._set_image_to_widget(anim_card, card.image_path, (80, 120))
        anim_card.place(x=start_x, y=start_y)

        # 元のボタンを非表示に
        card_widget.pack_forget()

        total_duration = 250  # アニメーションの総時間 (ミリ秒)
        steps = 25            # アニメーションのステップ数
        delay = total_duration // steps # 各ステップの遅延

        def move_step(step):
            if step <= steps:
                progress = step / steps
                # イーズアウト効果 (最初は速く、最後はゆっくり)
                ease_progress = 1 - (1 - progress) ** 3
                new_x = start_x + (target_x - start_x) * ease_progress
                new_y = start_y + (target_y - start_y) * ease_progress
                anim_card.place(x=new_x, y=new_y)
                self._schedule_after(delay, lambda: move_step(step + 1))
            else:
                anim_card.destroy()
                self._process_play_card(card, chosen_color_override)

        move_step(1)

    def _animate_draw_card(self):
        """カードを引くアニメーション"""
        start_x = self.draw_pile_button.winfo_x() + self.table_frame.winfo_x()
        start_y = self.draw_pile_button.winfo_y() + self.table_frame.winfo_y()

        target_x = self.player_frame.winfo_x() + self.player_frame.winfo_width()
        target_y = self.player_frame.winfo_y()

        anim_card = tk.Label(self.game_frame)
        self._set_image_to_widget(anim_card, "images/CARD_BACK.png", (80, 120))
        anim_card.place(x=start_x, y=start_y)
        anim_card.lift()

        total_duration = 250
        steps = 25
        delay = total_duration // steps

        def move_step(step):
            if step <= steps:
                progress = step / steps
                ease_progress = 1 - (1 - progress) ** 3
                new_x = start_x + (target_x - start_x) * ease_progress
                new_y = start_y + (target_y - start_y) * ease_progress
                anim_card.place(x=new_x, y=new_y)
                self._schedule_after(delay, lambda: move_step(step + 1))
            else:
                anim_card.destroy()
                self._process_draw_card() # 実際のドロー処理

        move_step(1)

    def _save_log(self):
        """ゲームログをファイルに保存する"""
        # ゲームが始まっていない場合は何もしない
        if not self.game:
            messagebox.showwarning("Save Log", "No game log to save yet.", parent=self)
            return

        log_content = self.log_text.get("1.0", tk.END)
        if not log_content.strip():
            messagebox.showwarning("Save Log", "Log is empty.", parent=self)
            return

        file_path = filedialog.asksaveasfilename(
            defaultextension=".log",
            filetypes=[("Log files", "*.log"), ("Text files", "*.txt"), ("All files", "*.*")],
            title="Save Game Log As..."
        )

        if file_path:
            try:
                with open(file_path, "w", encoding="utf-8") as f:
                    f.write(log_content)
                messagebox.showinfo("Save Log", f"Log successfully saved to:\n{file_path}", parent=self)
            except Exception as e:
                messagebox.showerror("Save Log Error", f"Failed to save log file:\n{e}", parent=self)

    def _show_rules(self):
        """ゲームのルールをメッセージボックスで表示する"""
        rules_jp = """
        ** UNO ゲームルール **

        【目的】
        誰よりも早く手札をすべてなくしたプレイヤーがラウンドの勝者となります。
        誰かが500点に達するまでラウンドを繰り返し、最初に500点に達したプレイヤーが総合優勝です。

        【ゲームの進め方】
        1. 自分の番が来たら、捨て札の一番上のカードと「色」か「数字/記号」が同じカードを手札から出します。
        2. 出せるカードがない場合は、山札からカードを1枚引きます。
        3. 引いたカードが出せる場合はその場で出すことができます。出せない（または出したくない）場合は「Pass Turn」ボタンでターンを終了します。

        【特殊カード】
        - スキップ: 次のプレイヤーの番を1回飛ばします。
        - リバース: プレイの順番を逆にします。(2人プレイの場合はスキップと同じ効果です)
        - ドロー2: 次のプレイヤーはカードを2枚引き、その番は休みになります。
        - ワイルド: 好きな色を宣言できます。どのカードの上にも出せます。
        - ワイルド・ドロー4: 好きな色を宣言でき、次のプレイヤーは4枚引きます。手札に場と同じ色のカードがない場合にしか出せません。疑わしい場合、次のプレイヤーは「チャレンジ」できます。

        【チャレンジ】
        「ワイルド・ドロー4」が出された直後のプレイヤーだけが「チャレンジ」を宣言できます。

        - チャレンジ成功 (相手の反則だった場合):
          「ワイルド・ドロー4」を出したプレイヤーの手札に、場の色と同じ色のカード(数字または記号カード)があった場合、チャレンジ成功です。ペナルティとして、反則したプレイヤーが4枚引きます。チャレンジしたあなたは、そのまま自分のターンを開始します。

        - チャレンジ失敗 (相手は反則していなかった場合):
          相手の手札に場の色と同じ色のカードがなかった場合、チャレンジ失敗です。ペナルティとして、チャレンジしたあなたが通常より多い6枚(ドロー4 + ペナルティ2枚)を引き、さらにあなたのターンはスキップされます。

        【UNO!】
        - 手札が残り2枚の状態でカードを出し、残り1枚になるときには「UNO!」ボタンを押して宣言しなければなりません。
        - 宣言を忘れると、ペナルティとしてカードを2枚引くことになります。
        """
        messagebox.showinfo("ゲームルール", rules_jp, parent=self)

    def _show_statistics(self):
        """ゲームの統計情報を新しいウィンドウで表示する"""
        if not self.stats:
            messagebox.showinfo("Statistics", "No game in progress. Start a new game to see statistics.", parent=self)
            return
        stats_win = tk.Toplevel(self)
        stats_win.title("Game Statistics")
        stats_win.geometry("400x500")
        stats_win.transient(self)
        stats_win.grab_set()

        main_frame = tk.Frame(stats_win, padx=10, pady=10)
        main_frame.pack(fill=tk.BOTH, expand=True)

        # --- 勝利数 ---
        wins_frame = tk.LabelFrame(main_frame, text="Total Wins", padx=10, pady=10)
        wins_frame.pack(fill=tk.X, pady=5)
        total_rounds = self.stats.get("total_rounds", 0)
        for name, wins in self.stats["wins"].items():
            win_rate = (wins / total_rounds * 100) if total_rounds > 0 else 0
            tk.Label(wins_frame, text=f"{name}: {wins} wins ({win_rate:.1f}%)").pack(anchor="w")

        if total_rounds > 0:
            tk.Label(wins_frame, text=f"\nTotal Rounds: {total_rounds}", font=("Arial", 8, "italic")).pack(anchor="e")


        # --- ドロー回数 ---
        draws_frame = tk.LabelFrame(main_frame, text="Cards Drawn (This Round)", padx=10, pady=10)
        draws_frame.pack(fill=tk.X, pady=5)
        for name, draws in self.stats["draws"].items():
            tk.Label(draws_frame, text=f"{name}: {draws}").pack(anchor="w")

        # --- チャレンジ回数 ---
        challenge_frame = tk.LabelFrame(main_frame, text="Challenges (This Round)", padx=10, pady=10)
        challenge_frame.pack(fill=tk.X, pady=5)
        tk.Label(challenge_frame, text=f"Success: {self.stats['challenges']['success']}").pack(anchor="w")
        tk.Label(challenge_frame, text=f"Fail: {self.stats['challenges']['fail']}").pack(anchor="w")

        # --- カードプレイ回数 ---
        cards_frame = tk.LabelFrame(main_frame, text="Cards Played (This Round)", padx=10, pady=10)
        cards_frame.pack(fill=tk.BOTH, expand=True, pady=5)
        
        text_area = tk.Text(cards_frame, wrap=tk.WORD, font=("Arial", 9))
        scrollbar = tk.Scrollbar(cards_frame, command=text_area.yview)
        text_area.config(yscrollcommand=scrollbar.set)
        text_area.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        sorted_cards = sorted(self.stats["cards_played"].items(), key=lambda item: item[1], reverse=True)
        for card, count in sorted_cards:
            if count > 0:
                text_area.insert(tk.END, f"{card.replace('_', ' ')}: {count}\n")
        text_area.config(state=tk.DISABLED)

    def _ask_for_color(self):
        """ワイルドカードの色を選択させるダイアログ"""
        # シンプルなダイアログの代わりに、カスタムウィンドウを作成
        dialog = tk.Toplevel(self, bg=THEMES[self.current_theme.get()]["bg"])
        dialog.title("Choose a color")
        dialog.transient(self) # 親ウィンドウの上に表示
        dialog.grab_set()      # モーダルにする
        dialog.resizable(False, False) # サイズ変更不可に

        chosen_color = tk.StringVar()

        def on_color_select(color):
            chosen_color.set(color)
            dialog.destroy()
        
        # ボタンのスタイルを改善
        color_map = {'RED': '#FF5555', 'YELLOW': '#FFAA00', 'GREEN': '#55AA55', 'BLUE': '#5555FF'}
        colors = UnoConfig.COLORS
        button_frame = tk.Frame(dialog, pady=10, padx=10, bg=THEMES[self.current_theme.get()]["bg"])
        button_frame.pack()
        for color in colors:
            btn = tk.Button(button_frame, text=color, bg=color_map[color], 
                            command=lambda c=color: on_color_select(c),
                            font=("Arial", 10, "bold"), fg="white", width=8, relief=tk.RAISED, borderwidth=2)
            btn.pack(side=tk.LEFT, padx=5, pady=5)
        
        # --- ダイアログを捨て札の上に配置 ---
        self.update_idletasks() # メインウィンドウの配置を確定
        dialog.update_idletasks() # ダイアログのサイズを確定

        dialog_width = dialog.winfo_width()
        dialog_height = dialog.winfo_height()

        # 捨て札ラベルの中心座標を基準にする
        discard_x = self.discard_pile_label.winfo_rootx() + self.discard_pile_label.winfo_width() // 2
        discard_y = self.discard_pile_label.winfo_rooty()

        x = discard_x - (dialog_width // 2)
        y = discard_y - dialog_height - 15 # 15px上に配置
        dialog.geometry(f"+{x}+{y}")
        
        self.wait_window(dialog) # ダイアログが閉じるまで待つ
        return chosen_color.get()
        
class SetupDialog(tk.Toplevel):
    """ゲーム開始前にプレイヤー情報を設定するダイアログ"""
    def __init__(self, master):
        super().__init__(master)
        self.title("Game Setup")
        self.geometry("400x450")
        self.protocol("WM_DELETE_WINDOW", self._on_close)
        self.transient(master)
        self.grab_set()

        self.player_names = None
        self._name_entries = []
        self._cpu_vars = []

        # 人数入力部分
        count_frame = tk.Frame(self, pady=10)
        count_frame.pack()
        tk.Label(count_frame, text="Number of Players (2-6):").pack(side=tk.LEFT)
        self.num_players_var = tk.StringVar(value="2")
        num_entry = tk.Entry(count_frame, textvariable=self.num_players_var, width=5)
        num_entry.pack(side=tk.LEFT)
        tk.Button(count_frame, text="Set", command=self._create_name_entries).pack(side=tk.LEFT, padx=5)

        # 名前入力部分
        self.names_frame = tk.Frame(self, pady=5)
        self.names_frame.pack()

        # チャレンジ確率設定部分
        challenge_frame = tk.LabelFrame(self, text="CPU Settings", padx=10, pady=10)
        challenge_frame.pack(pady=10, padx=10, fill="x")
        
        tk.Label(challenge_frame, text="Challenge Probability (%):").pack(anchor="w")
        self.challenge_prob_var = tk.IntVar(value=30)
        self.challenge_scale = tk.Scale(challenge_frame, from_=0, to=100, orient=tk.HORIZONTAL, variable=self.challenge_prob_var)
        self.challenge_scale.pack(fill="x", expand=True)


        # 開始ボタン
        self.start_button = tk.Button(self, text="Start Game", command=self._start_game, state=tk.DISABLED)
        self.start_button.pack(pady=20)

        self._create_name_entries() # 初期状態で2人分表示

    def _create_name_entries(self):
        try:
            num = int(self.num_players_var.get())
            if not 2 <= num <= 6:
                messagebox.showerror("Invalid Number", "Please enter a number between 2 and 6.", parent=self)
                return
        except ValueError:
            messagebox.showerror("Invalid Input", "Please enter a valid number.", parent=self)
            return

        for widget in self.names_frame.winfo_children():
            widget.destroy()
        self._name_entries.clear()
        self._cpu_vars.clear()

        for i in range(num):
            tk.Label(self.names_frame, text=f"Player {i+1}:").grid(row=i, column=0, padx=5, pady=2, sticky="w")
            entry = tk.Entry(self.names_frame, width=30)
            entry.insert(0, f"Player {i+1}")
            entry.grid(row=i, column=1, padx=5, pady=2)
            self._name_entries.append(entry)

            is_cpu_var = tk.BooleanVar()
            cpu_check = tk.Checkbutton(self.names_frame, text="CPU", variable=is_cpu_var)
            cpu_check.grid(row=i, column=2, padx=5)
            self._cpu_vars.append(is_cpu_var)
        
        self.start_button.config(state=tk.NORMAL)

    def _start_game(self):
        names = [entry.get().strip() for entry in self._name_entries]
        is_cpus = [var.get() for var in self._cpu_vars]
        if any(not name for name in names):
            messagebox.showwarning("Missing Name", "All players must have a name.", parent=self)
            return
        
        self.game_settings = {
            "player_info": list(zip(names, is_cpus)),
            "challenge_probability": self.challenge_prob_var.get() / 100.0
        }
        self.destroy()

    def _on_close(self):
        self.game_settings = None
        self.destroy()

if __name__ == "__main__":
    # 最初にメインウィンドウを起動し、メニューからゲームを開始する
    app = UnoApp()
    app.mainloop()
