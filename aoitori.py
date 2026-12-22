"""青鳥（Group03）第5回共通ベース。起動は python aoitori.py。"""
import os
import random
import sys
from collections import deque
from dataclasses import dataclass, field

import pygame as pg

os.chdir(os.path.dirname(os.path.abspath(__file__)))

SIZE = (1280, 720)
TILE = 40
SPEED = 180
BOARD = (
    "################################",
    "#.........#..........#.........#",
    "#...0.....#.....1....#....2....#",
    "#.........#..........#.........#",
    "#.==..==..#.==...==..#.==...==.#",
    "#.........#..........#.........#",
    "#.==..==..#.==...==..#.==...==.#",
    "#.........#..........#.........#",
    "####..#########..#########..####",
    "#..............................#",
    "#..............................#",
    "#.S..........................X.#",
    "#........H............G........#",
    "#..............................#",
    "################################",
)
WHITE = "#e2e8e6"
MINT = "#96e7d2"
GOLD = "#edc68c"


def cell(x: int, y: int) -> pg.Rect:
    """マップ座標を、上部の表示欄を考慮した画面座標に変換。"""
    return pg.Rect(x * TILE, 60 + y * TILE, TILE, TILE)


@dataclass(frozen=True)
class MapData:
    """壁、調査位置、出現位置をまとめたマップ情報。"""
    rows: tuple[str, ...]
    walls: tuple[pg.Rect, ...]
    points: dict[str, pg.Rect]
    spawn: tuple[int, int]
    enemy_spawn: tuple[int, int]


def base_map(rows: tuple[str, ...] = BOARD) -> MapData:
    """0～2は調査点。Hは隠れ場所、Xは出口、Gは敵の初期位置。"""
    cells = [(symbol, cell(x, y)) for y, row in enumerate(rows)
             for x, symbol in enumerate(row)]
    marks = {s: r for s, r in cells if s in "012HXSG"}
    walls = tuple(r for s, r in cells if s in "#=012HX")
    return MapData(rows, walls, {k: marks[k] for k in "012HX"},
                   marks["S"].center, marks["G"].center)


@dataclass(frozen=True)
class FrameInput:
    """1回の更新に渡す経過秒数と操作。"""
    dt: float
    direction: pg.Vector2
    action: str = ""
    click: tuple[int, int] | None = None


@dataclass
class GameState:
    """共通部で管理する1プレイ分の状態。"""
    pos: pg.Vector2
    enemy: tuple[int, int]
    code: str
    scene: str = "field"
    target: str = ""
    found: set[int] = field(default_factory=set)
    hidden: bool = False
    chasing: bool = False
    typed: str = ""


def body(pos: pg.Vector2) -> pg.Rect:
    """主人公の中心から衝突判定用の矩形を作る。"""
    rect = pg.Rect(0, 0, 24, 24)
    rect.center = round(pos.x), round(pos.y)
    return rect


def resolve_wall(pos: pg.Vector2, delta: pg.Vector2, world: MapData) -> pg.Vector2:
    """軸別に押し戻し、壁に沿った移動を許可する。"""
    result = pos.copy()
    for axis in (0, 1):
        result[axis] += delta[axis]
        box = body(result)
        for i in box.collidelistall(world.walls):
            wall = world.walls[i]
            if axis == 0:
                if delta.x > 0:
                    box.right = wall.left
                else:
                    box.left = wall.right
                result.x = box.centerx
            else:
                if delta.y > 0:
                    box.bottom = wall.top
                else:
                    box.top = wall.bottom
                result.y = box.centery
    return result


def move_player(pos: pg.Vector2, frame: FrameInput, world: MapData) -> pg.Vector2:
    """斜めも一定速。処理落ち時の移動量を制限する。"""
    if not frame.direction.length_squared():
        return pos
    delta = frame.direction.normalize() * SPEED * min(frame.dt, 0.05)
    return resolve_wall(pos, delta, world)


def near_target(pos: pg.Vector2, world: MapData) -> str:
    """壁越しの操作を避け、上下左右で隣接した対象のみ選択する。"""
    zone = body(pos).inflate(40, 40)
    options = []
    for key, rect in world.points.items():
        dx, dy = pos - rect.center
        if zone.colliderect(rect) and min(abs(dx), abs(dy)) < 20:
            options.append((dx * dx + dy * dy, "HX012".index(key), key))
    return min(options)[2] if options else ""


def label(screen: pg.Surface, text: str, xy: tuple[int, int],
          color: str = WHITE, size: int = 24) -> None:
    """追加フォント不要のテスト表示。"""
    if size not in FONTS:
        FONTS[size] = pg.font.Font(None, size)
    screen.blit(FONTS[size].render(text, True, color), xy)


FONTS: dict[int, pg.font.Font] = {}


def draw_base(screen: pg.Surface, world: MapData) -> None:
    """共通のテスト用フロア。Aが差し替えられる。"""
    for y, row in enumerate(world.rows):
        for x, ch in enumerate(row):
            r = cell(x, y)
            screen.fill("#19252f" if y < 8 else "#202e38", r)
            if ch == "#":
                screen.fill("#394b56", r)
                screen.fill("#50636c", (r.x, r.y, 40, 3))
            elif ch == "=":
                pg.draw.rect(screen, "#776454", r.inflate(-2, -9), border_radius=3)
                screen.fill("#a68a6c", (r.x+2, r.y+5, 36, 3))
            elif ch in "012HX":
                col = GOLD if ch in "012" else MINT
                pg.draw.rect(screen, col, r.inflate(-4, -4), 2, 6)
                label(screen, {"0":"1", "1":"2", "2":"3"}.get(ch, ch),
                      (r.x+13, r.y+10), col, 28)
    for x, title in [(70, "01   LECTURE"), (504, "02   LIBRARY"), (941, "03   LAB")]:
        label(screen, title, (x, 109), "#a0afb4", 21)


# 担当A　橘田（マップ・視界）
# ===== A : CampusMap ==========================================
class CampusMap:
    """図書館棟前から4階へ。階段部分を入口の2マスに縮約する。"""

    ROWS = (
        "################################",
        "#.........#..........#.........#",
        "#..==.==..#....==....#..==.==..#",
        "#.........#..==..==..#.........#",
        "#..==.==...........=....==.2=..#",
        "#...........=..................#",
        "#..==.==..#..==..==..#..==.==..#",
        "#.........#....1=....#.........#",
        "###..######..........#####..####",
        "#..H.................==0=......#",
        "#......G....................X..#",
        "##################..############",
        "#..............................#",
        "#.S............................#",
        "################################",
    )
    ENTRANCE_ROW = 11

    def build_map(self) -> MapData:
        """背景と当たり判定を同じ文字列から作る。"""
        return base_map(self.ROWS)

    def draw_field(self, screen: pg.Surface, world: MapData,
                   pos: pg.Vector2, layer: str) -> None:
        """入口を通るまで館内を隠し、明るい窓で進行方向を示す。"""
        if layer != "floor":
            return
        outside = pos.y >= cell(0, self.ENTRANCE_ROW).bottom
        for y, row in enumerate(world.rows):
            if outside and y < self.ENTRANCE_ROW:
                continue
            for x, symbol in enumerate(row):
                rect = cell(x, y)
                color = "#303941" if y <= self.ENTRANCE_ROW else "#202932"
                screen.fill(color, rect)
                pg.draw.rect(screen, "#283138", rect, 1)
                if symbol == "#":
                    screen.fill("#111921", rect)
                    screen.fill("#536069", (rect.x, rect.y, TILE, 4))
                elif symbol == "=":
                    self._furniture(screen, rect, 12 <= x <= 19 or x < 10)
                elif symbol in "012HX":
                    ink = GOLD if symbol in "012" else MINT
                    pg.draw.rect(screen, "#101820", rect)
                    pg.draw.rect(screen, ink, rect.inflate(-4, -4), 2, 5)
                    mark = {"0": "1", "1": "2", "2": "3"}.get(symbol, symbol)
                    label(screen, mark, (rect.x + 13, rect.y + 11), ink, 28)

        if outside:
            self._outside(screen)
        else:
            for x, name in [(56, "STACKS"), (480, "CROSSING CIRCLE"),
                            (900, "READING ROOM")]:
                label(screen, name, (x, 73), WHITE, 21)
            label(screen, "DESK", (845, 411), GOLD, 18)
            label(screen, "EXIT", (1150, 511), MINT, 18)
        label(screen, "BUS STOP   /   LAST BUS DEPARTED", (50, 511), WHITE, 19)
        label(screen, "LIBRARY  >", (595, 511), GOLD, 20)
        for x in (18, 19):
            step = cell(x, self.ENTRANCE_ROW)
            screen.fill("#887859", step)
            for dy in range(0, TILE, 10):
                screen.fill(GOLD, (step.x, step.y + dy, TILE, 2))

    @staticmethod
    def _furniture(screen: pg.Surface, rect: pg.Rect, shelf: bool) -> None:
        """書架の背表紙と閲覧机を描き分ける。"""
        x, y = rect.topleft
        screen.fill("#151a20", rect)
        screen.fill("#756351", rect.inflate(-2, -6))
        if shelf:
            for i, color in enumerate(("#393d49", "#956756", "#506366", "#a6987e")):
                screen.fill(color, (x + 3 + i * 9, y + 7, 7, 23))
        else:
            screen.fill("#c8bfa9", (x + 7, y + 9, 14, 18))
            screen.fill("#413c37", (x + 24, y + 10, 9, 5))

    @staticmethod
    def _outside(screen: pg.Surface) -> None:
        """閉館後の窓だけに灯りが残る導入。"""
        screen.fill("#0c121a", (0, 60, SIZE[0], 440))
        label(screen, "HACHIOJI   /   AFTER HOURS", (66, 130), "#95a5b2", 22)
        label(screen, "The library is closed. Why are the lights on?",
              (64, 165), WHITE, 38)
        for x in range(0, SIZE[0], 80):
            lit = x in (720, 800)
            screen.fill("#423d34" if lit else "#17212b", (x, 290, 78, 204))
            screen.fill(GOLD if lit else "#293743", (x + 6, 299, 66, 132))
            screen.fill("#121b23", (x + 37, 299, 4, 132))
        label(screen, "LIBRARY   /   4F", (695, 452), WHITE, 24)

    def toggle_hide(self, key: str, pressed: bool, hidden: bool) -> bool:
        """隠れ場所で操作した場合だけ状態を反転する。"""
        return not hidden if key == "H" and pressed else hidden


# 担当B　竹内（こうかとんの移動・追跡）
# ===== B : KokatonAI ==========================================
class KokatonAI:
    """仮実装。敵は出現せず、初期位置のみ保持する。"""

    def draw_enemy(self, screen: pg.Surface, enemy: tuple[int, int]) -> None:
        """敵の位置に画像を描くための差し込み口。"""
        pass

    def can_see(self, world: MapData, enemy: tuple[int, int],
                pos: pg.Vector2, hidden: bool) -> bool:
        """視認判定。共通版では常に未発見とする。"""
        return False

    def step_enemy(self, world: MapData, enemy: tuple[int, int],
                   pos: pg.Vector2, hidden: bool, dt: float) -> tuple[tuple[int, int], bool]:
        """次の敵座標と追跡フラグを返す。"""
        return enemy, self.can_see(world, enemy, pos, hidden)

    def check_catch(self, enemy: tuple[int, int], player: pg.Rect, hidden: bool) -> bool:
        """捕獲判定。共通版では捕まらない。"""
        return False


# 担当C　小林（一人称視点の謎解き）
# ===== C : Investigation ======================================
class Investigation:
    """仮実装。小物の代わりに確認ボタンで桁IDを返す。"""

    def open_search(self, key: str, chasing: bool, hidden: bool) -> bool:
        """安全かつ調査対象のときに調査を許可する。"""
        return key in ("0", "1", "2") and not chasing and not hidden

    def pick_clue(self, key: str, frame: FrameInput) -> int | None:
        """発見した桁の位置を0始まりで返し、未発見ならNoneを返す。"""
        button = pg.Rect(466, 356, 348, 61)
        if frame.action == "enter" or (frame.click and button.collidepoint(frame.click)):
            return int(key)
        return None

    def draw_search(self, screen: pg.Surface, key: str, discovered: bool) -> None:
        """調査番号と仮の取得ボタンを表示する。"""
        label(screen, "TEST   /   INSPECT  0" + str(int(key)+1), (466, 284), GOLD, 34)
        pg.draw.rect(screen, "#244940", (466, 356, 348, 61), border_radius=7)
        text = "Already found    [Enter]" if discovered else "Register clue    [Enter]"
        label(screen, text, (530, 376), MINT)
        label(screen, "Esc   /   Back", (466, 445))


# 担当D　徳田（暗証番号・解錠）
# ===== D : ExitLock ===========================================
class ExitLock:
    """仮実装。正解を047に固定し、入力経路のみ確認する。"""

    def make_code(self, rng: random.Random) -> str:
        """3文字の暗証番号を返す。共通版は先頭ゼロの確認用。"""
        return "047"

    def draw_code(self, screen: pg.Surface, code: str, found: frozenset[int]) -> None:
        """取得済みの位置だけ数字を表示する。"""
        shown = " ".join(c if i in found else "?" for i, c in enumerate(code))
        label(screen, "CODE     " + shown, (1030, 22), GOLD, 28)

    def draw_keypad(self, screen: pg.Surface, typed: str, ready: bool) -> None:
        """出口の入力状況と再入力の案内を表示する。"""
        label(screen, "TEST   /   EXIT", (460, 258), MINT, 34)
        prompt = "Type three digits" if ready else "Find all three clues first"
        label(screen, prompt, (460, 320))
        label(screen, typed.ljust(3, "_"), (460, 359), GOLD, 44)
        label(screen, "Backspace   Delete     Esc   Back", (460, 436))
        if len(typed) == 3:
            label(screen, "Wrong code. Try again.", (460, 396), GOLD)

    def step_keypad(self, frame: FrameInput, typed: str, code: str,
                    found: frozenset[int]) -> tuple[str, bool]:
        """入力履歴と解錠の成否を返す。"""
        action = frame.action
        if len(found) < 3:
            return "", False
        if action == "delete":
            typed = typed[:-1]
        elif len(action) == 1 and action in "0123456789":
            typed = ("" if len(typed) == 3 else typed) + action
        return typed, typed == code


# 担当E　鈴木（ストーリー・ムービー）
# ===== E : Story ==============================================
class Story:
    """仮実装。結果表示と再試行のみ。本編から開始する。"""

    def step_story(self, scene: str, action: str, caught: bool, unlocked: bool) -> str:
        """捕獲を優先し、次のシーン名を返す。"""
        if caught:
            return "caught"
        if unlocked:
            return "clear"
        return scene

    def draw_story(self, screen: pg.Surface, scene: str, elapsed: float) -> None:
        """結果と再開の操作方法を表示する。"""
        label(screen, "ESCAPED" if scene == "clear" else "CAUGHT", (493, 285), MINT, 67)
        label(screen, "R   Restart          Esc   Quit", (508, 387))

    def play_cue(self, cue: str, muted: bool) -> None:
        """効果音用の差し込み口。共通版は無音。"""
        pass


# ===== COMMON : representative only ===========================
class Game:
    """共通部だけが状態を書き換える。担当間の直接呼び出しはしない。"""

    def __init__(self) -> None:
        """共通設定を初期化してゲームを開始する。"""
        self.muted = False
        self.reset_game()

    def reset_game(self) -> None:
        """各担当の内部状態も含めて新しいプレイを開始する。"""
        self.map = CampusMap()
        self.ai = KokatonAI()
        self.search = Investigation()
        self.lock = ExitLock()
        self.story = Story()
        self.world = self.map.build_map()
        self.state = GameState(pg.Vector2(self.world.spawn), self.world.enemy_spawn,
                               self.lock.make_code(random.Random()))
        self.state.scene = self.story.step_story("field", "start", False, False)
        self.elapsed = 0.0

    def apply_result(self, scene: str) -> None:
        """画面が切り替わった時だけ経過時間と効果音を更新する。"""
        if self.state.scene != scene:
            self.state.scene = scene
            self.elapsed = 0.0
            self.story.play_cue(scene, self.muted)

    def update(self, f: FrameInput) -> None:
        """入力先を現在のシーンに限定し、戻り値を共有状態へ反映する。"""
        s = self.state
        self.elapsed += f.dt
        if f.action == "restart":
            self.reset_game()
            return
        if f.action == "mute":
            self.muted = not self.muted
        if s.scene in ("search", "keypad"):
            if f.action == "back":
                self.apply_result("field")
            elif s.scene == "search":
                clue = self.search.pick_clue(s.target, f)
                if clue is not None:
                    s.found.add(clue)
                    self.apply_result("field")
            else:
                s.typed, ok = self.lock.step_keypad(
                    f, s.typed, s.code, frozenset(s.found)
                )
                if ok:
                    self.apply_result(self.story.step_story(s.scene, f.action, False, True))
            return
        if s.scene != "field":
            self.apply_result(self.story.step_story(s.scene, f.action, False, False))
            return
        if not s.hidden:
            s.pos = move_player(s.pos, f, self.world)
        s.enemy, s.chasing = self.ai.step_enemy(
            self.world, s.enemy, s.pos.copy(), s.hidden, f.dt
        )
        if self.ai.check_catch(s.enemy, body(s.pos), s.hidden):
            self.apply_result(self.story.step_story(s.scene, f.action, True, False))
            return
        key = near_target(s.pos, self.world)
        if f.action != "use" or not key:
            return
        if key == "H":
            s.hidden = self.map.toggle_hide(key, True, s.hidden)
        elif not s.chasing and not s.hidden:
            s.target = key
            if key == "X":
                s.typed = ""
                self.apply_result("keypad")
            elif self.search.open_search(key, s.chasing, s.hidden):
                self.apply_result("search")

    def draw(self, screen: pg.Surface) -> None:
        """フィールドまたは専用画面と取得状況を描画する。"""
        screen.fill("#0d171e")
        s = self.state
        if s.scene not in ("field", "search", "keypad"):
            self.story.draw_story(screen, s.scene, self.elapsed)
            return
        if s.scene == "field":
            self.map.draw_field(screen, self.world, s.pos.copy(), "floor")
            self.ai.draw_enemy(screen, s.enemy)
            x, y = body(s.pos).center
            if not s.hidden:
                pg.draw.ellipse(screen, "#10161a", (x-14, y+5, 28, 10))
                pg.draw.rect(screen, MINT, (x-10, y-3, 20, 15), border_radius=5)
                pg.draw.circle(screen, "#e8c5a1", (x, y-7), 9)
                pg.draw.rect(screen, "#171e27", (x-10, y-17, 20, 9), border_radius=4)
            self.map.draw_field(screen, self.world, s.pos.copy(), "shade")
            key = near_target(s.pos, self.world)
            hint = "WASD / Arrows   Move       E   Use       R   Restart       Esc   Quit"
            if key == "H":
                hint = "E   Leave hiding spot" if s.hidden else "E   Hide   /   Test"
            elif key:
                hint = "E   Exit keypad" if key == "X" else f"E   Inspect clue {int(key) + 1}"
                if s.chasing:
                    hint = "Lose the pursuer first"
            label(screen, hint, (40, 682), MINT, 25)
        elif s.scene == "search":
            self.search.draw_search(screen, s.target, int(s.target) in s.found)
        else:
            self.lock.draw_keypad(screen, s.typed, len(s.found) == 3)
        label(screen, "AOITORI    /    GROUP 03", (40, 22), WHITE, 25)
        label(screen, "1 - 3   Clues       H   Hide       X   Exit", (460, 22), "#a3b4b9", 23)
        if s.scene != "search":
            self.lock.draw_code(screen, s.code, frozenset(s.found))


def read_input(dt: float, scene: str) -> list[FrameInput] | None:
    """離散操作はイベント順に処理し、長押し移動は1フレーム1回。"""
    commands = []
    actions = {pg.K_e: "use", pg.K_r: "restart", pg.K_m: "mute",
               pg.K_RETURN: "enter", pg.K_KP_ENTER: "enter",
               pg.K_BACKSPACE: "delete", pg.K_ESCAPE: "back",
               pg.K_F1: "empty", pg.K_F2: "partial", pg.K_F3: "all"}
    for event in pg.event.get():
        if event.type == pg.QUIT:
            return None
        if event.type == pg.KEYDOWN:
            if event.key == pg.K_ESCAPE and scene not in ("search", "keypad"):
                return None
            action = actions.get(event.key, getattr(event, "unicode", ""))
            commands.append(FrameInput(0, pg.Vector2(), action))
        if event.type == pg.MOUSEBUTTONDOWN and event.button == 1:
            commands.append(FrameInput(0, pg.Vector2(), click=event.pos))
    k = pg.key.get_pressed()
    direction = pg.Vector2((k[pg.K_d] or k[pg.K_RIGHT]) - (k[pg.K_a] or k[pg.K_LEFT]),
                           (k[pg.K_s] or k[pg.K_DOWN]) - (k[pg.K_w] or k[pg.K_UP]))
    commands.append(FrameInput(dt, direction))
    return commands


def preview_c(screen: pg.Surface) -> None:
    """C専用。地図・敵・暗証番号・物語を生成せずに各調査点を試す。"""
    search = Investigation()
    clock = pg.time.Clock()
    key = "0"
    found: set[int] = set()
    chasing = hidden = False
    while True:
        frames = read_input(clock.tick(60) / 1000, "preview")
        if frames is None:
            return
        for f in frames:
            if f.action in ("1", "2", "3"):
                key = str(int(f.action) - 1)
            elif f.action == "t":
                chasing = not chasing
            elif f.action == "h":
                hidden = not hidden
            elif f.action == "restart":
                search = Investigation()
                found.clear()
                chasing = hidden = False
            elif search.open_search(key, chasing, hidden):
                clue = search.pick_clue(key, f)
                if clue is not None:
                    found.add(clue)
        screen.fill("#0d171e")
        if search.open_search(key, chasing, hidden):
            search.draw_search(screen, key, int(key) in found)
        else:
            label(screen, "Search blocked", (540, 330), GOLD)
        label(screen, f"C   /   1-3 Room    T Chase: {chasing}    H Hidden: {hidden}    R Reset    Esc Quit",
              (30, 22))
        label(screen, f"Room ID: {key}     Found IDs: {sorted(found)}", (30, 675), MINT)
        pg.display.flip()


def preview_d(screen: pg.Surface) -> None:
    """D専用。仮の発見済み集合を切り替えて入力画面を試す。"""
    lock = ExitLock()
    clock = pg.time.Clock()
    code, typed, ok = "047", "", False
    samples = {"empty": frozenset(), "partial": frozenset({0, 2}),
               "all": frozenset({0, 1, 2})}
    found = samples["all"]
    while True:
        frames = read_input(clock.tick(60) / 1000, "preview")
        if frames is None:
            return
        for f in frames:
            if f.action in samples:
                found = samples[f.action]
                typed, ok = "", False
            elif f.action in ("restart", "n"):
                code = "047" if f.action == "restart" else lock.make_code(random.Random())
                typed, ok = "", False
            elif not ok:
                typed, ok = lock.step_keypad(f, typed, code, found)
        screen.fill("#0d171e")
        if ok:
            label(screen, "UNLOCKED", (540, 320), MINT, 40)
        else:
            lock.draw_keypad(screen, typed, len(found) == 3)
        lock.draw_code(screen, code, found)
        label(screen, "D   /   F1 Empty    F2 Partial    F3 All    R 047    N Generate    Esc Quit",
              (30, 22))
        pg.display.flip()


def main() -> None:
    """代表者専用。個人ブランチでは変更しない。"""
    testing = "--self-test" in sys.argv and not {"--test-c", "--test-d"}.intersection(sys.argv)
    if testing:
        os.environ["SDL_VIDEODRIVER"] = "dummy"
    pg.display.init()
    pg.font.init()
    screen = pg.display.set_mode(SIZE)
    pg.display.set_caption("青鳥 | AOITORI | Group 03")
    if "--test-c" in sys.argv:
        preview_c(screen)
        return
    if "--test-d" in sys.argv:
        preview_d(screen)
        return
    if testing:
        self_test(screen)
        return
    game = Game()
    clock = pg.time.Clock()
    while True:
        frames = read_input(clock.tick(60) / 1000, game.state.scene)
        if frames is None:
            return
        for frame in frames:
            game.update(frame)
        game.draw(screen)
        pg.display.flip()


def self_test(screen: pg.Surface) -> None:
    """仮マップを実際の移動処理で歩き、取得・入力・再開まで検証する。"""
    g = Game()
    s = g.state

    def send(key: str) -> None:
        """1操作を反映し、その直後の画面を描く。"""
        g.update(FrameInput(0, pg.Vector2(), key))
        g.draw(screen)

    def walk(target: str) -> None:
        """対象の隣まで幅優先探索で経路を求め、移動入力でたどる。"""
        queue = deque([(s.pos.copy(), [])])
        seen = {tuple(s.pos)}
        while queue:
            pos, path = queue.popleft()
            if near_target(pos, g.world) == target:
                for direction in path:
                    for _ in range(5):
                        g.update(FrameInput(8 / SPEED, direction))
                assert s.pos == pos
                return
            for vec in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                step = pg.Vector2(vec)
                dest = pos + step * TILE
                if tuple(dest) not in seen and body(dest).collidelist(g.world.walls) < 0:
                    seen.add(tuple(dest))
                    queue.append((dest, path + [step]))
        raise AssertionError(target)

    g.draw(screen)
    for vec in ((1, 0), (1, 1)):
        moved = move_player(s.pos, FrameInput(.05, pg.Vector2(vec)), g.world)
        assert abs(moved.distance_to(s.pos) - 9) < .001
    for _ in range(30):
        g.update(FrameInput(.05, pg.Vector2(-1, 0)))
    assert body(s.pos).left == TILE
    send("restart")
    s = g.state
    walk("X")
    send("use")
    for key in "047":
        send(key)
    assert s.scene == "keypad" and s.typed == ""
    send("back")
    walk("H")
    send("use")
    assert s.hidden
    send("use")
    assert not s.hidden
    for key in "2001":
        walk(key)
        send("use")
        assert s.scene == "search"
        send("enter")
        assert int(key) in s.found
    assert len(s.found) == 3
    walk("X")
    send("use")
    for key in "074":
        send(key)
    assert s.scene == "keypad"
    for key in "047":
        send(key)
    assert s.scene == "clear"
    send("restart")
    assert not g.state.found and g.state.scene == "field"
    print("PASS: movement, collision, hide, clues, lock, clear, restart")


if __name__ == "__main__":
    try:
        main()
    finally:
        pg.quit()
