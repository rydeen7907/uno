import os
import random
import json
import datetime
import tkinter as tk
from tkinter import messagebox, simpledialog, filedialog, ttk
from PIL import Image, ImageTk, ImageDraw, ImageFont
from collections import namedtuple
import re

# Matplotlibをインポート。Tkinterにグラフを埋め込むために必要。
try:
    import matplotlib as mpl
    from matplotlib.figure import Figure
    from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg

    # 日本語フォントの文字化け対策
    # 使用可能な日本語フォントをシステムから探して設定する
    font_candidates = [
        'Yu Gothic', 'Meiryo', 'MS Gothic',  # Windows
        'Hiragino Sans', 'Hiragino Kaku Gothic ProN',  # macOS
        'Noto Sans CJK JP', 'IPAexGothic'  # Linux
    ]
    mpl.rcParams['font.sans-serif'] = font_candidates
    mpl.rcParams['axes.unicode_minus'] = False  # マイナス記号の文字化けを防ぐ
except ImportError:
    messagebox.showerror("ライブラリ不足", "Matplotlibがインストールされていません。\nコマンドプロンプトで `pip install matplotlib` を実行してください。")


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
        self.title("UNO ゲーム")
        self.geometry("1200x700") # 横幅を広げる
        
        self.game = None # ゲームインスタンスは後から作成
        self.card_images = {} # 画像オブジェクトを保持するための辞書
        self.original_player_info = None
        self.player_can_only_pass = False # カードを引いた直後かどうかを管理するフラグ
        self.uno_declared = False # 現在のプレイヤーがUNOと宣言したか
        self.game_over_flag = False # ゲーム終了処理中かどうかを管理するフラグ
        self.is_paused = False # メッセージボックス表示中など、ゲームを一時停止するフラグ
        self.drawn_card_to_play = None # 山札から引いてすぐに出せるカードを一時的に保持
        self.info_label_job = None # 情報ラベルを元に戻すためのafterジョブID
        self.deco_image_photo_left = None # 装飾画像用のPhotoImageオブジェクト (左)
        self.deco_image_path_left = None # 装飾画像のパスを保持 (左)
        self.deco_image_photo_right = None # 装飾画像用のPhotoImageオブジェクト (右)
        self.deco_image_path_right = None # 装飾画像のパスを保持 (右)
        self.scores = {}

        self._is_quitting = False # アプリケーション終了中フラグ
        self.bind('<Escape>', lambda event: self.quit()) # Escキーで終了
        self.stats = None
        self._opponent_widgets = {} # 相手プレイヤーのウィジェットを保持
        self._player_card_widgets = [] # 自分の手札ウィジェットを保持
        self._after_jobs = [] # afterのジョブIDを管理するリスト        
        self._wd4_timeout_job = None # Wild Draw 4のタイムアウト監視用

        self._setup_gui()
        self.deiconify() # すべての準備ができたらウィンドウを表示

    def _setup_gui(self):
        """GUIウィジェットをセットアップする"""
        # --- メインレイアウト ---
        self.main_frame = tk.Frame(self)
        self.main_frame.pack(fill=tk.BOTH, expand=True)

        # --- メニューバー ---
        menu_bar = tk.Menu(self)
        self.config(menu=menu_bar)
        
        game_menu = tk.Menu(menu_bar, tearoff=0)
        menu_bar.add_cascade(label="ゲーム", menu=game_menu)
        game_menu.add_command(label="新しいゲーム", command=self._setup_new_game)
        game_menu.add_separator()
        image_menu = tk.Menu(game_menu, tearoff=0)
        game_menu.add_cascade(label="画像設定", menu=image_menu)
        image_menu.add_command(label="中央・左の画像を設定", command=lambda: self._set_decoration_image('center_left'))
        image_menu.add_command(label="中央・右の画像を設定", command=lambda: self._set_decoration_image('center_right'))
        game_menu.add_command(label="ワンポイント画像を削除", command=self._remove_all_decoration_images)
        game_menu.add_separator()
        game_menu.add_command(label="ログを保存", command=self._save_log)
        game_menu.add_separator()
        game_menu.add_command(label="終了", command=self.quit)
        
        # 統計メニュー
        stats_menu = tk.Menu(menu_bar, tearoff=0)
        menu_bar.add_cascade(label="統計", menu=stats_menu)
        stats_menu.add_command(label="現在のゲームの統計", command=self._show_statistics)
        stats_menu.add_command(label="過去の統計を読み込む", command=self._load_and_show_statistics)
        
        # Helpメニュー
        help_menu = tk.Menu(menu_bar, tearoff=0)
        menu_bar.add_cascade(label="ヘルプ", menu=help_menu)
        help_menu.add_command(label="ルール", command=self._show_rules)
        
        # --- 右側のログエリアを先に配置して幅を固定 ---
        log_frame = tk.Frame(self.main_frame, width=250)
        log_frame.pack(side=tk.RIGHT, fill=tk.Y, padx=(0, 10), pady=10)
        log_frame.pack_propagate(False)

        # --- 左側のゲームフレームを配置 ---
        self.game_frame = tk.Frame(self.main_frame)
        self.game_frame.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=10, pady=10)

        # --- ログエリア ---
        self.log_label = tk.Label(log_frame, text="ゲームログ", font=("Arial", 12, "bold"))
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
        center_area_frame = tk.Frame(self.game_frame)
        # placeレイアウトを使うために高さを指定
        center_area_frame.pack(pady=20, fill=tk.X, expand=False, ipady=100)

        # 山札と捨て札のフレームを中央に配置
        self.table_frame = tk.Frame(center_area_frame)
        self.table_frame.place(relx=0.5, rely=0.5, anchor='center')

        # 装飾画像用のラベル (左：山札側)
        self.deco_label_left = tk.Label(center_area_frame)
        self.deco_label_left.place(relx=0.15, rely=0.5, anchor="c")

        # 装飾画像用のラベル (右：捨て札側)
        self.deco_label_right = tk.Label(center_area_frame)
        self.deco_label_right.place(relx=0.85, rely=0.5, anchor="c")

        # 山札
        self.draw_pile_button = tk.Button(self.table_frame, command=self.on_draw_pile_click)
        self.draw_pile_button.pack(side=tk.LEFT, padx=20)

        # 捨て札
        self.discard_pile_label = tk.Label(self.table_frame)
        self.discard_pile_label.pack(side=tk.LEFT, padx=20)

        # --- 中央と下部の間のスペーサー ---
        # このフレームが余分な垂直スペースを吸収する
        spacer_frame = tk.Frame(self.game_frame)
        spacer_frame.pack(side=tk.TOP, fill=tk.BOTH, expand=True)

        # --- 下部ウィジェット (下から順にpackしていく) ---
        self.info_frame = tk.Frame(self.game_frame)
        self.info_frame.pack(side=tk.BOTTOM, pady=10)
        
        # gridレイアウトに変更して、複数行の情報を表示できるようにする
        self.info_frame.columnconfigure(1, weight=1)

        self.info_label_prefix = tk.Label(self.info_frame, text="現在の色: ", font=("Arial", 14))
        self.info_label_prefix.grid(row=0, column=0, sticky="w")
        self.info_label_color = tk.Label(self.info_frame, text="", font=("Arial", 14, "bold"))
        self.info_label_color.grid(row=0, column=1, sticky="w")
        # 一時的なメッセージ表示用のラベル
        self.temp_info_label = tk.Label(self.info_frame, text="", font=("Arial", 12, "italic"), fg="blue")
        self.temp_info_label.grid(row=1, column=0, columnspan=2, sticky="w")

        # パス、UNO、ソートボタンを配置するフレーム (下部ボタンエリア)
        bottom_button_frame = tk.Frame(self.game_frame)
        bottom_button_frame.pack(side=tk.BOTTOM, pady=5, fill=tk.X, ipady=30)

        # ボタンを中央に配置するためのサブフレーム
        button_sub_frame = tk.Frame(bottom_button_frame)
        button_sub_frame.place(relx=0.5, rely=0.5, anchor='center')

        # ボタンを作成
        self.pass_button = tk.Button(button_sub_frame, text=" パス ", font=("Arial", 14, "bold"), command=self.on_pass_click, state=tk.DISABLED)
        self.uno_button = tk.Button(button_sub_frame, text=" UNO! ", font=("Arial", 14, "bold"), bg="aquamarine", command=self.on_uno_click, state=tk.DISABLED)
        self.sort_button = tk.Button(button_sub_frame, text="手札をソート", command=self.on_sort_click)
        
        # ボタンを配置
        self.pass_button.pack(side=tk.LEFT, padx=10)
        self.uno_button.pack(side=tk.LEFT, padx=10)
        self.sort_button.pack(side=tk.LEFT, padx=10)

        # 自分の名前ラベル
        self.my_name_label = tk.Label(self.game_frame, text="", font=("Arial", 12, "bold"))
        self.my_name_label.pack(side=tk.BOTTOM)

        # 手札用のスクロール可能なコンテナ
        hand_container = tk.Frame(self.game_frame)
        hand_container.pack(side=tk.BOTTOM, fill=tk.X, pady=10, ipady=20)
        hand_canvas = tk.Canvas(hand_container, height=180, highlightthickness=0)
        hand_scrollbar = tk.Scrollbar(hand_container, orient=tk.HORIZONTAL, command=hand_canvas.xview)
        self.player_frame = tk.Frame(hand_canvas) # 実際のカードボタンはこのフレームに
        hand_canvas.configure(xscrollcommand=hand_scrollbar.set)
        hand_canvas.create_window((0, 0), window=self.player_frame, anchor="nw")
        hand_scrollbar.pack(side=tk.BOTTOM, fill=tk.X)
        hand_canvas.pack(side=tk.LEFT, fill=tk.X, expand=True)
        self.hand_canvas = hand_canvas # 後でscrollregionを更新するために保持

        # update_guiを呼び出す前にウィジェットを初期化
        self.update_gui()

    def _set_decoration_image(self, side):
        """装飾用の画像を選択して設定する (左右別々)"""
        title_map = {
            'center_left': "中央・左のワンポイント画像を選択",
            'center_right': "中央・右のワンポイント画像を選択",
        }
        file_path = filedialog.askopenfilename(
            title=title_map.get(side, "ワンポイント画像を選択"),
            filetypes=[("Image Files", "*.png *.jpg *.jpeg *.gif *.bmp"), ("All files", "*.*")]
        )
        if not file_path:
            return

        try:
            img = Image.open(file_path)
            img.thumbnail((120, 120), Image.LANCZOS) # 最大サイズを120x120に制限
            photo = ImageTk.PhotoImage(img)

            if side == 'center_left':
                self.deco_image_path_left = file_path
                self.deco_image_photo_left = photo
                self.deco_label_left.config(image=self.deco_image_photo_left)
            elif side == 'center_right':
                self.deco_image_path_right = file_path
                self.deco_image_photo_right = photo
                self.deco_label_right.config(image=self.deco_image_photo_right)

        except Exception as e:
            messagebox.showerror("画像エラー", f"画像の読み込みに失敗しました:\n{e}", parent=self)

    def _remove_all_decoration_images(self):
        """すべての装飾画像を削除する"""
        self.deco_image_path_left = None
        self.deco_image_photo_left = None
        self.deco_label_left.config(image='')
        self.deco_image_path_right = None
        self.deco_image_photo_right = None
        self.deco_label_right.config(image='')

    def add_log(self, message, tag=None):
        """Adds a message to the game log."""
        # アプリケーション終了中は処理を中断
        if self._is_quitting:
            return
        # ウィジェットが破棄された後に呼び出された場合のエラーを防ぐ
        if not self.log_text.winfo_exists():
            return

        self.log_text.config(state=tk.NORMAL)
        self.log_text.insert(tk.END, message + "\n", tag)
        self.log_text.config(state=tk.DISABLED)
        self.log_text.see(tk.END)

    def _show_messagebox(self, msg_type, title, message, **kwargs):
        """
        ゲームを一時停止して安全にメッセージボックスを表示するラッパー関数。
        msg_type: 'info', 'warning', 'error', 'askyesno'
        """
        self.is_paused = True
        try:
            parent = kwargs.get('parent', self)
            if msg_type == 'info':
                return messagebox.showinfo(title, message, parent=parent)
            elif msg_type == 'warning':
                return messagebox.showwarning(title, message, parent=parent)
            elif msg_type == 'error':
                return messagebox.showerror(title, message, parent=parent)
            elif msg_type == 'askyesno':
                return messagebox.askyesno(title, message, parent=parent)
            else:
                # 未知のタイプの場合は通常のshowinfoを呼ぶ
                return messagebox.showinfo(title, message, parent=parent)
        finally:
            self.is_paused = False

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
            self.info_label_prefix.config(text="｢ゲーム｣メニューから｢新しいゲーム｣を選択してください。", font=("Arial", 18, "italic"), fg="red")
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
        color_map = {'RED': '#FF5555', 'YELLOW': '#FFAA00', 'GREEN': '#55AA55', 'BLUE': '#5555FF'}
        current_color_str = self.game.current_color
        display_color = color_map.get(current_color_str, "black")
        self.info_label_prefix.config(text="現在の色: ")
        self.info_label_color.config(text=current_color_str, fg=display_color)

        # 一時メッセージが表示されていないことを確認
        if not self.drawn_card_to_play:
            self.temp_info_label.config(text="")

        # パスボタンの状態を更新
        if self.player_can_only_pass:
            self.pass_button.config(state=tk.NORMAL)
        else:
            self.pass_button.config(state=tk.DISABLED)

        # UNOボタンの状態を更新
        # 手札が2枚の時は、カードを引いた直後でもUNO宣言ができるようにする
        if len(current_player.hand) == 2:
            self.uno_button.config(state=tk.NORMAL)
        else:
            self.uno_button.config(state=tk.DISABLED)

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
            score_text = f"{player.name} ({self.scores.get(player.name, 0)} 点)"
            
            # 次のプレイヤーをハイライト
            is_next_player = (i == 0)
            name_color = "gold" if is_next_player else "black"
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
                # 相手のカードは常に裏面を表示
                self._set_image_to_widget(card_label, "images/CARD_BACK.png", (40, 60))
                card_label.place(x=i * 10, y=0) # 10ピクセルずつずらして重ねる

        # 現在のプレイヤーの手札
        my_score_text = f"あなたの手札 ({current_player.name} - {self.scores.get(current_player.name, 0)} 点)"
        # 現在のプレイヤーをハイライト
        self.my_name_label.config(text=my_score_text, fg="gold")
        
        # 自分の手札ウィジェットを再利用
        num_cards = len(current_player.hand)
        num_widgets = len(self._player_card_widgets)

        for i in range(num_cards, num_widgets):
            # フレームごとに破棄する
            self._player_card_widgets.pop()["frame"].destroy()

        for i in range(num_widgets, num_cards):
            # カードボタンを配置するためのフレームを作成
            card_frame = tk.Frame(self.player_frame)
            card_frame.pack(side=tk.LEFT, padx=2)
            card_button = tk.Button(card_frame, relief=tk.RAISED, borderwidth=2)
            card_button.pack()
            # ボタンとそれを囲むフレームを辞書としてリストに保持  
            self._player_card_widgets.append({"frame": card_frame, "button": card_button})

        # --- 推奨カードの特定 ---
        recommended_card = None
        if not current_player.is_cpu:
            playable_cards = [c for c in current_player.hand if self.game.is_playable(c)]
            recommended_card = self._get_strategic_card(current_player, playable_cards)

        for i, card in enumerate(current_player.hand):
            widgets = self._player_card_widgets[i]
            button = widgets["button"]
            frame = widgets["frame"]
            
            button.config(command=lambda c=card: self.on_card_click(c))
            self._set_image_to_widget(button, card.image_path, (100, 150))
            # 推奨カードをハイライト
            if card == recommended_card:
                frame.config(bg="gold")
                button.pack_configure(padx=3, pady=3)
            else:
                frame.config(bg=self.player_frame.cget("bg")) # 背景色を親フレームに合わせる
                button.pack_configure(padx=0, pady=0)
        self.player_frame.update_idletasks()
        self.hand_canvas.config(scrollregion=self.hand_canvas.bbox("all"))

        # 勝敗判定
        winner = self.game.check_winner()
        if winner:
            self._handle_game_over(winner)
            # _handle_game_over内で askyesno を呼び出すため、ここでは何もしない
            return # GUI更新を一度停止
        
        # CPUのターン処理
        if current_player.is_cpu and not self.game.check_winner() and not self.is_paused:
            # 人間のプレイヤーがGUIの更新を見れるように少し待つ
            self._schedule_after(1000, self._handle_cpu_turn)

    def _initialize_stats(self, player_info):
        """統計情報を初期化する"""
        if not player_info:
            return None
        stats = {
            "total_rounds": 0,
            "cards_played_total": {},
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
             stats["cards_played_total"][card_key] = 0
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
        # self.cget("bg") は 'systembuttonface' のようなPillowが解釈できない値を返すことがあるため、
        # Tkinterの標準的な背景色である '#F0F0F0' をハードコードする。
        bg_color = "#F0F0F0"
        final_img = Image.new("RGB", size, bg_color)
        final_img.paste(card_img, (0, 0), card_img)

        return final_img

    def on_card_click(self, card, chosen_color_override=None):
        """手札のカードがクリックされたときの処理"""
        # アニメーションのためにカードの元の位置を取得
        original_widget = None
        for w in self._player_card_widgets:
            button = w["button"]
            # Note: This is a simplistic way to find the widget. It might not be robust
            # if multiple identical cards are in hand, but for animation it's acceptable.
            if button.cget("image") == self.card_images.get(f"{card.image_path}_100x150"):
                original_widget = w["frame"] # アニメーションの対象は外側のフレーム
                break
        
        if original_widget:
            self._animate_play_card(original_widget, card, chosen_color_override)
        else: # アニメーションなしのフォールバック
            self._process_play_card(card, chosen_color_override)

    def _process_play_card(self, card, chosen_color_override=None, is_from_draw=False, is_replay=False):
        player = self.game.get_current_player()

        # カードを引いた直後で、引いたカード以外を出そうとした場合
        if self.player_can_only_pass and card != self.drawn_card_to_play:
            self._show_messagebox("info", "情報", "すでにカードを引いています。パスしてください。")
            return
        
        if not self.game.is_playable(card):
            # 引いたカードが出せないと誤認されるケースへの対応
            if card == self.drawn_card_to_play:
                pass # 引いたカードはis_playableチェックを通過しているはずなので、そのまま進める
            self._show_messagebox("warning", "無効なプレイ", "そのカードは出せません！")
            return

        chosen_color = chosen_color_override
        is_winning_move = len(player.hand) == 1 and card in player.hand

        if card.color == "WILD" and chosen_color is None:
            # 勝利する手でない場合のみ、色を選択させる
            if not is_winning_move:
                chosen_color = self._ask_for_color()
                if not chosen_color: return # キャンセルされた場合

        is_going_to_uno = len(player.hand) == 2

        # ログ：カードプレイ
        self.add_log(f"{player.name} が {card.color} の {card.type} を出しました。", "play")

        # 統計：カードプレイ回数を記録
        card_key = f"{card.color}_{card.type}"
        self.stats["cards_played"][card_key] = self.stats["cards_played"].get(card_key, 0) + 1

        # --- チャレンジロジック ---
        # WILD_DRAW_FOURがプレイされた場合の特別な処理
        if card.type == "WILD_DRAW_FOUR":
            # 無限ループ防止のためのタイムアウトを設定
            if self._wd4_timeout_job:
                self.after_cancel(self._wd4_timeout_job)
            # タイムアウトは人間プレイヤーの応答を待つため、長めに設定するか、ダイアログ中は不要になる
            self._wd4_timeout_job = self._schedule_after(15000, self._handle_wd4_timeout) # 15秒後にタイムアウト処理

            self.game.is_challenge_possible = True # 次のプレイヤーがチャレンジ可能になる

            # ターンを進めて、次のプレイヤー(人間orCPU)のアクションを待つ
            self.game.play_card(player, card, chosen_color)
            self.update_gui()

            # カードをプレイした結果、勝者が決まった場合はチャレンジ処理をスキップ
            if self.game.check_winner():
                # update_guiが_handle_game_overを呼び出すので、ここでは何もしない
                return

            challenger = self.game.get_current_player()

            # 次のプレイヤーが人間の場合、ダイアログでチャレンジを確認
            if not challenger.is_cpu:
                previous_player_index = (self.game.current_player_index - self.game.game_direction + len(self.game.players)) % len(self.game.players)
                previous_player = self.game.players[previous_player_index]

                do_challenge = self._show_messagebox(
                    "askyesno",
                    "チャレンジしますか？",
                    f"{previous_player.name} が WILD DRAW FOUR を出しました。チャレンジしますか？",
                    parent=self
                )

                if do_challenge:
                    # チャレンジ処理の中で is_challenge_possible が False にされる
                    self._handle_challenge(challenger, previous_player)
                else:
                    # チャレンジしない場合
                    self.add_log(f"{challenger.name} はチャレンジしませんでした。4枚引きます。", "draw")
                    self.game.draw_cards_for_player(challenger, 4)
                    self.game.next_turn() # ターンをスキップ
                    self.game.is_challenge_possible = False

                    self.update_gui()

                # タイムアウトをキャンセル
                if self._wd4_timeout_job:
                    self.after_cancel(self._wd4_timeout_job)
                    self._wd4_timeout_job = None
                return

            # 次のプレイヤーがCPUの場合のみ、チャレンジ判断を自動で促す
            next_player = self.game.get_current_player()
            if next_player.is_cpu:
                self._schedule_after(1500, self._handle_cpu_turn) # CPUの思考時間を少し長く

        # --- 通常のカードプレイ ---
        # カードをプレイ
        drew_player = self.game.play_card(player, card, chosen_color) # drew_playerにはカードを引いたプレイヤー(player) or Noneが入る
        if True: # play_cardが成功した場合は常にこのブロックを実行する
            # ペナルティチェック：残り1枚になるのにUNO宣言を忘れた場合
            if is_going_to_uno and not self.uno_declared:
                self._show_messagebox("warning", "ペナルティ！", f"{player.name} はUNOの宣言を忘れました！ 2枚引きます。")
                self.add_log(f"{player.name} はUNO宣言を忘れ、2枚引きます。", "penalty")
                self.game.draw_cards_for_player(player, 2)
            
            # 次のターンのためにUNO宣言状態をリセット
            if drew_player:
                self.add_log(f"{drew_player.name} は2枚引き、ターンがスキップされます。", "draw")

            self.uno_declared = False
            self.player_can_only_pass = False
            self.drawn_card_to_play = None # プレイしたのでリセット
            self.update_gui()
            # 正常に処理が完了したのでタイムアウトをキャンセル
            if self._wd4_timeout_job:
                self.after_cancel(self._wd4_timeout_job)
                self._wd4_timeout_job = None
        else:
            # このルートは通常通らないはず
            self._show_messagebox("error", "エラー", "予期せぬエラーが発生しました。")

    def on_draw_pile_click(self):
        """山札がクリックされたときの処理"""
        if self.player_can_only_pass:
            self._show_messagebox("info", "情報", "このターンではすでにカードを引いています。")
            return
        
        # ドローアニメーション
        self._animate_draw_card()

    def _process_draw_card(self):
        """カードを引く実際の処理"""
        drawn_card = self.game.draw_card_for_current_player()
        player_name = self.game.get_current_player().name
        self.add_log(f"{player_name} がカードを1枚引きました。", "draw")
        # 統計：ドロー回数を記録
        if self.stats:
            self.stats["draws"][player_name] = self.stats["draws"].get(player_name, 0) + 1
        if not drawn_card:
            self._show_messagebox("warning", "山札が空です", "山札が空です！")
            return

        # 引いたカードを手札に加えた状態でGUIを一度更新し、UNOボタンなどを正しい状態にする
        self.update_gui()

        # 引いたカードがプレイ可能かチェック
        self.player_can_only_pass = True
        
        if self.game.is_playable(drawn_card):
            self.drawn_card_to_play = drawn_card
            self.add_log(f"引いたカード ({drawn_card.color} {drawn_card.type}) は出すことができます。", "special")
            self._show_temp_info("引いたカードはプレイ可能です。カードを出すか、パスしてください。")
        else:
            self.drawn_card_to_play = None
            self.add_log("引いたカードは出せません。パスしてください。", "info")
            self._show_temp_info("引いたカードは出せません。パスしてください。")
        
        self.update_gui()

    def _show_temp_info(self, message):
        """情報ラベルに一時的なメッセージを表示する"""
        if self.info_label_job:
            self.after_cancel(self.info_label_job)

        self.temp_info_label.config(text=message)
        self.info_label_job = self._schedule_after(4000, lambda: self.temp_info_label.config(text="")) # 4秒後にメッセージをクリア

    def on_pass_click(self):
        """パスボタンがクリックされたときの処理"""
        if not self.player_can_only_pass:
            return
        # 次のターンのために状態をリセット
        self.drawn_card_to_play = None
        self.player_can_only_pass = False
        self.uno_declared = False
        self.add_log(f"{self.game.get_current_player().name} がパスしました。", "info")
        self.game.next_turn()
        self.update_gui()

    def on_uno_click(self):
        """UNOボタンがクリックされたときの処理"""
        self.uno_declared = True
        player_name = self.game.get_current_player().name
        self.add_log(f"{player_name} がUNOと宣言しました！", "special")
        self._show_messagebox("info", "UNO!", f"{player_name} がUNOと宣言しました！")
        self.update_gui()
    
    def _handle_challenge(self, challenger, previous_player):
        """チャレンジ処理の共通ロジック"""
        self.add_log(f"{challenger.name} がチャレンジ！", "special")
        if self.stats:
            self.stats["challenges"]["total_considered"] += 1

        if self.game.can_challenge(previous_player): # チャレンジ成功
            self._show_messagebox("info", "チャレンジ成功！", f"{previous_player.name} のプレイは無効でした！ {previous_player.name} は4枚引きます。")
            if self.stats:
                self.stats["challenges"]["success"] += 1
            self.add_log(f"チャレンジ成功！ {previous_player.name} は4枚引きます。", "challenge_success")
            self.game.draw_cards_for_player(previous_player, 4)
            # ターンはチャレンジしたプレイヤー(自分)のまま
        else: # チャレンジ失敗
            self._show_messagebox("info", "チャレンジ失敗！", f"{previous_player.name} のプレイは有効でした！ {challenger.name} は6枚引きます。")
            if self.stats:
                self.stats["challenges"]["fail"] += 1
            self.add_log(f"チャレンジ失敗！ {challenger.name} は6枚引きます。", "challenge_fail")
            self.game.draw_cards_for_player(challenger, 6)
            self.game.next_turn() # チャレンジャーのターンをスキップして次のプレイヤーへ

        # チャレンジの機会は終了
        self.game.is_challenge_possible = False

        # 正常に処理が完了したのでタイムアウトをキャンセル
        if self._wd4_timeout_job:
            self.after_cancel(self._wd4_timeout_job)
            self._wd4_timeout_job = None

        self.update_gui()

        # 次のプレイヤーがCPUならターンを進める
        if self.game.get_current_player().is_cpu and not self.is_paused:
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
            self.add_log("\n--- ゲームを再開します ---", "winner")
        
        self.game = Game(self.original_player_info, start_player_index=start_player_index)        
        # ラウンドごとの統計をリセット
        if self.stats:
            for key in self.stats["cards_played"]:
                self.stats["cards_played"][key] = 0
            for name in self.stats["draws"]:
                self.stats["draws"][name] = 0
        self.player_can_only_pass = False
        self.drawn_card_to_play = None
        self.uno_declared = False
        if is_first_game:
            self.add_log("--- ゲーム開始！ ---", "winner")
        self.add_log(f"最初のカードは {self.game.get_top_card().color} の {self.game.get_top_card().type} です。", "info")
        self.update_gui()

    def _handle_wd4_timeout(self):
        """Wild Draw 4 処理のタイムアウトを処理する"""
        self._wd4_timeout_job = None # ジョブIDをクリア
        self.add_log("エラー: Wild Draw 4 の処理がタイムアウトしました。ラウンドをリセットします。", "penalty")
        self._show_messagebox("error", "処理タイムアウト", "Wild Draw 4 の処理中に問題が発生したため、現在のラウンドをリセットします。")

        # すべての保留中のジョブをキャンセル
        self._cancel_all_after_jobs()

        # 現在のラウンドの開始プレイヤーを特定
        # (単純化のため、現在のラウンドの勝者が次のラウンドの開始プレイヤーになるルールを利用し、
        # タイムアウト時はプレイヤー0から再開する)
        # より正確には、各ラウンドの開始プレイヤーを記録しておく必要がある
        start_player_index = 0 # とりあえず0番目のプレイヤーから

        # ゲームをリスタート
        self.restart_game(is_first_game=False, start_player_index=start_player_index)

    def _handle_game_over(self, winner):
        """ゲーム終了時のスコア計算と表示、再戦の確認を行う"""
        if self.game_over_flag: # すでにゲーム終了処理が走っている場合は何もしない
            return

        # --- バグ修正: WD4であがった場合にチャレンジ状態が残る問題の対策 ---
        # ゲーム終了が確定した時点で、チャレンジ関連の状態をすべてリセットする
        self.game.is_challenge_possible = False
        if self._wd4_timeout_job:
            self.after_cancel(self._wd4_timeout_job)
            self._wd4_timeout_job = None
        # ----------------------------------------------------------------

        self.game_over_flag = True # ゲーム終了フラグを立てる
        if self.stats:
            self.stats["total_rounds"] += 1
        self.add_log(f"--- 勝者は {winner.name} です！ ---", "winner")

        # ラウンドのカードプレイ回数を累計に加算
        if self.stats:
            for card_key, count in self.stats["cards_played"].items():
                if count > 0:
                    self.stats["cards_played_total"][card_key] = self.stats["cards_played_total"].get(card_key, 0) + count

        # スコア計算とログ表示
        round_score = 0
        self.add_log("--- 残りの手札の点数 ---", "info")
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

        # ラウンドごとのスコア表示
        summary_message = f"このラウンドの勝者は {winner.name} です！\n\nラウンドスコア: {winner.name} に +{round_score} 点\n\n--- 合計スコア ---\n"
        for name, score in self.scores.items():
            summary_message += f"- {name}: {score} 点\n"

        # 総合優勝者のチェック (500点以上)
        is_overall_winner = self.scores[winner.name] >= 500
        if is_overall_winner:
            summary_message += f"\n総合優勝おめでとうございます、{winner.name}！"
            dialog_title = "ゲーム終了！"
            play_again_prompt = "\n\n新しいゲームを始めますか？"
        else:
            dialog_title = "ラウンド終了"
            play_again_prompt = "\n次のラウンドに進みますか？"

        # 勝者のインデックスを取得
        winner_index = self.game.players.index(winner)

        # 統計グラフを表示
        self._show_statistics_graph(is_overall_winner)

        play_again = self._show_messagebox("askyesno", dialog_title, f"{summary_message}{play_again_prompt}")
        if play_again:
            # 次のラウンドに進むので、ここでは保存しない
            self.game_over_flag = False # ゲームを再開するのでフラグをリセット
            if is_overall_winner:
                # 総合優勝の場合は、スコアをリセットして全く新しいゲームを開始
                self._setup_new_game()
            else:
                # 次のラウンドへ
                self.restart_game(is_first_game=False, start_player_index=winner_index)
        else:
            self._save_game_results() # ゲーム結果を自動保存
            self.destroy() # quit()ではなくdestroy()を呼び出してウィンドウを閉じる

    def quit(self):
        """アプリケーションを終了する"""
        self._is_quitting = True # 終了処理中フラグを立てる
        # ログ保存の確認を追加
        if self.game:
            self._save_game_results()

        self._cancel_all_after_jobs()
        super().quit()

    def _get_strategic_card(self, player, playable_cards):
        """戦略に基づいて最適なカードを選択するロジック"""
        if not playable_cards:
            return None

        # --- 状況分析 ---
        next_player_index = (self.game.current_player_index + self.game.game_direction) % len(self.game.players)
        next_player = self.game.players[next_player_index]
        is_next_player_uno = len(next_player.hand) <= 2

        # --- カードの分類 ---
        draw_fours = [c for c in playable_cards if c.type == "WILD_DRAW_FOUR"]
        draw_twos = [c for c in playable_cards if c.type == "DRAW_TWO"]
        skips = [c for c in playable_cards if c.type == "SKIP"]
        reverses = [c for c in playable_cards if c.type == "REVERSE"]
        wilds = [c for c in playable_cards if c.type == "WILD"]
        number_cards = [c for c in playable_cards if c.type in UnoConfig.CARD_TYPES["NUMBER"]]

        # --- 戦略的意思決定 ---
        # 1. 次のプレイヤーがUNOに近い場合、攻撃カードを最優先
        if is_next_player_uno:
            # 合法的に出せるWILD_DRAW_FOURがあれば最優先
            can_play_wd4_legally = not any(c.color == self.game.current_color for c in player.hand)
            if draw_fours and can_play_wd4_legally:
                return draw_fours[0]
            if draw_twos:
                return draw_twos[0]
            if skips:
                return skips[0]
            # 2人プレイのリバースはスキップと同じ
            if reverses and len(self.game.players) == 2:
                return reverses[0]
            # 3人以上の場合、リバースで危険なプレイヤーを回避できるか
            if reverses and len(self.game.players) > 2:
                # リバースした場合の次のプレイヤー
                reversed_next_player_index = (self.game.current_player_index - self.game.game_direction + len(self.game.players)) % len(self.game.players)
                if len(self.game.players[reversed_next_player_index].hand) > 2:
                    return reverses[0] # 安全ならリバース

        # 2. 手札に色の偏りがある場合、その色のカードを出す
        #    特に高得点の数字カードを優先して手放し、点数を減らす
        if number_cards:
            hand_colors = [c.color for c in player.hand if c.color != "WILD"]
            if hand_colors:
                most_common_color = max(set(hand_colors), key=hand_colors.count)
                # 最も多い色の、出せる数字カードを探す
                cards_of_common_color = [c for c in number_cards if c.color == most_common_color]
                if cards_of_common_color:
                    # 最も点数の高い数字カードを返す
                    return max(cards_of_common_color, key=lambda c: UnoConfig.CARD_SCORES.get(c.type, 0))

        # 3. 色を変える必要がある、または有利な場合、WILDカードを使用
        if wilds:
            # 手札に有利な色（最も多い色）があり、現在の色と違うならWILDを使う
            hand_colors = [c.color for c in player.hand if c.color != "WILD"]
            if hand_colors:
                most_common_color = max(set(hand_colors), key=hand_colors.count)
                if most_common_color != self.game.current_color:
                    return wilds[0]

        # 4. 残りのアクションカードを出す
        #    (この時点では、緊急性が低い状況での使用)
        remaining_actions = skips + reverses + draw_twos
        if remaining_actions:
            return random.choice(remaining_actions)

        # 5. 残りの数字カードを出す
        if number_cards:
            return max(number_cards, key=lambda c: UnoConfig.CARD_SCORES.get(c.type, 0))

        # 6. 最終手段として、残っているカード（WILD_DRAW_FOURなど）を出す
        return random.choice(playable_cards)

    def _handle_cpu_turn(self):
        """CPUのターンを自動で処理する"""
        # ゲーム終了処理中や一時停止中はCPUのターンを動かさない
        if self.game_over_flag or self.is_paused:
            return

        # 前のプレイヤーがWILD_DRAW_FOURを出した場合のチャレンジ判定
        top_card = self.game.get_top_card()
        cpu_player = self.game.get_current_player()
        if top_card.type == "WILD_DRAW_FOUR" and self.game.is_challenge_possible:
            self.add_log(f"{cpu_player.name} がチャレンジを検討中... (確率: {int(self.challenge_probability * 100)}%)")
            
            # チャレンジの機会はこの一度きりなので、フラグをすぐに下ろす
            self.game.is_challenge_possible = False

            # 確率に基づいてチャレンジするかどうかを決定
            if random.random() < self.challenge_probability:
                # チャレンジを実行
                previous_player_index = (self.game.current_player_index - self.game.game_direction + len(self.game.players)) % len(self.game.players)
                previous_player = self.game.players[previous_player_index]
                self._handle_challenge(cpu_player, previous_player)
            else:
                # チャレンジしない場合
                self.add_log(f"{cpu_player.name} はチャレンジしませんでした。4枚引きます。", "draw")
                self.game.draw_cards_for_player(cpu_player, 4)
                self.game.next_turn() # ターンをスキップ
                # 正常に処理が完了したのでタイムアウトをキャンセル
                if self._wd4_timeout_job:
                    self.after_cancel(self._wd4_timeout_job)
                    self._wd4_timeout_job = None
                self.update_gui()
                # 次のプレイヤーがCPUならターンを進める
                if self.game.get_current_player().is_cpu and not self.is_paused:
                    self._schedule_after(1000, self._handle_cpu_turn)
            return

        cpu = self.game.get_current_player()
        if not cpu.is_cpu or self.game.check_winner():
            return

        self.add_log(f"{cpu.name} のターン...", "info")
        
        # 思考中メッセージを表示
        self.add_log(f"{cpu.name} は考えています...", "info")
        self.update_idletasks() # GUIを即時更新
        self._schedule_after(500, lambda: None) # 0.5秒の思考時間を表現

        playable_cards = [c for c in cpu.hand if self.game.is_playable(c)]
        card_to_play = self._get_strategic_card(cpu, playable_cards)

        # 4. プレイするカードがある場合
        if card_to_play:
            # UNO宣言が必要かチェック
            if len(cpu.hand) == 2:
                self.uno_declared = True
                self.add_log(f"{cpu.name} がUNOと宣言しました！", "special")
                # CPUのUNO宣言はログに表示するだけで、ポップアップは不要
                # messagebox.showinfo("UNO!", f"{cpu.name} declared UNO!", parent=self)

            # ワイルドカードの場合、色を選択
            chosen_color = None
            if card_to_play.color == "WILD":
                # --- 戦略的な色選択 ---
                colors_in_hand = [c.color for c in cpu.hand if c.color != "WILD"]
                if colors_in_hand:
                    # 手札にある色の候補
                    color_candidates = list(set(colors_in_hand))
                    
                    # 各色の「強さ」を評価する (枚数と高得点カードの存在)
                    color_scores = {}
                    for color in color_candidates:
                        cards_of_color = [c for c in cpu.hand if c.color == color]
                        # 枚数を基本スコアとする
                        score = len(cards_of_color)
                        # 高得点のカード（数字の7,8,9など）があればスコアを少し上げる
                        # これは、それらのカードを早く処理したいという意図
                        score += sum(1 for c in cards_of_color if c.type in ['7', '8', '9'])
                        color_scores[color] = score

                    # 最もスコアの高い色を選択
                    chosen_color = max(color_scores, key=color_scores.get)
                else:
                    # 色付きカードがなければランダムに選択
                    chosen_color = random.choice(UnoConfig.COLORS)

                self.add_log(f"{cpu.name} は {chosen_color} を選択しました。", "special")

            # カードをプレイ（アニメーション付き）
            self.on_card_click(card_to_play, chosen_color_override=chosen_color) # CPUが選択した色を渡す

        # 5. プレイするカードがない場合
        else:
            self.add_log(f"{cpu.name} は出せるカードがないため、1枚引きます...", "draw")
            drawn_card = self.game.draw_card_for_current_player()
            if drawn_card:
                self.add_log(f"{cpu.name} は {drawn_card.color} の {drawn_card.type} を引きました。", "draw")
                # 引いたカードがプレイ可能か
                if self.game.is_playable(drawn_card):
                    self.add_log(f"{cpu.name} は引いたカードを出します。", "play")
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
                    self.add_log(f"{cpu.name} はパスしました。", "info")
                    self.game.next_turn()
                    self.update_gui()
            else: # 山札が空
                self.add_log(f"{cpu.name} はパスしました。")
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
        self._set_image_to_widget(anim_card, card.image_path, (100, 150))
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
        self._set_image_to_widget(anim_card, "images/CARD_BACK.png", (100, 150))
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

    def _save_game_results(self):
        """ゲームのログと統計情報を自動でファイルに保存する"""
        if not self.game:
            return

        timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        
        # --- ログの保存 ---
        log_content = self.log_text.get("1.0", tk.END).strip()
        if log_content:
            log_path = f"uno_log_{timestamp}.log"            
            try:
                with open(log_path, "w", encoding="utf-8") as f:
                    f.write(log_content)
            except Exception as e:
                self.add_log(f"ログファイルの保存に失敗しました: {e}", "penalty")

        # --- 統計の保存 ---
        if self.stats:
            stats_path = f"uno_stats_{timestamp}.txt"
            try:
                with open(stats_path, "w", encoding="utf-8") as f:
                    f.write("--- UNO Game Statistics ---\n\n")
                    
                    # 総合スコア
                    f.write("--- Final Scores ---\n")
                    for name, score in sorted(self.scores.items(), key=lambda item: item[1], reverse=True):
                        f.write(f"- {name}: {score} 点\n")
                    f.write("\n")

                    # 勝利数
                    f.write("--- Total Wins ---\n")
                    total_rounds = self.stats.get("total_rounds", 0)
                    for name, wins in self.stats["wins"].items():
                        win_rate = (wins / total_rounds * 100) if total_rounds > 0 else 0
                        f.write(f"- {name}: {wins} 勝 ({win_rate:.1f}%)\n")
                    f.write(f"\nTotal Rounds: {total_rounds}\n\n")

                    # カードプレイ回数 (全ラウンド合計)
                    f.write("--- Cards Played (All Rounds) ---\n")
                    sorted_cards = sorted(self.stats["cards_played"].items(), key=lambda item: item[1], reverse=True)
                    for card, count in sorted_cards:
                        if count > 0:
                            f.write(f"- {card.replace('_', ' ')}: {count}\n")
            except Exception as e:
                self.add_log(f"統計ファイルの保存に失敗しました: {e}", "penalty")

    def _save_log(self):
        """ゲームログをファイルに保存する"""
        # ゲームが始まっていない場合は何もしない
        if not self.game or not self.log_text.get("1.0", tk.END).strip():
            self._show_messagebox("warning", "ログを保存", "保存するゲームログがありません。")
            return

        log_content = self.log_text.get("1.0", tk.END)
        if not log_content.strip(): # このチェックは重複しているが、念のため残す
            self._show_messagebox("warning", "ログを保存", "ログは空です。")
            return

        file_path = filedialog.asksaveasfilename(
            defaultextension=".log",
            filetypes=[("ログファイル", "*.log"), ("テキストファイル", "*.txt"), ("すべてのファイル", "*.*")],
            title="ゲームログを名前を付けて保存..."
        )

        if file_path:
            try:
                with open(file_path, "w", encoding="utf-8") as f:
                    f.write(log_content)
                self._show_messagebox("info", "ログを保存", f"ログは正常に保存されました:\n{file_path}")
            except Exception as e:
                self._show_messagebox("error", "ログ保存エラー", f"ログファイルの保存に失敗しました:\n{e}")

    def _show_rules(self):
        """ゲームのルールをメッセージボックスで表示する"""
        # messageboxの代わりにToplevelウィンドウを使用してサイズを固定し、可読性を向上させる
        rules_win = tk.Toplevel(self)
        rules_win.title("UNO ゲームルール")
        rules_win.geometry("650x700") # ウィンドウサイズを固定
        rules_win.transient(self) # 親ウィンドウの上に表示
        rules_win.grab_set()      # モーダルにする

        main_frame = tk.Frame(rules_win, padx=10, pady=10)
        main_frame.pack(fill=tk.BOTH, expand=True)

        text_area = tk.Text(main_frame, wrap=tk.WORD, font=("Arial", 10), relief=tk.FLAT, bg=rules_win.cget("bg"))
        scrollbar = tk.Scrollbar(main_frame, command=text_area.yview)
        text_area.config(yscrollcommand=scrollbar.set)
        
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        text_area.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        # タグを設定してテキストを装飾
        text_area.tag_configure("h1", font=("Arial", 14, "bold"), spacing3=10)
        text_area.tag_configure("h2", font=("Arial", 11, "bold"), spacing1=15, spacing3=5)
        text_area.tag_configure("li", lmargin1=20, lmargin2=20) # 箇条書きのインデント
        text_area.tag_configure("red", foreground="#C0392B")

        # ルールテキストとタグを挿入
        rules_content = [
            ("UNO ゲームルール\n", "h1"),
            ("【目的】\n", "h2"),
            ("誰よりも早く手札をすべてなくしたプレイヤーがラウンドの勝者となります。誰かが500点に達するまでラウンドを繰り返し、最初に500点に達したプレイヤーが総合優勝です。\n", "li"),
            ("【ゲームの進め方】\n", "h2"),
            ("1. 自分の番が来たら、捨て札の一番上のカードと「色」か「数字/記号」が同じカードを手札から出します。\n", "li"),
            ("2. 出せるカードがない場合は、山札からカードを1枚引きます。\n", "li"),
            ("3. 引いたカードが出せる場合はその場で出すことができます。出せない（または出したくない）場合は「パス」ボタンでターンを終了します。\n", "li"),
            ("【特殊カード】\n", "h2"),
            ("• スキップ: 次のプレイヤーの番を1回飛ばします。\n", "li"),
            ("• リバース: プレイの順番を逆にします。(2人プレイの場合はスキップと同じ効果です)\n", "li"),
            ("• ドロー2: 次のプレイヤーはカードを2枚引き、その番は休みになります。\n", "li"),
            ("• ワイルド: 好きな色を宣言できます。どのカードの上にも出せます。\n", "li"),
            ("• ワイルド・ドロー4: 好きな色を宣言でき、次のプレイヤーは4枚引きます。手札に場と同じ色のカードがない場合にしか出せません。疑わしい場合、次のプレイヤーは「チャレンジ」ができます。\n", "li"),
            ("【チャレンジ】\n", "h2"),
            ("「ワイルド・ドロー4」が出された直後のプレイヤーだけが「チャレンジ」を宣言できます。\n", "li"),
            ("- チャレンジ成功 (相手の反則だった場合):\n  「ワイルド・ドロー4」を出したプレイヤーの手札に、場の色と同じ色のカードがあった場合、チャレンジ成功です。ペナルティとして、反則したプレイヤーが4枚引きます。チャレンジしたあなたは、そのまま自分のターンを開始します。\n", "li"),
            ("- チャレンジ失敗 (相手は反則していなかった場合):\n  相手の手札に場の色と同じ色のカードがなかった場合、チャレンジ失敗です。ペナルティとして、チャレンジしたあなたが通常より多い6枚(ドロー4 + ペナルティ2枚)を引き、さらにあなたのターンはスキップされます。\n", "li"),
            ("【UNO!】\n", "h2"),
            ("手札が残り2枚の状態でカードを出し、残り1枚になるときには「UNO!」ボタンを押して宣言しなければなりません。\n", "li"),
            ("宣言を忘れると、ペナルティとしてカードを2枚引くことになります。\n", ("li", "red")),
        ]

        for text, tag in rules_content:
            text_area.insert(tk.END, text, tag)

        text_area.config(state=tk.DISABLED) # 編集不可にする

        # 閉じるボタン
        close_button = tk.Button(main_frame, text="閉じる", command=rules_win.destroy)
        # text_areaとscrollbarの上に配置するため、packの後に配置
        close_button.pack(pady=(10, 0))

    def _parse_stats_data(self, content):
        """統計テキストを解析して辞書形式のデータに変換する"""
        data = {"scores": {}, "wins": {}, "cards": {}}

        # スコアの解析
        score_section = re.search(r"--- Final Scores ---\n(.*?)\n\n", content, re.DOTALL)
        if score_section:
            for line in score_section.group(1).split('\n'):
                match = re.match(r"- (.*?): (\d+) 点", line)
                if match:
                    data["scores"][match.group(1)] = int(match.group(2))

        # 勝利数の解析
        wins_section = re.search(r"--- Total Wins ---\n(.*?)\n\n", content, re.DOTALL)
        if wins_section:
            for line in wins_section.group(1).split('\n'):
                match = re.match(r"- (.*?): (\d+) 勝", line)
                if match:
                    data["wins"][match.group(1)] = int(match.group(2))

        # カード使用数の解析
        cards_section = re.search(r"--- Cards Played \(All Rounds\).*\n(.*?)$", content, re.DOTALL)
        if cards_section:
            for line in cards_section.group(1).split('\n'):
                match = re.match(r"- (.*?): (\d+)", line)
                if match:
                    data["cards"][match.group(1)] = int(match.group(2))
        
        return data

    def _load_and_show_statistics(self):
        """過去の統計ファイルを読み込んで表示する"""
        file_path = filedialog.askopenfilename(
            title="過去の統計ファイルを開く",
            filetypes=[("統計ファイル", "*.txt"), ("すべてのファイル", "*.*")],
            initialdir=os.getcwd()
        )
        if not file_path:
            return

        try:
            with open(file_path, "r", encoding="utf-8") as f:
                content = f.read()
            parsed_data = self._parse_stats_data(content)
        except Exception as e:
            messagebox.showerror("読み込みエラー", f"ファイルの読み込みに失敗しました:\n{e}", parent=self)
            return

        # --- 新しいウィンドウとタブの作成 ---
        stats_win = tk.Toplevel(self)
        stats_win.title(f"過去の統計 - {os.path.basename(file_path)}")
        stats_win.geometry("700x600")
        stats_win.transient(self)
        stats_win.grab_set()

        notebook = ttk.Notebook(stats_win)
        notebook.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)

        # --- タブ1: 概要 (元のテキスト) ---
        summary_frame = ttk.Frame(notebook)
        notebook.add(summary_frame, text="概要")
        text_area = tk.Text(summary_frame, wrap=tk.WORD, font=("Arial", 10))
        text_area.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)
        text_area.insert(tk.END, content)
        text_area.config(state=tk.DISABLED)

        # --- タブ2: スコアグラフ ---
        if parsed_data["scores"]:
            score_frame = ttk.Frame(notebook)
            notebook.add(score_frame, text="スコア")
            self._create_bar_chart(score_frame, parsed_data["scores"], "最終スコア", "プレイヤー", "スコア (点)")

        # --- タブ3: 勝利数グラフ ---
        if parsed_data["wins"] and sum(parsed_data["wins"].values()) > 0:
            wins_frame = ttk.Frame(notebook)
            notebook.add(wins_frame, text="勝利数")
            self._create_pie_chart(wins_frame, parsed_data["wins"], "勝利数シェア")

        # --- タブ4: カード使用数グラフ ---
        if parsed_data["cards"]:
            cards_frame = ttk.Frame(notebook)
            notebook.add(cards_frame, text="カード使用数")
            # 上位15件のみ表示
            top_cards = dict(sorted(parsed_data["cards"].items(), key=lambda item: item[1], reverse=True)[:15])
            self._create_bar_chart(cards_frame, top_cards, "カード使用回数 (トップ15)", "カード", "回数", horizontal=True)

    def _create_bar_chart(self, parent_frame, data, title, xlabel, ylabel, horizontal=False):
        """棒グラフを作成してフレームに配置する"""
        fig = Figure(figsize=(6, 5), dpi=100)
        ax = fig.add_subplot(111)

        labels = list(data.keys())
        values = list(data.values())

        if horizontal:
            bars = ax.barh(labels, values, color='skyblue')
            ax.set_xlabel(ylabel)
            ax.set_ylabel(xlabel)
            ax.invert_yaxis() # 降順に表示
            # バーの横に数値を表示
            ax.bar_label(bars, padding=3)
        else:
            bars = ax.bar(labels, values, color='skyblue')
            ax.set_xlabel(xlabel)
            ax.set_ylabel(ylabel)
            # バーの上に数値を表示
            ax.bar_label(bars)

        ax.set_title(title)
        fig.tight_layout()

        canvas = FigureCanvasTkAgg(fig, master=parent_frame)
        canvas.draw()
        canvas.get_tk_widget().pack(fill=tk.BOTH, expand=True)

    def _create_pie_chart(self, parent_frame, data, title):
        """円グラフを作成してフレームに配置する"""
        fig = Figure(figsize=(6, 5), dpi=100)
        ax = fig.add_subplot(111)

        labels = list(data.keys())
        values = list(data.values())

        ax.pie(values, labels=labels, autopct='%1.1f%%', startangle=90)
        ax.axis('equal')  # 円を真円に保つ
        ax.set_title(title)
        fig.tight_layout()

        canvas = FigureCanvasTkAgg(fig, master=parent_frame)
        canvas.draw()
        canvas.get_tk_widget().pack(fill=tk.BOTH, expand=True)

    def _show_statistics(self):
        """ゲームの統計情報を新しいウィンドウで表示する"""
        if not self.stats:
            self._show_messagebox("info", "統計", "ゲームが進行中ではありません。新しいゲームを開始して統計情報を表示してください。")
            return
        stats_win = tk.Toplevel(self)
        stats_win.title("ゲーム統計")
        stats_win.geometry("400x550")
        stats_win.transient(self)
        stats_win.grab_set()

        main_frame = tk.Frame(stats_win, padx=10, pady=10)
        main_frame.pack(fill=tk.BOTH, expand=True)

        # --- 勝利数 ---
        wins_frame = tk.LabelFrame(main_frame, text="合計勝利数", padx=10, pady=10)
        wins_frame.pack(fill=tk.X, pady=5)
        total_rounds = self.stats.get("total_rounds", 0)
        for name, wins in self.stats["wins"].items():
            win_rate = (wins / total_rounds * 100) if total_rounds > 0 else 0
            tk.Label(wins_frame, text=f"{name}: {wins} 勝 ({win_rate:.1f}%)").pack(anchor="w")

        if total_rounds > 0:
            tk.Label(wins_frame, text=f"\n合計ラウンド数: {total_rounds}", font=("Arial", 8, "italic")).pack(anchor="e")

        # --- 平均スコア ---
        avg_score_frame = tk.LabelFrame(main_frame, text="平均獲得スコア (ラウンド毎)", padx=10, pady=10)
        avg_score_frame.pack(fill=tk.X, pady=5)
        if total_rounds > 0:
            for name, total_score in self.scores.items():
                avg_score = total_score / total_rounds
                tk.Label(avg_score_frame, text=f"{name}: {avg_score:.1f} 点").pack(anchor="w")
        else:
            tk.Label(avg_score_frame, text="まだラウンドが終了していません。").pack(anchor="w")


        # --- ドロー回数 ---
        draws_frame = tk.LabelFrame(main_frame, text="カードを引いた回数 (このラウンド)", padx=10, pady=10)
        draws_frame.pack(fill=tk.X, pady=5)
        for name, draws in self.stats["draws"].items():
            tk.Label(draws_frame, text=f"{name}: {draws}").pack(anchor="w")

        # --- チャレンジ回数 ---
        challenge_frame = tk.LabelFrame(main_frame, text="チャレンジ回数 (このラウンド)", padx=10, pady=10)
        challenge_frame.pack(fill=tk.X, pady=5)
        tk.Label(challenge_frame, text=f"成功: {self.stats['challenges']['success']}").pack(anchor="w")
        tk.Label(challenge_frame, text=f"失敗: {self.stats['challenges']['fail']}").pack(anchor="w")

        # --- カードプレイ回数 ---
        cards_frame = tk.LabelFrame(main_frame, text="カード使用回数 (このラウンド)", padx=10, pady=10)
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

    def _show_statistics_graph(self, is_overall_winner):
        """ラウンド終了時に統計グラフを表示する"""
        if not self.stats:
            return

        # --- 新しいウィンドウとタブの作成 ---
        stats_win = tk.Toplevel(self)
        title = "総合結果" if is_overall_winner else f"ラウンド {self.stats['total_rounds']} 終了"
        stats_win.title(title)
        stats_win.geometry("700x600")
        stats_win.transient(self)
        # ゲームを続行できるように grab_set() は使わない

        notebook = ttk.Notebook(stats_win)
        notebook.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)

        # --- タブ1: スコアグラフ ---
        if self.scores:
            score_frame = ttk.Frame(notebook)
            notebook.add(score_frame, text="合計スコア")
            # スコアを降順でソートして表示
            sorted_scores = dict(sorted(self.scores.items(), key=lambda item: item[1], reverse=True))
            self._create_bar_chart(score_frame, sorted_scores, "合計スコア", "プレイヤー", "スコア (点)")

        # --- タブ2: 勝利数グラフ ---
        if self.stats["wins"] and sum(self.stats["wins"].values()) > 0:
            wins_frame = ttk.Frame(notebook)
            notebook.add(wins_frame, text="勝利数")
            self._create_pie_chart(wins_frame, self.stats["wins"], "勝利数シェア")

        # --- タブ3: カード使用数グラフ ---
        if self.stats["cards_played_total"]:
            cards_frame = ttk.Frame(notebook)
            notebook.add(cards_frame, text="カード使用数 (累計)")
            # 上位15件のみ表示
            top_cards = {
                k: v for k, v in sorted(
                    self.stats["cards_played_total"].items(), key=lambda item: item[1], reverse=True
                ) if v > 0
            }
            if top_cards:
                self._create_bar_chart(cards_frame, dict(list(top_cards.items())[:15]), "カード使用回数 (トップ15)", "カード", "回数", horizontal=True)
            else:
                tk.Label(cards_frame, text="まだカードがプレイされていません。").pack(pady=20)


    def _update_stats_for_round(self, winner):
        """ラウンド終了時に統計情報を更新する"""
        if not self.stats:
            return

        self.stats["total_rounds"] += 1
        self.stats["wins"][winner.name] += 1

        # ラウンドごとの統計をリセット
        for name in self.stats["draws"]:
            self.stats["draws"][name] = 0
        self.stats["challenges"]["success"] = 0
        self.stats["challenges"]["fail"] = 0
        self.stats["challenges"]["total_considered"] = 0

    def _ask_for_color(self):
        """ワイルドカードの色を選択させるダイアログ"""
        # シンプルなダイアログの代わりに、カスタムウィンドウを作成
        dialog = tk.Toplevel(self, bg="#F0F0F0")
        dialog.title("色を選択")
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
        button_frame = tk.Frame(dialog, pady=10, padx=10, bg="#F0F0F0")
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
        self.title("ゲーム設定")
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
        tk.Label(count_frame, text="プレイヤー数 (2-6):").pack(side=tk.LEFT)
        self.num_players_var = tk.StringVar(value="2")
        num_entry = tk.Entry(count_frame, textvariable=self.num_players_var, width=5)
        num_entry.pack(side=tk.LEFT)
        tk.Button(count_frame, text="設定", command=self._create_name_entries).pack(side=tk.LEFT, padx=5)

        # 名前入力部分
        self.names_frame = tk.Frame(self, pady=5)
        self.names_frame.pack()

        # チャレンジ確率設定部分
        challenge_frame = tk.LabelFrame(self, text="CPU設定", padx=10, pady=10)
        challenge_frame.pack(pady=10, padx=10, fill="x")
        
        tk.Label(challenge_frame, text="チャレンジする確率 (%):").pack(anchor="w")
        self.challenge_prob_var = tk.IntVar(value=30)
        self.challenge_scale = tk.Scale(challenge_frame, from_=0, to=100, orient=tk.HORIZONTAL, variable=self.challenge_prob_var)
        self.challenge_scale.pack(fill="x", expand=True)


        # 開始ボタン
        self.start_button = tk.Button(self, text="ゲーム開始", command=self._start_game, state=tk.DISABLED)
        self.start_button.pack(pady=20)

        self._create_name_entries() # 初期状態で2人分表示

    def _create_name_entries(self):
        try:
            num = int(self.num_players_var.get())
            if not 2 <= num <= 6:
                messagebox.showerror("無効な人数", "2から6の間の数字を入力してください。", parent=self)
                return
        except ValueError:
            messagebox.showerror("無効な入力", "有効な数字を入力してください。", parent=self)
            return

        for widget in self.names_frame.winfo_children():
            widget.destroy()
        self._name_entries.clear()
        self._cpu_vars.clear()

        for i in range(num):
            tk.Label(self.names_frame, text=f"プレイヤー {i+1}:").grid(row=i, column=0, padx=5, pady=2, sticky="w")
            entry = tk.Entry(self.names_frame, width=30)
            entry.insert(0, f"プレイヤー {i+1}")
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
            messagebox.showwarning("名前がありません", "すべてのプレイヤーに名前を入力してください。", parent=self)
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