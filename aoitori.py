"""青鳥 UX3（Group03）第5回共通ベース。起動は python aoitori.py。"""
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
CLUE_DIGITS = {0: (0,), 1: (1, 2)}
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
    """0・1は調査点。Hは隠れ場所、Xは出口、Gは敵の初期位置。"""
    cells = [(symbol, cell(x, y)) for y, row in enumerate(rows)
             for x, symbol in enumerate(row)]
    marks = {s: r for s, r in cells if s in "012HXUDSG"}
    walls = tuple(r for s, r in cells if s in "#=012HXUD")
    return MapData(rows, walls, {k: marks[k] for k in "012HXUD" if k in marks},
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
            options.append((dx * dx + dy * dy, "HUDX012".index(key), key))
    return min(options)[2] if options else ""


def label(screen: pg.Surface, text: str, xy: tuple[int, int],
          color: str = WHITE, size: int = 24) -> None:
    """追加フォント不要のテスト表示。"""
    if size not in FONTS:
        FONTS[size] = pg.font.Font(None, size)
    screen.blit(FONTS[size].render(text, True, color), xy)


FONTS: dict[int, pg.font.Font] = {}


def japanese_font(size: int) -> pg.font.Font | None:
    """WSL、Windows、Ubuntuで利用可能な日本語フォントを選ぶ。"""
    for path in ("/mnt/c/Windows/Fonts/meiryo.ttc", "C:/Windows/Fonts/meiryo.ttc",
                 "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"):
        if os.path.isfile(path):
            return pg.font.Font(path, size)
    return None


def asset(folder: str, name: str, owner: str) -> str:
    """担当者の差分がある時だけ同梱素材を上書き表示する。"""
    local = f"{folder}/{owner}/{name}"
    return local if os.path.isfile(local) else f"{folder}/common/{name}"


ART = {
    "riddle": ("bottle", "old_broken", "old_letter", "hands"),
    "drawer": ("drawer0", "drawer1", "drawer2", "drawer3"),
    "fusuma": ("fusuma0", "fusuma1", "fusuma2", "fusuma3"),
    "panel": ("panel0", "panel1", "panel2", "panel3"),
    "manor": ("outside", "hall", "lab", "storage"),
    "inspect": ("desk", "book", "breaker", "chain"),
    "story": ("unused", "forest", "caught", "clear"),
}
BACKGROUNDS: dict[str, pg.Surface] = {}


def background(name: str) -> pg.Surface:
    """4分割画像から指定場面を一度だけ展開する。返り値は描画専用。"""
    owner = "D_lock" if name == "chain" else "E_story"
    if name in ("bottle", "hands", "broken", "desk", "book", "breaker"):
        owner = "C_search"
    override = f"fig/{owner}/{name}.png"
    if name not in BACKGROUNDS and (name in ("lastbus", "campusnight", "bus", "broken")
                                    or os.path.isfile(override)):
        empty = pg.image.load(asset("fig", name + ".png", owner)).convert()
        BACKGROUNDS[name] = pg.transform.smoothscale(empty, SIZE)
    if name not in BACKGROUNDS:
        sheet = next(k for k, names in ART.items() if name in names)
        source = pg.image.load(asset("fig", sheet + ".png", owner))
        w, h = source.get_width() // 2, source.get_height() // 2
        for i, key in enumerate(ART[sheet]):
            if key in BACKGROUNDS:
                continue
            area = (i % 2 * w + 2, i // 2 * h + 2, w - 4, h - 4)
            directory = "D_lock" if key == "chain" else (
                "C_search" if sheet in ("riddle", "inspect", "drawer", "fusuma", "panel")
                else "E_story")
            custom = f"fig/{directory}/{key}.png"
            if os.path.isfile(custom):
                BACKGROUNDS[key] = pg.transform.smoothscale(pg.image.load(custom).convert(), SIZE)
                continue
            BACKGROUNDS[key] = pg.transform.smoothscale(
                source.subsurface(area).convert(), SIZE)
    return BACKGROUNDS[name]


def draw_marker(screen: pg.Surface, key: str, rect: pg.Rect) -> None:
    """上り下り・調査・隠れ場所・出口の記号を統一する。"""
    mark = {"0": "1", "1": "2", "2": "3", "U": "UP", "D": "DN"}.get(key, key)
    color = GOLD if key in "012" else MINT
    pg.draw.rect(screen, "#16181e", rect.inflate(-6, -6), border_radius=5)
    pg.draw.rect(screen, color, rect.inflate(-6, -6), 2, 5)
    label(screen, mark, (rect.x + (7 if len(mark) > 1 else 14), rect.y+12), color, 23)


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
    """１階と地下で背景と当たり判定を一緒に切り替える。"""

    # １階は左に書斎、地下は右に和室。各室に出入口を２つ設ける。G は敵、S は開始地点。
    FLOORS = {
        1: (
            "################################",
            "#..........#...D...............#",
            "#..........#...................#",
            "#..............................#",
            "#..............................#",
            "#..........#.....####..###.....#",
            "#....0.....#...................#",
            "#..........#................G..#",
            "#..............................#",
            "#................####..###.....#",
            "#..........####.###............#",
            "#..........#...................#",
            "#..........#...S...............#",
            "#..........#...X...............#",
            "################################",
        ),
        0: (
            "################################",
            "#..............U....#..........#",
            "#..............S....#..........#",
            "#..............................#",
            "#..............................#",
            "#....####..####.....#..........#",
            "#...................#......1...#",
            "#......G............#..........#",
            "#...................#..........#",
            "#....####..####................#",
            "#..............................#",
            "#...................#..........#",
            "#...................#..........#",
            "#...................#..........#",
            "################################",
        ),
    }

    def __init__(self) -> None:
        self.beam = pg.image.load("fig/A_map/beam.png").convert()
        self.mask = pg.Surface(SIZE)
        self.font = japanese_font(20)

    def build_map(self, floor: int = 1) -> MapData:
        """階段を使った時だけ背景を読み込む。"""
        self.floor = floor
        self.base = pg.image.load(f"fig/A_map/route{floor}.png").convert()
        return base_map(self.FLOORS[floor])

    def draw_field(self, screen: pg.Surface, world: MapData,
                   pos: pg.Vector2, layer: str) -> None:
        """玄関・回廊・調査室を切り替え、階段への道を案内する。"""
        if layer == "floor":
            screen.blit(self.base, (0, 60))
        elif layer == "shade":
            self.mask.fill((137, 151, 176))
            self.mask.blit(self.beam, self.beam.get_rect(center=body(pos).center),
                           special_flags=pg.BLEND_RGB_ADD)
            area = pg.Rect(0, 60, 1280, 600)
            screen.blit(self.mask, area, area, special_flags=pg.BLEND_RGB_MULT)
            # 判定座標と追跡経路は固定し、人物を描いた後に現在地だけを切り出す。
            x, y = int(pos.x // TILE), int((pos.y - 60) // TILE)
            dark = "#060a10"
            if self.floor == 1 and x < 11:
                view = pg.Rect(0, 60, 12 * TILE, 600)
                guide = "書斎　｜　右の扉から廊下へ"
            elif self.floor == 0 and x > 20:
                view = pg.Rect(20 * TILE, 60, 12 * TILE, 600)
                guide = "和室　｜　左の襖から廊下へ"
            elif self.floor == 1 and x < 19 and y >= 11:
                view = pg.Rect(11 * TILE, 460, 8 * TILE, 5 * TILE)
                guide = "玄関　｜　↑ 赤い絨毯の先に地下階段"
            else:
                left = 11 if self.floor else 0
                view = pg.Rect(left * TILE, 60, 21 * TILE, 600)
                guide = "← 書斎　　↑ 地下階段　　↓ 玄関" if self.floor else "↑ １階へ　　和室 →"
                if self.floor == 1:
                    # 廊下から玄関の中が見えないようにする。
                    screen.fill(dark, (12 * TILE, 500, 7 * TILE, 120))
            picture = screen.subsurface(view).copy()
            if view.height < 600:
                picture = pg.transform.scale(picture, (480, 300))
            screen.fill(dark, area)
            screen.blit(picture, picture.get_rect(center=area.center))
            if self.font:
                text = self.font.render(guide, True, MINT)
                screen.blit(text, text.get_rect(midright=(1250, 686)))
            key = near_target(pos, world)
            hints = {"D": "地下へ降りる", "U": "１階に戻る", "X": "玄関の鍵",
                     "0": "書斎を調べる", "1": "和室を調べる"}
            if key and self.font:
                screen.blit(self.font.render("E   " + hints[key], True, MINT), (530, 674))


# 担当B　竹内（こうかとんの移動・追跡）
# ===== B : KokatonAI ==========================================
class KokatonAI:
    """仮実装。敵は出現せず、初期位置のみ保持する。"""

    def is_present(self, world: MapData, enemy: tuple[int, int]) -> bool:
        """出現タイミングの通知。遅延出現にする場合はBが条件を変更する。"""
        return True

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
    """仮実装。047は表示例。暗証番号の照合は担当Dが実装する。"""

    def make_code(self, rng: random.Random) -> str:
        """3文字の暗証番号を返す。共通版は先頭ゼロの確認用。"""
        return "047"

    def draw_code(self, screen: pg.Surface, code: str, found: frozenset[int]) -> None:
        """取得済みの位置だけ数字を表示する。"""
        shown = " ".join(c if i in found else "?" for i, c in enumerate(code))
        label(screen, "CODE     " + shown, (1030, 22), GOLD, 28)

    def draw_keypad(self, screen: pg.Surface, typed: str, ready: bool) -> None:
        """出口の入力状況と再入力の案内を表示する。"""
        label(screen, "EXIT   /   CONNECTION TEST", (420, 280), MINT, 34)
        text = "Enter   Test clear" if ready else "Find both clues first"
        label(screen, text, (460, 350))
        label(screen, "Esc   Back", (460, 400))

    def step_keypad(self, frame: FrameInput, typed: str, code: str,
                    found: frozenset[int]) -> tuple[str, bool]:
        """Dの実装前は全取得時のEnterで結果画面への接続のみ試す。"""
        return "", frame.action == "enter" and len(found) == 3


# 担当E　鈴木（ストーリー・ムービー）
# ===== E : Story ==============================================
class Story:
    """仮実装。結果表示と再試行のみ。本編から開始する。"""

    # Eが有効にしたいイベント名と秒数だけを登録する。未登録なら即通過。
    CUTSCENES: dict[str, float] = {}
    REPEAT: frozenset[str] = frozenset()

    def field_events(self, floor: int, tile: tuple[int, int], found: frozenset[int],
                     hidden: bool, chasing: bool) -> tuple[str, ...]:
        """E専用の拡張口。条件が成立中のイベント名を返す。"""
        return ()

    def draw_cutscene(self, screen: pg.Surface, event: str, elapsed: float) -> None:
        """Eの描画用。冒頭・初遭遇・結末などの内容はここで定義する。"""
        pass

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
        self.elapsed = 0.0
        self.seen_events: set[str] = set()
        self.resume_scene = "field"
        self.pending: deque[str] = deque()
        self.active_triggers: set[str] = set()
        self.transition("intro", self.story.step_story("field", "start", False, False),
                        "manor_entry", "floor_1")

    def transition(self, event: str, destination: str, *following: str) -> None:
        """同時イベントを指定順に並べ、未登録や再生済みのものを飛ばす。"""
        self.resume_scene = destination
        for name in dict.fromkeys((event, *following)):
            if name in self.seen_events and name not in self.story.REPEAT:
                continue
            self.seen_events.add(name)
            if self.story.CUTSCENES.get(name, 0) > 0:
                self.pending.append(name)
        self.next_scene()

    def next_scene(self) -> None:
        """最後の演出が終わるまで、元のゲーム処理には戻らない。"""
        if self.pending:
            self.apply_result("movie/" + self.pending.popleft())
        else:
            self.apply_result(self.resume_scene)

    def encounter(self, start_chase: bool = False) -> bool:
        """敵の初出現を捕獲判定より先に通知する。"""
        if (self.alert and "first_encounter" not in self.seen_events
                and self.ai.is_present(self.world, self.state.enemy)):
            extra = ("chase_start",) if start_chase else ()
            self.transition("first_encounter", "field", *extra)
            return self.state.scene.startswith("movie/")
        return False

    def travel(self, floor: int) -> None:
        """到着地点と敵だけをリセットし、取得済みの数字は保持する。"""
        previous = self.floor
        self.active_triggers.clear()
        stair = "D" if floor > self.floor else "U"
        self.floor = floor
        self.world = self.map.build_map(floor)
        self.ai = KokatonAI()
        s = self.state
        s.pos = pg.Vector2(self.world.points[stair].center) + (0, TILE)
        s.enemy = self.world.enemy_spawn
        s.hidden = s.chasing = False
        self.alert = self.alert or floor == 0
        self.story.play_cue("arrival", self.muted)
        destination = self.story.step_story("field", "arrival", False, False)
        events = [f"travel_{previous}_{floor}", f"floor_{floor}"]
        if floor == 0:
            events.append("basement")
        if (self.alert and "first_encounter" not in self.seen_events
                and self.ai.is_present(self.world, s.enemy)):
            events.append("first_encounter")
        self.transition("floor_change", destination, *events)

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
            self.story.play_cue("mute", self.muted)
            return
        if s.scene.startswith("movie/"):
            event = s.scene.split("/", 1)[1]
            if f.action == "enter" or self.elapsed >= self.story.CUTSCENES[event]:
                self.next_scene()
            return
        if s.scene in ("search", "keypad"):
            if f.action == "back":
                self.apply_result("field")
            elif s.scene == "search":
                clue = self.search.pick_clue(s.target, f)
                if clue in CLUE_DIGITS:
                    if clue in s.found:
                        self.apply_result("field")
                    else:
                        # 調査0で先頭、調査1で残り2桁を開示。Dの桁管理を維持する。
                        s.found.update(CLUE_DIGITS[clue])
                        extra = ("all_clues",) if len(s.found) == 3 else ()
                        self.transition(f"clue_{clue}", "field", *extra)
            else:
                s.typed, ok = self.lock.step_keypad(
                    f, s.typed, s.code, frozenset(s.found)
                )
                if ok:
                    self.transition("ending", self.story.step_story(s.scene, f.action, False, True))
            return
        if s.scene != "field":
            self.apply_result(self.story.step_story(s.scene, f.action, False, False))
            return
        if self.encounter():
            return
        if not s.hidden:
            old = s.pos
            s.pos = move_player(s.pos, f, self.world)
            if f.dt:
                self.player.step(s.pos - old)
        # 玄関の敷居を越えたら、地下へ行く前でも追跡を開始できる。
        if self.floor == 1 and s.pos.y < cell(15, 10).bottom:
            self.alert = True
        if self.alert and not self.safe_test:
            was_chasing = s.chasing
            s.enemy, s.chasing = self.ai.step_enemy(
                self.world, s.enemy, s.pos.copy(), s.hidden, f.dt
            )
            if was_chasing != s.chasing:
                self.story.play_cue("chase" if s.chasing else "field", self.muted)
            if self.encounter(s.chasing and not was_chasing):
                return
            if (self.ai.is_present(self.world, s.enemy)
                    and self.ai.check_catch(s.enemy, body(s.pos), s.hidden)):
                self.transition("capture", self.story.step_story(s.scene, f.action, True, False))
                return
            if was_chasing != s.chasing:
                self.transition("chase_start" if s.chasing else "chase_end", "field")
                if s.scene != "field":
                    return
        tile = (int(s.pos.x // TILE), int((s.pos.y - 60) // TILE))
        active = self.story.field_events(self.floor, tile, frozenset(s.found),
                                         s.hidden, s.chasing)
        entered = [name for name in active if name not in self.active_triggers]
        self.active_triggers = set(active)
        if entered:
            self.transition(entered[0], "field", *entered[1:])
            if s.scene != "field":
                return
        key = near_target(s.pos, self.world)
        if f.action != "use" or not key:
            return
        if key in ("U", "D") and not s.hidden:
            self.travel(self.floor + (1 if key == "U" else -1))
        elif not s.chasing and not s.hidden:
            s.target = key
            if key == "X":
                s.typed = ""
                self.transition("exit_ready" if len(s.found) == 3 else "exit_locked", "keypad")
            elif self.search.open_search(key, s.chasing, s.hidden):
                self.transition(f"search_{key}", "search")

    def draw(self, screen: pg.Surface) -> None:
        """フィールドまたは専用画面と取得状況を描画する。"""
        screen.fill("#0d171e")
        s = self.state
        if s.scene.startswith("movie/"):
            self.story.draw_cutscene(screen, s.scene.split("/", 1)[1], self.elapsed)
            return
        if s.scene not in ("field", "search", "keypad"):
            self.story.draw_story(screen, s.scene, self.elapsed)
            return
        if s.scene == "field":
            self.map.draw_field(screen, self.world, s.pos.copy(), "floor")
            if self.alert and self.ai.is_present(self.world, s.enemy):
                self.ai.draw_enemy(screen, s.enemy)
            if not s.hidden:
                self.player.draw(screen, s.pos)
            self.map.draw_field(screen, self.world, s.pos.copy(), "shade")
            key = near_target(s.pos, self.world)
            hint = "WASD / Arrows   Move       E   Use       R   Restart       Esc   Quit"
            if key in ("U", "D"):
                hint = "E   Upstairs" if key == "U" else "E   Downstairs"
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
        label(screen, ("B1", "1F")[self.floor] + "    E   Interact     /     Stairs ahead", (460, 22), "#a3b4b9", 23)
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
            if f.action in ("1", "2"):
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
                if clue in CLUE_DIGITS:
                    found.update(CLUE_DIGITS[clue])
        screen.fill("#0d171e")
        if search.open_search(key, chasing, hidden):
            search.draw_search(screen, key, int(key) in found)
        else:
            label(screen, "Search blocked", (540, 330), GOLD)
        label(screen, f"C   /   1-2 Room    T Chase: {chasing}    H Hidden: {hidden}    R Reset    Esc Quit",
              (30, 22))
        label(screen, f"Found: {sorted(found)}", (998, 680), MINT)
        pg.display.flip()


def preview_d(screen: pg.Surface) -> None:
    """D専用。仮の発見済み集合を切り替えて入力画面を試す。"""
    lock = ExitLock()
    clock = pg.time.Clock()
    code, typed, ok = "047", "", False
    samples = {"empty": frozenset(), "partial": frozenset({0}),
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
    """2階層を実際の移動処理で歩き、取得・入力・再開まで検証する。"""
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
    assert s.scene == "field" and g.floor == 1
    assert tuple(s.pos) == g.world.spawn
    for vec in ((1, 0), (1, 1)):
        moved = move_player(s.pos, FrameInput(.05, pg.Vector2(vec)), g.world)
        assert abs(moved.distance_to(s.pos) - 9) < .001
    walk("X")
    send("use")
    send("enter")
    assert s.scene == "keypad"
    send("back")
    assert "H" not in g.world.points

    def stairs(key: str, floor: int) -> None:
        """上下階のつながりと到着地点を確認する。"""
        walk(key)
        send("use")
        assert g.floor == floor and s.scene == "field"
        assert body(s.pos).collidelist(g.world.walls) < 0

    def collect(key: str) -> None:
        """仮ボタンで共通部に調査IDが渡るか確認する。"""
        walk(key)
        send("use")
        assert s.scene == "search"
        send("enter")
        assert s.scene == "field" and int(key) in s.found

    collect("0")
    collect("0")
    assert s.found == {0}
    stairs("D", 0)
    collect("1")
    stairs("U", 1)
    assert "U" not in g.world.points
    assert s.found == {0, 1, 2}
    walk("X")
    send("use")
    send("enter")
    assert s.scene == "clear"
    send("restart")
    assert not g.state.found and g.state.scene == "field" and g.floor == 1
    # テスト用インスタンスだけにダミーの長さを設定。映像素材は不要。
    g.story.CUTSCENES = {"floor_0": 1.0, "first_encounter": 2.0, "ending": 1.0,
                         "travel_0_1": 1.0, "intro": 1.0, "manor_entry": 1.0}
    g.story.REPEAT = frozenset({"travel_0_1"})
    g.seen_events.clear()
    g.transition("intro", "field", "manor_entry")
    assert g.state.scene == "movie/intro"
    send("enter")
    assert g.state.scene == "movie/manor_entry"
    send("enter")
    g.travel(0)
    assert g.state.scene == "movie/floor_0"
    send("enter")
    assert g.state.scene == "movie/first_encounter"
    before = g.state.pos.copy(), g.state.enemy
    g.update(FrameInput(.25, pg.Vector2(1, 0), "use"))
    assert (g.state.pos, g.state.enemy) == before
    send("enter")
    assert g.state.scene == "field"
    for _ in range(2):
        g.travel(1)
        assert g.state.scene == "movie/travel_0_1"
        send("enter")
        g.travel(0)
        assert g.state.scene == "field"
    g.story.CUTSCENES["test_zone"] = 1.0
    g.story.REPEAT = frozenset({"test_zone"})
    g.story.field_events = lambda *args: ("test_zone",)
    send("")
    assert g.state.scene == "movie/test_zone"
    send("enter")
    send("")
    assert g.state.scene == "field"
    g.story.field_events = lambda *args: ()
    send("")
    g.story.field_events = lambda *args: ("test_zone",)
    send("")
    assert g.state.scene == "movie/test_zone"
    send("enter")
    g.state.found = {0, 1, 2}
    g.apply_result("keypad")
    send("enter")
    assert g.state.scene == "movie/ending"
    g.update(FrameInput(1.1, pg.Vector2()))
    assert g.state.scene == "clear"
    send("restart")
    assert "first_encounter" not in g.seen_events
    print("PASS: movement, stairs, clues, exit, cutscene hooks, restart")


if __name__ == "__main__":
    try:
        main()
    finally:
        pg.quit()
