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


def base_map(rows: tuple[str, ...]) -> MapData:
    """0～2は調査点。Hは隠れ場所、Xは出口、Gは敵の初期位置。"""
    cells = [(symbol, cell(x, y)) for y, row in enumerate(rows)
             for x, symbol in enumerate(row)]
    marks = {s: r for s, r in cells if s in "012HXLSG"}
    walls = tuple(r for s, r in cells if s in "#=012HXL")
    return MapData(rows, walls, {k: marks[k] for k in "012HXL" if k in marks},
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
            options.append((dx * dx + dy * dy, "HLX012".index(key), key))
    return min(options)[2] if options else ""


def label(screen: pg.Surface, text: str, xy: tuple[int, int],
          color: str = WHITE, size: int = 24) -> None:
    """追加フォント不要のテスト表示。"""
    if size not in FONTS:
        FONTS[size] = pg.font.Font(None, size)
    screen.blit(FONTS[size].render(text, True, color), xy)


FONTS: dict[int, pg.font.Font] = {}


class PlayerSprite:
    """共通の主人公。方向と実際に進んだ距離で歩行コマを選ぶ。"""

    def __init__(self) -> None:
        sheet = pg.image.load("fig/common/player.png").convert_alpha()
        self.sheet = pg.transform.scale(sheet, (96, 192))
        self.row = 0
        self.distance = 0.0

    def step(self, movement: pg.Vector2) -> None:
        """壁に向かってキーを押し続けても足踏みしない。"""
        if not movement.length_squared():
            self.distance = 0
            return
        if abs(movement.x) > abs(movement.y):
            self.row = 1 if movement.x < 0 else 2
        else:
            self.row = 3 if movement.y < 0 else 0
        self.distance += movement.length()

    def draw(self, screen: pg.Surface, pos: pg.Vector2) -> None:
        """足元を衝突矩形の下端に合わせる。"""
        x, y = body(pos).center
        frame = (0, 1, 0, 2)[int(self.distance / 12) % 4]
        pg.draw.ellipse(screen, "#10161a", (x-14, y+5, 28, 10))
        screen.blit(self.sheet, (x-16, y-36), (32*frame, 48*self.row, 32, 48))


# 担当A　橘田（マップ・視界）
# ===== A : CampusMap ==========================================
class CampusMap:
    """図書館棟前から4階へ。階段部分を入口の2マスに縮約する。"""

    FLOORS = {
        1: (
            "################################",
            "#..............................#",
            "#.................L............#",
            "#....==......==......==....==..#",
            "#..............................#",
            "#..............................#",
            "#....==......==......==....==..#",
            "#..............................#",
            "#......G.......................#",
            "#..H.................==.=......#",
            "#...........................X..#",
            "##################..############",
            "#..............................#",
            "#.S............................#",
            "################################",
        ),
        2: (
            "################################",
            "#.........#....................#",
            "#.........#.......L............#",
            "#....===..#..===..S..===...===.#",
            "#.........#....................#",
            "#....................#########.#",
            "#....===..#..===.....===...2==.#",
            "#.........#....................#",
            "#......G..#....................#",
            "#..H.................==.=......#",
            "#..............................#",
            "#..............................#",
            "#...===.................===....#",
            "#..............................#",
            "################################",
        ),
        3: (
            "################################",
            "#..............................#",
            "#.................L............#",
            "#....1==.....===..S..===...===.#",
            "#..............................#",
            "#..#####...#####...#####.......#",
            "#....===.....===.....===...===.#",
            "#..............................#",
            "#......G.......................#",
            "#..H.................==.=......#",
            "#..............................#",
            "#..............................#",
            "#...===.................===....#",
            "#..............................#",
            "################################",
        ),
        4: (
            "################################",
            "#.........#..........#.........#",
            "#..==.==..#....==.L..#..==.==..#",
            "#.........#..==..=S..#.........#",
            "#..==.==...........=....==..=..#",
            "#...........=..................#",
            "#..==.==..#..==..==..#..==.==..#",
            "#.........#.....=....#.........#",
            "###..##G###..........#####..####",
            "#..H.................==0=......#",
            "#..............................#",
            "#..............................#",
            "#...===.................===....#",
            "#..............................#",
            "################################",
        ),
    }
    ENTRANCE_ROW = 11

    def build_map(self, floor: int = 1) -> MapData:
        """背景と当たり判定を同じ文字列から作る。"""
        self.floor = floor
        return base_map(self.FLOORS[floor])

    def draw_field(self, screen: pg.Surface, world: MapData,
                   pos: pg.Vector2, layer: str) -> None:
        """入口を通るまで館内を隠し、明るい窓で進行方向を示す。"""
        if layer != "floor":
            return
        outside = self.floor == 1 and pos.y >= cell(0, self.ENTRANCE_ROW).bottom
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
                elif symbol in "012HXL":
                    ink = GOLD if symbol in "012" else MINT
                    pg.draw.rect(screen, "#101820", rect)
                    pg.draw.rect(screen, ink, rect.inflate(-4, -4), 2, 5)
                    mark = {"0": "1", "1": "2", "2": "3"}.get(symbol, symbol)
                    label(screen, mark, (rect.x + 13, rect.y + 11), ink, 28)

        if outside:
            self._outside(screen)
        else:
            titles = ("LOBBY", "STUDENT AFFAIRS  /  CLOSED", "COMMON LOUNGE", "LIBRARY")
            label(screen, f"{self.floor}F   /   {titles[self.floor-1]}", (55, 73))
            label(screen, "LIFT", (719, 109), MINT, 19)
            if self.floor == 4:
                label(screen, "STACKS", (156, 109), WHITE, 19)
                label(screen, "READING", (1000, 109), WHITE, 19)
                label(screen, "CROSSING CIRCLE", (518, 448), GOLD, 20)
                label(screen, "RETURN", (845, 471), MINT, 18)
            if self.floor == 2:
                for x in range(21, 30):
                    shutter = cell(x, 5)
                    screen.fill("#1a212a", shutter)
                    for dy in range(0, 40, 6):
                        screen.fill("#535964", (shutter.x, shutter.y+dy, 40, 2))
                label(screen, "OFFICE CLOSED", (901, 275), GOLD, 21)
            if self.floor == 3:
                for x in (5, 13, 21, 27):
                    for y in (3, 6):
                        if (x, y) != (5, 3):
                            pg.draw.circle(screen, "#988873", cell(x, y).center, 18)
            if self.floor != 1:
                return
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
        label(screen, "I missed the last bus. Was that a shadow on 4F?",
              (64, 165), WHITE, 38)
        for x in range(0, SIZE[0], 80):
            lit = x in (720, 800)
            screen.fill("#423d34" if lit else "#17212b", (x, 290, 78, 204))
            screen.fill(GOLD if lit else "#293743", (x + 6, 299, 66, 132))
            screen.fill("#121b23", (x + 37, 299, 4, 132))
        pg.draw.circle(screen, "#201e24", (755, 371), 15)
        pg.draw.ellipse(screen, "#201e24", (731, 385, 49, 69))
        screen.fill("#423d34", (728, 431, 55, 24))
        label(screen, "LIBRARY   /   4F", (695, 452), WHITE, 24)

    def toggle_hide(self, key: str, pressed: bool, hidden: bool) -> bool:
        """隠れ場所で操作した場合だけ状態を反転する。"""
        return not hidden if key == "H" and pressed else hidden


# 担当B　竹内（こうかとんの移動・追跡）
# ===== B : KokatonAI ==========================================
class KokatonAI:
    """Bの接続確認用。曲がり角ごとに最短経路を選ぶ。"""

    def __init__(self) -> None:
        self.goal = None
        self.credit = 0.0
        self.frames = []
        for i in range(10):
            path = f"fig/B_enemy/{i}.webp"
            if os.path.isfile(path):
                self.frames.append(pg.image.load(path).convert_alpha())

    def draw_enemy(self, screen: pg.Surface, enemy: tuple[int, int]) -> None:
        """提供された原画を等倍で使う。未配置時だけ影で代替。"""
        if self.frames:
            frame = self.frames[pg.time.get_ticks() // 200 % len(self.frames)]
            screen.blit(frame, frame.get_rect(midbottom=(enemy[0], enemy[1]+12)))
        else:
            x, y = enemy
            pg.draw.ellipse(screen, "#080913", (x-17, y-36, 34, 48))
            for dx in (-6, 6):
                pg.draw.circle(screen, GOLD, (x+dx, y-19), 2)

    def can_see(self, world: MapData, enemy: tuple[int, int],
                pos: pg.Vector2, hidden: bool) -> bool:
        """近距離で壁に遮られていない間だけ調査を禁止する。"""
        return (not hidden and pos.distance_to(enemy) < 135
                and not any(w.clipline(enemy, body(pos).center) for w in world.walls))

    def next_cell(self, world: MapData, enemy: tuple[int, int],
                  pos: pg.Vector2) -> tuple[int, int]:
        """通行可能なタイルを幅優先探索し、最初の一歩を返す。"""
        start = (enemy[0] // TILE, (enemy[1]-60) // TILE)
        end = (int(pos.x // TILE), int((pos.y-60) // TILE))
        queue = deque([(start, None)])
        seen = {start}
        while queue:
            (x, y), first = queue.popleft()
            if (x, y) == end:
                return cell(*(first or start)).center
            for p in ((x-1, y), (x+1, y), (x, y-1), (x, y+1)):
                if p not in seen and world.rows[p[1]][p[0]] in ".SG":
                    seen.add(p)
                    queue.append((p, first or p))
        return enemy

    def step_enemy(self, world: MapData, enemy: tuple[int, int],
                   pos: pg.Vector2, hidden: bool, dt: float) -> tuple[tuple[int, int], bool]:
        """主人公より遅く追い、Hに隠れている間は出現地点へ戻る。"""
        target = pg.Vector2(world.enemy_spawn) if hidden else pos
        if self.goal is None or enemy == self.goal:
            self.goal = self.next_cell(world, enemy, target)
        self.credit += min(dt, .05) * 78
        step = int(self.credit)
        self.credit -= step
        point = pg.Vector2(enemy).move_towards(self.goal, step)
        result = (round(point.x), round(point.y))
        return result, self.can_see(world, result, pos, hidden)

    def check_catch(self, enemy: tuple[int, int], player: pg.Rect, hidden: bool) -> bool:
        """実際の接触だけを捕獲扱いにする。"""
        return not hidden and player.inflate(18, 18).collidepoint(enemy)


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
        self.player = PlayerSprite()
        self.muted = False
        self.portrait = pg.transform.smoothscale(
            pg.image.load("fig/common/portrait.png").convert_alpha(), (180, 270))
        sheet = pg.image.load("fig/common/night.png").convert()
        w, h = sheet.get_width() // 2, sheet.get_height() // 2
        self.stills = [pg.transform.smoothscale(
            sheet.subsurface((i % 2 * w, i // 2 * h, w, h)), SIZE) for i in range(4)]
        self.font = None
        for path in ("/mnt/c/Windows/Fonts/meiryo.ttc", "C:/Windows/Fonts/meiryo.ttc",
                     "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"):
            if os.path.isfile(path):
                self.font = pg.font.Font(path, 22)
                break
        self.reset_game()

    def reset_game(self) -> None:
        """各担当の内部状態も含めて新しいプレイを開始する。"""
        self.floor = 1
        self.alert = False
        self.safe_test = "--self-test" in sys.argv
        self.player.row = 0
        self.player.distance = 0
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

    def travel(self, floor: int) -> None:
        """到着地点と敵だけをリセットし、取得済みの数字は保持する。"""
        self.floor = floor
        self.world = self.map.build_map(floor)
        self.ai = KokatonAI()
        s = self.state
        s.pos = pg.Vector2(cell(18, 3).center)
        s.enemy = self.world.enemy_spawn
        s.hidden = s.chasing = False
        self.apply_result("arrival")

    def caption(self, screen: pg.Surface, jp: str, en: str) -> None:
        """WSLではWindows側のフォントも利用する。"""
        screen.fill("#0d171e", (0, 581, 1280, 79))
        if self.font:
            screen.blit(self.font.render(jp, True, WHITE), (36, 600))
        else:
            label(screen, en, (36, 607), WHITE, 26)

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
        if s.scene == "lift":
            if f.action in ("1", "2", "3", "4"):
                if int(f.action) == self.floor:
                    self.apply_result("field")
                else:
                    self.travel(int(f.action))
            elif f.action == "back":
                self.apply_result("field")
            return
        if s.scene == "arrival":
            if self.elapsed >= 1.25 or f.action == "enter":
                self.apply_result("warning" if not self.alert else "field")
            return
        if s.scene == "warning":
            if self.elapsed < 2:
                s.enemy, _ = self.ai.step_enemy(self.world, s.enemy, s.pos, False, f.dt)
            if f.action == "enter":
                self.alert = True
                self.apply_result("field")
            return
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
            old = s.pos
            s.pos = move_player(s.pos, f, self.world)
            if self.alert and self.floor == 1:
                s.pos.y = min(s.pos.y, cell(18, 11).top - 12)
            if f.dt:
                self.player.step(s.pos - old)
        if self.alert and not self.safe_test:
            s.enemy, s.chasing = self.ai.step_enemy(
                self.world, s.enemy, s.pos.copy(), s.hidden, f.dt
            )
            if self.ai.check_catch(s.enemy, body(s.pos), s.hidden):
                self.apply_result(self.story.step_story(s.scene, f.action, True, False))
                return
        key = near_target(s.pos, self.world)
        if f.action != "use" or not key:
            return
        if key == "L" and not s.hidden:
            if self.alert:
                self.apply_result("lift")
            else:
                self.travel(4)
        elif key == "H":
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
        if s.scene == "lift":
            screen.blit(self.stills[self.floor-1], (0, 0))
            self.caption(screen, "行き先を選択　1 ロビー　2 学務課　3 ラウンジ　4 図書館　Esc 戻る",
                         "1 Lobby     2 Student Affairs     3 Lounge     4 Library     Esc Back")
            return
        if s.scene == "arrival":
            screen.blit(self.stills[self.floor-1], (0, 0))
            self.caption(screen, f"{self.floor}階に到着しました。", f"Floor {self.floor}")
            return
        if s.scene not in ("field", "warning", "search", "keypad"):
            self.story.draw_story(screen, s.scene, self.elapsed)
            return
        if s.scene in ("field", "warning"):
            self.map.draw_field(screen, self.world, s.pos.copy(), "floor")
            if self.floor == 1 and self.alert:
                screen.fill("#502931", (720, 500, 80, 40))
                label(screen, "LOCKED", (729, 514), WHITE, 18)
            if self.alert or s.scene == "warning":
                self.ai.draw_enemy(screen, s.enemy)
            if not s.hidden:
                self.player.draw(screen, s.pos)
            self.map.draw_field(screen, self.world, s.pos.copy(), "shade")
            if s.scene == "warning":
                self.caption(screen, "こうかとんが追ってくる！ 4・3・2階の数字を集め、1階のXから脱出しよう。Enterで開始",
                             "Run from Kokaton! Collect clues on 4F, 3F and 2F. Escape via X on 1F.   Enter to start")
                return
            if self.floor == 1 and not self.alert and s.pos.y >= 540:
                screen.blit(self.portrait, (1060, 222))
                if self.font:
                    screen.fill("#0c121a", (50, 155, 990, 59))
                    screen.blit(self.font.render(
                        "終バスを逃した。閉館後の4階に、今、何かの影が……。エレベーターで向かおう。",
                        True, WHITE), (63, 163))
            key = near_target(s.pos, self.world)
            hint = "WASD / Arrows   Move       E   Use       R   Restart       Esc   Quit"
            if key == "L":
                hint = "E   Select floor" if self.alert else "E   Express lift to 4F"
            elif key == "H":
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
        label(screen, f"{self.floor}F     L  Lift     1-3  Clues     H  Hide     X  Exit", (460, 22), "#a3b4b9", 23)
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
            if event.key == pg.K_ESCAPE and scene not in ("search", "keypad", "lift"):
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
    """4階層を実際の移動処理で歩き、取得・入力・再開まで検証する。"""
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
    walk("L")
    send("use")
    assert g.floor == 4 and s.scene == "arrival"
    send("enter")
    assert s.scene == "warning"
    send("enter")
    for key in "0012":
        if key not in g.world.points:
            walk("L")
            send("use")
            send(str(4-int(key)))
            send("enter")
        walk(key)
        send("use")
        assert s.scene == "search"
        send("enter")
        assert int(key) in s.found
    assert len(s.found) == 3
    walk("L")
    send("use")
    send("1")
    send("enter")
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
