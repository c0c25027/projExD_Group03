"""青鳥（Group03）第5回共通ベース。起動は python aoitori.py。"""
import os
import json
from pathlib import Path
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


class Inventory:
    """一人称用の拾得物。取得と表示を分け、調査終了後も保持する。"""

    def __init__(self) -> None:
        self.items = {}
        self.held: list[str] = []
        self.view = ""
        self.age = 0.0
        self.font = japanese_font(24)
        for path in sorted(Path("fig/C_search/items").glob("*/item.json")):
            data = json.loads(path.read_text(encoding="utf-8"))
            picture = pg.image.load(str(path.parent / data["image"])).convert_alpha()
            rect = pg.Rect(data["rect"])
            data["area"] = rect
            for name, box in (("small", rect), ("icon", pg.Rect(0, 0, 60, 40)),
                              ("large", pg.Rect(0, 0, 780, 495))):
                size = picture.get_rect().fit(box).size
                data[name] = pg.transform.smoothscale(picture, size)
            self.items[path.parent.name] = data

    def nearby(self, scene: str) -> list[str]:
        """現在の机や棚に残っている小物だけを返す。"""
        return [key for key, item in self.items.items()
                if key not in self.held and item["scene"] == scene]

    @staticmethod
    def slot(i: int) -> pg.Rect:
        """画面上端の所持品欄。"""
        return pg.Rect(1185 - (i % 12) * 74, 70 + (i // 12)*54, 70, 48)

    def handle(self, scene: str, f: FrameInput) -> bool:
        """所持品への操作を部屋のクリック処理に流さない。"""
        self.age = min(.25, self.age + f.dt)
        if self.view:
            if f.click or f.action in ("enter", "delete", "back"):
                self.view = ""
            return True
        for i, key in enumerate(self.held):
            if (f.click and self.slot(i).collidepoint(f.click)) or (
                    f.action == "delete" and key == "letter"):
                self.view, self.age = key, 0.0
                return True
        for key in self.nearby(scene):
            if ((f.click and self.items[key]["area"].collidepoint(f.click)) or
                    (key == "letter" and f.action == "enter")):
                self.held.append(key)
                return True
        return False

    def draw(self, screen: pg.Surface, scene: str) -> None:
        """アイコンと拡大表示を背景より手前に重ねる。"""
        for key in self.nearby(scene):
            data = self.items[key]
            pic = data["small"]
            screen.blit(pic, pic.get_rect(center=data["area"].center))
        for i, key in enumerate(self.held):
            box = self.slot(i)
            pg.draw.rect(screen, "#121319", box)
            pg.draw.rect(screen, GOLD, box, 2)
            icon = self.items[key]["icon"]
            screen.blit(icon, icon.get_rect(center=box.center))
        if not self.view:
            return
        data = self.items[self.view]
        veil = pg.Surface(SIZE, pg.SRCALPHA)
        veil.fill((4, 5, 9, 152))
        screen.blit(veil, (0, 0))
        pic = data["large"]
        y = 357 + round(90 * (1 - self.age / .25)**2)
        screen.blit(pic, pic.get_rect(center=(640, y)))
        font = self.font or pg.font.Font(None, 32)
        lines = data.get("ja" if self.font else "en", [])
        for i, line in enumerate(lines):
            ink = font.render(line, True, "#211e18")
            screen.blit(ink, ink.get_rect(center=(640, y + (2*i-len(lines)+1)*34)))
        label(screen, "Click / Enter    Close", (536, 617), WHITE, 24)


INTRO = (
    ("lastbus", "あっ……待って！　……行っちゃった。今の、終バスだよな。", "Wait! ...That was the last bus.", 3.6),
    ("campusnight", "……どうしよう。もうバスもないし、今から行けるところもない。", "What now? No more buses. Nowhere to go.", 4.4),
    ("campusnight", "……仕方ない。駅まで歩いて帰るか。", "Guess I'll walk to the station.", 3.2),
    ("forest", "裏山を抜ければ、少しは近道になるはずだ。", "Through the woods should be quicker.", 3.2),
    ("outside", "こんな所に館なんてあったっけ。……2階に灯りがついてる。", "A house out here? There's a light upstairs.", 3.6),
    ("hall", "……開かない。事務室に鍵があるかも。2階にも行ってみよう。", "Locked in. Search the office, then go upstairs.", 4.0),
)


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


MOTION: dict[str, list[pg.Surface]] = {}


def draw_motion(screen: pg.Surface, name: str, progress: float) -> None:
    """外部の連番PNGを優先し、標準の4コマは時間で補間する。"""
    if name not in MOTION:
        folder = f"fig/C_search/{name}"
        paths = sorted(f for f in os.listdir(folder) if f.lower().endswith(".png")) \
            if os.path.isdir(folder) else []
        if len(paths) >= 2:
            MOTION[name] = [pg.transform.smoothscale(
                pg.image.load(os.path.join(folder, f)).convert(), SIZE) for f in paths]
        else:
            MOTION[name] = [background(name + str(i)) for i in range(4)]
    frames = MOTION[name]
    t = progress * progress * (3 - 2 * progress) * (len(frames) - 1)
    index = int(t)
    offset = (0, -43 if name == 'drawer' else 0)
    screen.blit(frames[index], offset)
    if index + 1 < len(frames) and t > index:
        overlay = frames[index + 1].copy()
        overlay.set_alpha(round((t-index) * 255))
        screen.blit(overlay, offset)


def draw_marker(screen: pg.Surface, key: str, rect: pg.Rect) -> None:
    """上り下り・調査・隠れ場所・出口の記号を統一する。"""
    mark = {"0": "1", "1": "2", "2": "3", "U": "UP", "D": "DN"}.get(key, key)
    color = GOLD if key in "012" else MINT
    pg.draw.rect(screen, "#16181e", rect.inflate(-6, -6), border_radius=5)
    pg.draw.rect(screen, color, rect.inflate(-6, -6), 2, 5)
    label(screen, mark, (rect.x + (7 if len(mark) > 1 else 14), rect.y+12), color, 23)


class Audio:
    """音源は起動時に一度だけ検出し、曲が変わる時だけ読み込む。"""

    TRACKS = ("intro", "field", "chase", "search", "keypad", "clear", "caught")
    EFFECTS = {
        "arrival": ("A_map", "stairs", "latch"),
        "warning": ("B_enemy", "warning", "pulse"),
        "caught": ("B_enemy", "caught", "pulse"),
        "search": ("C_search", "inspect", "latch"),
        "keypad": ("D_lock", "keypad", "latch"),
        "clear": ("E_story", "clear", "chime"),
    }

    def __init__(self) -> None:
        self.current = ""
        self.enabled = False
        self.ambient = None
        self.tracks = {}
        self.sfx = {}
        try:
            pg.mixer.init()
        except pg.error:
            return
        self.enabled = True
        for name in self.TRACKS:
            for ext in ("ogg", "mp3", "wav"):
                path = f"sound/E_story/bgm/{name}.{ext}"
                if os.path.isfile(path):
                    self.tracks[name] = path
                    break
        self.ambient = self.sound("E_story/ambient/wind", "wind")
        if self.ambient:
            self.ambient.set_volume(.28)
            self.ambient.play(-1)
        for cue, (owner, name, fallback) in self.EFFECTS.items():
            self.sfx[cue] = self.sound(f"{owner}/sfx/{name}", fallback)

    @staticmethod
    def sound(stem: str, fallback: str) -> pg.mixer.Sound | None:
        """未配置・破損時は共通の合成音を試す。"""
        for filename in (f"sound/{stem}.wav", f"sound/{stem}.ogg",
                         f"sound/common/{fallback}.wav"):
            if os.path.isfile(filename):
                try:
                    return pg.mixer.Sound(filename)
                except (pg.error, OSError):
                    continue
        return None

    def switch(self, name: str, muted: bool) -> None:
        """探索中に専用曲がなければ通常曲を継続する。"""
        if not self.enabled:
            return
        if name not in self.tracks and name in ("chase", "search", "keypad"):
            name = "field"
        if name == self.current:
            return
        self.current = name
        pg.mixer.music.stop()
        if name in self.tracks:
            try:
                pg.mixer.music.load(self.tracks[name])
                pg.mixer.music.set_volume(0 if muted else .4)
                pg.mixer.music.play(-1)
            except (pg.error, OSError):
                self.tracks.pop(name, None)
                self.current = ""

    def mute(self, muted: bool) -> None:
        """MでBGM・環境音・再生中の効果音を切り替える。"""
        if self.enabled:
            pg.mixer.music.set_volume(0 if muted else .4)
            if self.ambient:
                self.ambient.set_volume(0 if muted else .28)
            if muted:
                for sample in self.sfx.values():
                    if sample:
                        sample.stop()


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
    """謎の館。0は地下、1は玄関、2は資料室と研究室。"""

    FLOORS = {
        0: (
            "################################",
            "#.........#..........#.........#",
            "#.H.......#..........#.........#",
            "#..2......#..........#...===...#",
            "#..............................#",
            "#.....===....===...............#",
            "#.........#..........#.........#",
            "####..#########..#########..####",
            "#.........#..........#.........#",
            "#....===..#..........#......U..#",
            "#.................===..........#",
            "#.......................G......#",
            "#.........#...S......#....===..#",
            "#.........#..........#.........#",
            "################################",
        ),
        1: (
            "################################",
            "#.........#..........#.........#",
            "#.H..0....#.....U....#.........#",
            "#.........#..........#...===...#",
            "#..............................#",
            "#.....===....===...............#",
            "#.........#..........#.........#",
            "####..#########..#########..####",
            "#.........#..........#.........#",
            "#....===..#..........#......D..#",
            "#.................===..........#",
            "#.......................G......#",
            "#.........#...S......#....===..#",
            "#.........#....X.....#.........#",
            "################################",
        ),
        2: (
            "################################",
            "#.........#..........#.........#",
            "#.H.......#.....D....#.........#",
            "#.........#..........#...===...#",
            "#..............................#",
            "#.....===....===...............#",
            "#.........#..........#.........#",
            "####..#########..#########..####",
            "#.........#..........#.........#",
            "#....===..#..........#.........#",
            "#.................===..........#",
            "#...1...................G......#",
            "#.........#...S......#....===..#",
            "#.........#..........#.........#",
            "################################",
        ),
    }

    def build_map(self, floor: int = 1) -> MapData:
        """調査地点と地形を同じデータで管理する。"""
        self.floor = floor
        return base_map(self.FLOORS[floor])

    def draw_field(self, screen: pg.Surface, world: MapData,
                   pos: pg.Vector2, layer: str) -> None:
        """担当クラスから独立して試せる基本地図。"""
        if layer != "floor":
            return
        for y, row in enumerate(world.rows):
            for x, ch in enumerate(row):
                rect = cell(x, y)
                screen.fill({"#": "#18151a", "=": "#845d42"}.get(ch, "#413c40"), rect)
                if ch in world.points:
                    draw_marker(screen, ch, rect)

    def toggle_hide(self, key: str, pressed: bool, hidden: bool) -> bool:
        """Hに隣接している場合に限り隠れる。"""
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
            if not os.path.isfile(path):
                path = f"fig/common/kokaton/{i}.png"
            self.frames.append(pg.image.load(path).convert_alpha())

    def draw_enemy(self, screen: pg.Surface, enemy: tuple[int, int]) -> None:
        """提供された原画を等倍で使う。未配置時だけ影で代替。"""
        if self.frames:
            frame = self.frames[(0, 5, 0, 9)[pg.time.get_ticks() // 200 % 4]]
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
    """扉の開閉と小物の確認。数字そのものは管理しない。"""

    # 1280×720の絵を上部60pxから高さ600pxに収めるため、上下を各60px切る。
    OBJECTS = (
        ("drawer", (284, 477, 710, 145), (608, 521, 319, 122), "Find the key tag"),
        ("fusuma", (331, 75, 627, 506), (581, 330, 130, 70), "Take the envelope"),
        ("panel", (445, 116, 399, 428), (592, 176, 109, 266), "Pull the ivory lever"),
    )
    DETAILS = (
        (((62, 236, 263, 145), "The line is dead."),
         ((402, 290, 365, 111), "A note: the centre drawer."),
         ((994, 109, 270, 278), "The bulb is still warm.")),
        (((163, 262, 139, 101), "Only static."),
         ((994, 270, 102, 139), "The clock stopped at midnight."),
         ((1098, 296, 132, 138), "The dolls face the sliding doors.")),
        (((281, 91, 124, 231), "Both gauges read zero."),
         ((855, 192, 136, 288), "The pliers are rusted shut."),
         ((51, 350, 151, 204), "An empty oil lamp.")),
    )

    def __init__(self) -> None:
        self.progress = [0.0] * 3
        self.opened = [False] * 3
        self.notes = [""] * 3
        self.timer = [0.0] * 3
        self.pressed: list[int] = []
        self.stage = "bottle"
        self.flash = 0.0
        self.note_font = japanese_font(23)
        self.bag = Inventory()

    HANDS = ((177, 266, 200, 240), (406, 83, 456, 481), (892, 206, 236, 305))
    ORDER = (1, 0, 2)

    def _riddle_input(self, frame: FrameInput) -> None:
        """2階の瓶、古文書、手形を順に調べる。失敗しても手紙を残す。"""
        self.flash = max(0, self.flash - frame.dt)
        enter = frame.action == "enter"
        click = frame.click

        def hit(rect: tuple[int, int, int, int]) -> bool:
            return click is not None and pg.Rect(rect).collidepoint(click)

        if self.stage == "bottle":
            if enter or hit((545, 60, 193, 600)):
                self.stage = "broken"
                self.flash = .22
        elif self.stage == "hands":
            if enter and not self.pressed:
                self.bag.view, self.bag.age = "letter", 0.0
                return
            for index, rect in enumerate(self.HANDS):
                if frame.action == ("a", "s", "d")[index] or hit(rect):
                    if index != self.ORDER[len(self.pressed)]:
                        self.pressed.clear()
                        self.flash = .65
                    else:
                        self.flash = 0
                        self.pressed.append(index)
                        if len(self.pressed) == 3:
                            self.stage = "solved"
                            self.opened[1] = True
                    return

    def _draw_riddle(self, screen: pg.Surface) -> None:
        """日本語の表示に対応しない環境では英語でヒントを示す。"""
        screen.blit(background(self.stage), (0, 0))
        screen.fill("#0d171e", (0, 0, 1280, 60))
        screen.fill("#0d171e", (0, 660, 1280, 60))
        jp = self.note_font is not None
        font = self.note_font or pg.font.Font(None, 36)

        def write(pair: tuple[str, str], x: int, y: int, ink: str = WHITE) -> None:
            screen.blit(font.render(pair[0 if jp else 1], True, ink), (x, y))

        if self.stage == "hands":
            for i, box in enumerate(self.HANDS):
                rect = pg.Rect(box)
                if i in self.pressed:
                    pg.draw.ellipse(screen, "#d0ac62", rect, 4)
                label(screen, ("A", "S", "D")[i], (rect.centerx-9, 556), GOLD, 30)
            prompt = (("違う……もう一度。", "Wrong order. Try again.") if self.flash else
                      ("右上の手紙を読み、順に触れる   /   A・S・D", "Read the note (top right) then touch prints   /   A S D"))
        elif self.stage == "broken":
            if self.flash:
                glow = int(self.flash * 240)
                screen.fill((glow, glow, glow), special_flags=pg.BLEND_RGB_ADD)
            prompt = ("破片の間に、白い紙がある。", "A folded note among the shards.")
        else:
            prompt = ("瓶の底に何かが入っている。", "Something is trapped inside the bottle.")
        write(prompt, 42, 671)



    def open_search(self, key: str, chasing: bool, hidden: bool) -> bool:
        """安全な調査地点だけ開く。"""
        return key in ("0", "1", "2") and not chasing and not hidden

    def pick_clue(self, key: str, frame: FrameInput) -> int | None:
        """開閉中は取得を待ち、完全に開いた後にだけ小物を拾う。"""
        i = int(key)
        scene = self.stage if i == 1 and self.stage != "solved" else self.OBJECTS[i][0]
        if self.bag.handle(scene, frame):
            if self.stage == "broken" and "letter" in self.bag.held:
                self.stage = "hands"
            return None
        if i == 1 and self.stage != "solved":
            self._riddle_input(frame)
            return None
        _, door, item, _ = self.OBJECTS[i]
        self.timer[i] = max(0, self.timer[i] - frame.dt)
        direction = 1 if self.opened[i] else -1
        self.progress[i] = max(0.0, min(1.0, self.progress[i] + direction * frame.dt / .8))
        click = frame.click
        enter = frame.action == "enter"
        if not click and not enter:
            return None
        self.timer[i] = 0
        if self.progress[i] == 1 and (enter or (click and pg.Rect(item).collidepoint(click))):
            return i
        if enter or (click and pg.Rect(door).collidepoint(click)):
            if not enter or self.progress[i] == 0:
                self.opened[i] = not self.opened[i]
        elif click:
            for area, note in self.DETAILS[i]:
                if pg.Rect(area).collidepoint(click):
                    self.notes[i], self.timer[i] = note, 2.5
                    break
        return None

    def draw_search(self, screen: pg.Surface, key: str, discovered: bool) -> None:
        """上端・下端を共通表示用に確保し、調査対象は切り取らない。"""
        i = int(key)
        if i == 1 and self.stage != "solved":
            self._draw_riddle(screen)
            self.bag.draw(screen, self.stage)
            return
        name, door, item, hint = self.OBJECTS[i]
        draw_motion(screen, name, self.progress[i])
        screen.fill("#0d171e", (0, 0, 1280, 60))
        screen.fill("#0d171e", (0, 660, 1280, 60))
        mouse = pg.mouse.get_pos()
        areas = [a for a, _ in self.DETAILS[i]] + [door]
        if self.progress[i] == 1:
            areas.insert(0, item)
        if any(pg.Rect(area).collidepoint(mouse) for area in areas):
            pg.draw.circle(screen, GOLD, mouse, 9, 1)
        prompt = hint if self.progress[i] == 1 else "Look around"
        if self.timer[i]:
            prompt = self.notes[i]
        elif discovered:
            prompt = "Already recorded"
        label(screen, prompt + "     /     Click or Enter     Esc   Back", (36, 680), GOLD, 24)
        self.bag.draw(screen, name)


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
        screen.blit(background("chain"), (0, 0))
        screen.fill("#0d171e", (0, 0, 1280, 60))
        pg.draw.rect(screen, "#16181e", (437, 239, 406, 238), border_radius=8)
        label(screen, "EXIT   /   3 DIGITS", (460, 258), MINT, 34)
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
    """結末と音の共通サンプル。"""

    def step_story(self, scene: str, action: str, caught: bool, unlocked: bool) -> str:
        """捕獲を優先し、次のシーン名を返す。"""
        if caught:
            return "caught"
        if unlocked:
            return "clear"
        return scene

    def draw_story(self, screen: pg.Surface, scene: str, elapsed: float) -> None:
        """結果と再開の操作方法を表示する。"""
        screen.blit(background(scene), (0, 0))
        screen.fill("#0d171e", (420, 262, 440, 171))
        label(screen, "ESCAPED" if scene == "clear" else "CAUGHT", (493, 285), MINT, 67)
        label(screen, "R   Restart          Esc   Quit", (508, 387))

    def play_cue(self, cue: str, muted: bool) -> None:
        """Eの追加演出用。共通音はGameが再生する。"""
        pass


# ===== COMMON : representative only ===========================
class Game:
    """共通部だけが状態を書き換える。担当間の直接呼び出しはしない。"""

    def __init__(self) -> None:
        """共通設定を初期化してゲームを開始する。"""
        self.player = PlayerSprite()
        self.muted = False
        self.audio = Audio()
        self.portrait = pg.transform.smoothscale(
            pg.image.load("fig/common/portrait.png").convert_alpha(), (180, 270))
        self.font = japanese_font(22)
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
        self.intro = 0
        self.elapsed = 0.0

    def travel(self, floor: int) -> None:
        """到着地点と敵だけをリセットし、取得済みの数字は保持する。"""
        stair = "D" if floor > self.floor else "U"
        self.floor = floor
        self.world = self.map.build_map(floor)
        self.ai = KokatonAI()
        s = self.state
        s.pos = pg.Vector2(self.world.points[stair].center) + (0, TILE)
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
            sample = self.audio.sfx.get(scene)
            if sample and not self.muted:
                sample.play()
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
            self.audio.mute(self.muted)
        if self.intro < len(INTRO):
            if f.action == "enter" or self.elapsed >= INTRO[self.intro][3]:
                self.intro += 1
                self.elapsed = 0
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
                if s.scene == "search" and self.search.bag.view:
                    self.search.bag.view = ""
                    return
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
        if key in ("U", "D") and not s.hidden:
            if key == "D" and self.floor == 1 and not self.alert:
                return
            self.travel(self.floor + (1 if key == "U" else -1))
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
        track = s.scene
        if self.intro < len(INTRO):
            track = "intro"
        elif s.scene in ("field", "arrival", "warning"):
            track = "chase" if s.chasing or s.scene == "warning" else "field"
        self.audio.switch(track, self.muted)
        if self.intro < len(INTRO):
            name, jp, en, _ = INTRO[self.intro]
            screen.blit(background(name), (0, 0))
            if self.intro == 1 and self.elapsed < .85:
                return
            if self.intro in (1, 2):
                screen.blit(self.portrait, (1040, 311))
            self.caption(screen, jp + "    [Enter]", en + "    [Enter]")
            return
        if s.scene == "arrival":
            screen.blit(background(("storage", "hall", "lab")[self.floor]), (0, 0))
            self.caption(screen, ("地下倉庫", "1階 玄関", "2階 研究室")[self.floor],
                         ("B1   Storage", "1F   Entrance", "2F   Laboratory")[self.floor])
            return
        if s.scene not in ("field", "warning", "search", "keypad"):
            self.story.draw_story(screen, s.scene, self.elapsed)
            return
        if s.scene in ("field", "warning"):
            self.map.draw_field(screen, self.world, s.pos.copy(), "floor")
            if self.alert or s.scene == "warning":
                self.ai.draw_enemy(screen, s.enemy)
            if not s.hidden:
                self.player.draw(screen, s.pos)
            self.map.draw_field(screen, self.world, s.pos.copy(), "shade")
            if s.scene == "warning":
                self.caption(screen, "こうかとんが追ってくる！ 事務室・資料室・地下の数字を集め、1階のXから脱出しよう。Enterで開始",
                             "Run from Kokaton! Collect clues on 1F, 2F and B1. Escape via X on 1F.   Enter to start")
                return
            key = near_target(s.pos, self.world)
            hint = "WASD / Arrows   Move       E   Use       R   Restart       Esc   Quit"
            if key in ("U", "D"):
                hint = "E   Upstairs" if key == "U" else "E   Downstairs"
                if key == "D" and self.floor == 1 and not self.alert:
                    hint = "Locked    /    Visit the laboratory upstairs first"
            elif key == "H":
                hint = "E   Leave hiding spot" if s.hidden else "E   Hide"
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
        label(screen, ("B1", "1F", "2F")[self.floor] + "    UP / DN   Stairs    H   Hide    X   Exit", (460, 22), "#a3b4b9", 23)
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
        label(screen, f"Found: {sorted(found)}", (998, 680), MINT)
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
        os.environ["SDL_AUDIODRIVER"] = "dummy"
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
    """3階層を実際の移動処理で歩き、取得・入力・再開まで検証する。"""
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
    for _ in INTRO:
        send("enter")
    assert s.scene == "field" and g.intro == len(INTRO)
    for vec in ((1, 0), (1, 1)):
        moved = move_player(s.pos, FrameInput(.05, pg.Vector2(vec)), g.world)
        assert abs(moved.distance_to(s.pos) - 9) < .001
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
    def stairs(key: str, floor: int) -> None:
        """確認画面を経由して階段の接続先まで検証する。"""
        walk(key)
        send("use")
        assert g.floor == floor and s.scene == "arrival"
        send("enter")
        if s.scene == "warning":
            send("enter")
        assert s.scene == "field"

    def collect(key: str) -> None:
        """空振りと調査成功の双方を確認する。"""
        walk(key)
        send("use")
        g.update(FrameInput(0, pg.Vector2(), click=(10, 90)))
        assert s.scene == "search"
        idx = int(key)
        _, door, item, _ = g.search.OBJECTS[idx]
        if idx == 1:
            for xy in ((640, 314), (765, 425), (1210, 88), (620, 385), (246, 421)):
                g.update(FrameInput(0, pg.Vector2(), click=xy))
                g.draw(screen)
            assert not g.search.pressed and g.search.stage == "hands"
            assert g.search.bag.held == ["letter"]
            send("delete")
            assert g.search.bag.view == "letter"
            send("enter")
            for hand in (1, 0, 2):
                xy = pg.Rect(g.search.HANDS[hand]).center
                g.update(FrameInput(0, pg.Vector2(), click=xy))
            assert g.search.stage == "solved"
        if not g.search.opened[idx]:
            g.update(FrameInput(0, pg.Vector2(), click=pg.Rect(door).center))
        for _ in range(20):
            g.update(FrameInput(.05, pg.Vector2()))
            g.draw(screen)
        g.update(FrameInput(0, pg.Vector2(), click=pg.Rect(item).center))
        assert s.scene == "field" and idx in s.found

    walk("D")
    send("use")
    assert g.floor == 1 and s.scene == "field"
    collect("0")
    collect("0")
    stairs("U", 2)
    assert g.alert
    collect("1")
    stairs("D", 1)
    stairs("D", 0)
    collect("2")
    assert len(s.found) == 3
    stairs("U", 1)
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
