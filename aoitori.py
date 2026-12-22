"""青鳥（Group03）第5回共通ベース。起動は python aoitori.py。"""
import math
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
    """館の地形、タイル描画、照明とロッカーを担当する。"""

    FLOORS = {
        0: (
            "################################",
            "#.k.2..#....g#....#.....#......#",
            "#............#....#.....#......#",
            "#......#..####....#..k.........#",
            "#......#.....#....#.....#......#",
            "###.#####.#####.######.####.####",
            "#l...####........#####.......###",
            "#.........#............G.......#",
            "#...........####.......####....#",
            "#####.#####.####.###.########.##",
            "#......#.....#...l#.....#...U..#",
            "#......#.....#....####..#......#",
            "#.H....#.....#..........#......#",
            "#......#.....#.S..#.....#..g...#",
            "################################",
        ),
        1: (
            "################################",
            "#d.....#.b...#....#.....#......#",
            "#.....0#.....#.U..#..c..#......#",
            "####...#.....#..........#......#",
            "#......#.....#....#.....#....p.#",
            "####.######.###..###.#######.###",
            "#...........###........####...l#",
            "#.....#.................#......#",
            "#l..#####........####..........#",
            "##.#######.####..#####.###.#####",
            "#......#.....#....#.....#...D..#",
            "#H.....#.....#....#..G..###....#",
            "#............#.S..#............#",
            "#......#....t#.X..#.....#......#",
            "################################",
        ),
        2: (
            "################################",
            "#.....b#.....#....#.....#v.....#",
            "#......#.....#.D..####..#......#",
            "#............#....#.....#......#",
            "#......#....b#..........#......#",
            "#####.###.######.####.#######.##",
            "#####...l....###.......#####...#",
            "#..........#.............#.....#",
            "#.....#####.......##..........l#",
            "###.########.#.#####.######.####",
            "#.1....#.....#....#....H#......#",
            "#......#..........#............#",
            "#...####.....#....#.....#...Gk.#",
            "#......#.....#.S..#.....#......#",
            "################################",
        ),
    }
    # 記号とタイルシートの番号。家具は共通マップへ渡すときに障害物にする。
    FURNITURE = {"d": 8, "b": 9, "k": 11, "c": 12, "p": 14, "t": 15,
                 "v": 16, "m": 17, "a": 19, "l": 21, "f": 23, "g": 29}
    OBJECTS = {"0": 8, "1": 23, "2": 18, "H": 10, "X": 22, "U": 24, "D": 25}
    ROOMS = (
        ("POWER", "STORAGE", "PUMPS", "TANK", "CELLAR", "BOILER", "DUCT", "STAIRS"),
        ("OFFICE", "STUDY", "PARLOR", "SALON", "TEA ROOM", "DINING", "PANTRY", "STAIRS"),
        ("STACKS", "LAB", "WARD", "STORE", "ARCHIVE", "FILES", "CLOSET", "ATTIC"),
    )

    def __init__(self) -> None:
        sheet = pg.image.load("fig/A_map/manor.png").convert_alpha()
        self.tiles = [pg.transform.scale(
            sheet.subsurface((i % 8 * 20, i // 8 * 20, 20, 20)), (TILE, TILE))
            for i in range(32)]
        self.beam = self._glow(144, (153, 190, 228))
        self.dim = self._glow(78, (34, 53, 77))
        self.view = pg.Surface((512, 240))
        self.shadow = pg.Surface((TILE, TILE), pg.SRCALPHA)
        self.shadow.fill((7, 4, 10, 100))
        self.mask = pg.Surface(SIZE)
        self.rng = random.Random()
        self.floor = 1
        self.hidden = False

    @staticmethod
    def _glow(radius: int, color: tuple[int, int, int]) -> pg.Surface:
        """低解像度で同心円を描いて拡大し、光の縁を滑らかにする。"""
        glow = pg.Surface((129, 129))
        for distance in range(64, -1, -1):
            weight = (1 - (distance / 64) ** 2) ** 2
            shade = tuple(round(channel * weight) for channel in color)
            pg.draw.circle(glow, shade, (64, 64), max(1, distance))
        return pg.transform.smoothscale(glow, (radius * 2, radius * 2))

    def _room(self, x: int, y: int) -> tuple[str, int]:
        """タイル座標に対応する部屋名と環境光を返す。"""
        if 6 <= y <= 8:
            return "CORRIDOR", 8
        if 13 <= x <= 18:
            return ("ENTRANCE" if self.floor == 1 and y > 8 else "LANDING"), 12
        col = sum(x > edge for edge in (7, 18, 24))
        return self.ROOMS[self.floor][col + 4 * (y > 8)], (5, 11, 6, 8)[col]

    def build_map(self, floor: int = 1) -> MapData:
        """描画と衝突に同じ配置を使用し、Bには従来の記号だけを渡す。"""
        self.floor = floor
        self.hidden = False
        layout = self.FLOORS[floor]
        symbols = {char: "=" for char in self.FURNITURE}
        symbols["r"] = "."
        table = str.maketrans(symbols)
        world = base_map(tuple(row.translate(table) for row in layout))
        self._prepare(layout)
        return world

    def _prepare(self, layout: tuple[str, ...]) -> None:
        """階に入った時だけ床・家具・固定照明を合成する。"""
        self.base = pg.Surface(SIZE)
        self.ambient = pg.Surface(SIZE)
        self.base.fill("#0d171e")
        self.ambient.fill("white")
        props = []
        lamps = []
        for y, row in enumerate(layout):
            for x, ch in enumerate(row):
                rect = cell(x, y)
                room, level = self._room(x, y)
                self.ambient.fill((level, level+4, level+14), rect)
                tile = 2 if self.floor == 0 or room == "LAB" else (x + y) % 2
                if room in ("ARCHIVE", "TEA ROOM"):
                    tile = 3
                if ch == "r" or (ch == "S" and self.floor == 1):
                    tile = 6
                if ch == "#":
                    tile = self._wall(x, y)
                self.base.blit(self.tiles[tile], rect)
                if ch == "l":
                    lamps.append(rect.center)
                if ch in self.FURNITURE or ch in self.OBJECTS or ch == "#":
                    props.append((ch, rect))
        for ch, rect in props:
            self.base.blit(self.shadow, rect.move(4, 6))
        for ch, rect in props:
            if ch != "#":
                number = self.OBJECTS[ch] if ch in self.OBJECTS else self.FURNITURE[ch]
                self.base.blit(self.tiles[number], rect)
        self._age_floor(layout)
        self.unsteady = lamps
        # 電源の切れた館。ランプは普段消灯している。
        self.base.blit(pg.transform.grayscale(self.base), (0, 0))
        self.sight = pg.Surface(SIZE)
        self.last_cell = None
        self.flicker_until = 0
        self.next_flicker = pg.time.get_ticks() + self.rng.randint(1300, 3200)
        self.bad_lamp = 0

    def _age_floor(self, layout: tuple[str, ...]) -> None:
        """床の傷、壁際の影、敷居を入階時に一度だけ描く。"""
        rng = random.Random(810 + self.floor)
        wear = pg.Surface(SIZE, pg.SRCALPHA)
        for y, row in enumerate(layout):
            for x, ch in enumerate(row):
                if ch not in ".SG":
                    continue
                rect = cell(x, y)
                if layout[y - 1][x] == "#":
                    for dy in range(10):
                        pg.draw.line(wear, (0, 0, 0, 155 - dy * 15),
                                     (rect.left, rect.top + dy), (rect.right - 1, rect.top + dy))
                if row[x - 1] == "#":
                    wear.fill((0, 0, 0, 80), (rect.left, rect.top, 5, TILE))
                if y in (5, 9):
                    wear.fill((8, 10, 13, 175), (rect.left, rect.centery - 3, TILE, 6))
                    wear.fill((176, 185, 190, 92), (rect.left, rect.centery, TILE, 1))
                elif rng.random() < .21:
                    u, v = rect.center
                    for _ in range(4):
                        end = (u + rng.randint(-6, 6), v + rng.randint(2, 5))
                        pg.draw.line(wear, (0, 0, 0, 145), (u, v), end, 2)
                        u, v = end
        self.base.blit(wear, (0, 0))

    def _wall(self, x: int, y: int) -> int:
        """地階は配管と石壁、上階は木壁・障子・窓・額縁を組み合わせる。"""
        if self.floor == 0:
            return 31 if x % 7 == 1 else 5
        if y == 0 and x in (3, 7, 14, 17, 24, 28):
            return 27
        if y in (7, 8) and 0 < x < 10:
            return 7
        if y == 0 and x in (10, 20):
            return 28
        if (x, y) in ((5, 14), (26, 14)):
            return 30
        return 4

    @staticmethod
    def _light(target: pg.Surface, glow: pg.Surface, center: tuple[int, int]) -> None:
        target.blit(glow, glow.get_rect(center=center), special_flags=pg.BLEND_RGB_ADD)

    def _visibility(self, center: tuple[int, int]) -> None:
        """近傍の各マスへ視線を伸ばす。壁の手前までを表示する。"""
        x, y = center[0] // TILE, (center[1] - 60) // TILE
        if self.last_cell == (x, y):
            return
        self.last_cell = (x, y)
        self.sight.fill("black")
        layout = self.FLOORS[self.floor]
        room = self._room(x, y)[0]
        for j in range(max(0, y - 5), min(15, y + 6)):
            for i in range(max(0, x - 5), min(32, x + 6)):
                steps = 4 * max(abs(i - x), abs(j - y))
                for k in range(1, steps):
                    u = round(x + (i - x) * k / steps)
                    v = round(y + (j - y) * k / steps)
                    if (u, v) != (i, j) and layout[v][u] == "#":
                        break
                else:
                    # 敷居に立てば次の部屋が見え、離れると闇に戻る。
                    light = 255
                    if layout[j][i] != "#" and self._room(i, j)[0] != room:
                        distance = max(abs(i - x), abs(j - y))
                        light = {1: 240, 2: 115, 3: 38}.get(distance, 0)
                    self.sight.fill((light,) * 3, cell(i, j))

    def draw_field(self, screen: pg.Surface, world: MapData,
                   pos: pg.Vector2, layer: str) -> None:
        """人物の背後に地形、手前に光と操作対象を描く。HUDは暗くしない。"""
        if layer == "floor":
            screen.blit(self.base, (0, 60), (0, 60, 1280, 600))
            if self.hidden:
                screen.blit(self.tiles[26], world.points["H"])
            return
        if layer != "shade":
            return
        now = pg.time.get_ticks()
        if self.unsteady and now >= self.next_flicker:
            self.bad_lamp = self.rng.randrange(len(self.unsteady))
            self.flicker_until = now + self.rng.randint(110, 320)
            self.next_flicker = now + self.rng.randint(1700, 4700)
        center = body(pos).center
        self._visibility(center)
        self.mask.blit(self.ambient, (0, 0))
        if self.unsteady and now < self.flicker_until:
            self._light(self.mask, self.dim, self.unsteady[self.bad_lamp])
        self._light(self.mask, self.beam, center)
        if self.hidden:
            # ルーバーの隙間だけが明るく残る。操作表示は後から描く。
            self.mask.fill((67, 76, 89), special_flags=pg.BLEND_RGB_MULT)
            for dy in (-30, 0, 30):
                slit = pg.Rect(center[0] - 100, center[1] + dy - 6, 200, 12)
                self.mask.fill((52, 62, 72), slit, special_flags=pg.BLEND_RGB_ADD)
        self.mask.blit(self.sight, (0, 0), special_flags=pg.BLEND_RGB_MULT)
        screen.blit(self.mask, (0, 60), (0, 60, 1280, 600), special_flags=pg.BLEND_RGB_MULT)
        focus = near_target(pos, world)
        for key, rect in world.points.items():
            if key == focus or (not self.hidden and pos.distance_to(rect.center) < 94
                                    and self.sight.get_at(rect.center).r >= 180):
                if key == focus:
                    pg.draw.rect(screen, "#bfd4e2", rect.inflate(4, 4), 2, 4)
                badge = {"U": "UP", "D": "DN", "0": "1", "1": "2", "2": "3"}.get(key, key)
                screen.fill("#191720", (rect.x+7, rect.y-6, 26, 17))
                label(screen, badge, (rect.x + (10 if len(badge) > 1 else 16), rect.y-4),
                      "#c6dbe5" if key == focus else "#8599ad", 18)
        # 敵と主人公も含めて切り出す。判定は元の座標系のまま。
        camera = self.view.get_rect(center=center)
        self.view.fill("black")
        area = camera.clip(pg.Rect(0, 60, 1280, 600))
        self.view.blit(screen, (area.x - camera.x, area.y - camera.y), area)
        screen.blit(pg.transform.scale(self.view, (1280, 600)), (0, 60))
        room, _ = self._room(int(pos.x // TILE), int((pos.y-60) // TILE))
        label(screen, "HIDDEN" if self.hidden else room, (1070, 682), MINT, 24)

    def toggle_hide(self, key: str, pressed: bool, hidden: bool) -> bool:
        """Hの隣でEを押すと切り替える。Gameが移動停止と敵への通知を担当。"""
        self.hidden = not hidden if key == "H" and pressed else hidden
        return self.hidden


class StartScreen:
    """橘田担当。開始前だけ動作し、終了時に音源を解放する。"""

    def __init__(self) -> None:
        try:
            source = pg.image.load("fig/A_map/manor_night.webp").convert()
        except (pg.error, OSError):
            source = self._hillside()
        scale = max(1280 / source.get_width(), 720 / source.get_height())
        full = pg.transform.smoothscale(source, (round(source.get_width() * scale),
                                                  round(source.get_height() * scale)))
        crop = pg.Rect(0, 0, *SIZE)
        crop.center = full.get_rect().center
        self.back = full.subsurface(crop).copy()
        self.back.fill((165, 191, 218), special_flags=pg.BLEND_RGB_MULT)
        self.shade = pg.Surface(SIZE, pg.SRCALPHA)
        for x in range(1280):
            alpha = int(24 + 193 * max(0, 1 - x / 560))
            pg.draw.line(self.shade, (2, 6, 10, alpha), (x, 0), (x, 719))
        self.rng = random.Random()
        self.rain = [(self.rng.randrange(1280), self.rng.randrange(780),
                      self.rng.randint(370, 560) if i < 150 else self.rng.randint(740, 940))
                     for i in range(202)]
        self.fog = CampusMap._glow(140, (10, 13, 16))
        self.fog = pg.transform.smoothscale(self.fog, (1120, 190))
        self.flash_at = self.rng.randint(4000, 12000)
        self.gate = pg.font.Font(None, 32).render("Press ENTER", True, "#c8d8f0")
        self.ui = pg.Surface(SIZE, pg.SRCALPHA)
        font = japanese_font(114)
        title = font.render("青 鳥", True, "#d2e5ef") if font else (
            pg.font.Font(None, 106).render("AOITORI", True, "#d2e5ef"))
        self.ui.blit(title, (110, 187))
        label(self.ui, "A  O  I  T  O  R  I   /   03" if font else "GROUP  03",
              (118, 158), "#849dae", 22)
        self.start = pg.Rect(118, 464, 278, 58)
        self.music = None
        try:
            if not pg.mixer.get_init():
                pg.mixer.init()
            self.music = pg.mixer.Sound("sound/A_map/title.wav")
            self.music.set_volume(0.44)
        except (OSError, pg.error):
            pass

    @staticmethod
    def _hillside() -> pg.Surface:
        """館の手前から谷越しに片柳研究所棟を望む架空の夜景。"""
        sky = pg.Surface(SIZE)
        for y in range(720):
            haze = max(0, 1 - abs(y - 402) / 404)
            shade = round(9 + 53 * haze)
            pg.draw.line(sky, (shade, shade + 6, shade + 12), (0, y), (1280, y))
        rng = random.Random(27)
        for layer in range(3):
            ridge = [(x, round(315 + layer * 42 + 37 * math.sin(x / 89 + layer)
                               + rng.uniform(-5, 5))) for x in range(0, 840, 5)]
            tone = 42 - layer * 7
            pg.draw.polygon(sky, (tone, tone + 6, tone + 11), ridge + [(840, 720), (0, 720)])
        # 塔のガラス屋根、連続窓、左右の低層棟。手前の樹林で基部を隠す。
        pg.draw.rect(sky, "#19232d", (386, 368, 216, 38))
        pg.draw.rect(sky, "#151d25", (472, 292, 44, 114))
        pg.draw.polygon(sky, "#212f39", [(476, 292), (494, 277), (512, 292)])
        pg.draw.lines(sky, "#657781", False, [(476, 292), (494, 277), (512, 292)])
        for x in range(480, 511, 6):
            pg.draw.line(sky, "#33434c", (494, 278), (x, 292))
            pg.draw.line(sky, "#26313a", (x, 297), (x, 368))
        for x in range(390, 600, 7):
            for y in range(302 if 472 < x < 516 else 374, 393, 9):
                if rng.random() < .14:
                    pg.draw.rect(sky, "#98a49f", (x, y, 3, 2))
        pg.draw.ellipse(sky, "#627982", (488, 367, 12, 26))
        for x in range(720):
            top = round(404 - abs(x - 490) * .31 - rng.uniform(0, 18))
            pg.draw.line(sky, "#0c1219", (x, top), (x, 720))
        # 保持した縦横比で館を右へ寄せ、境目だけを霧に溶かす。
        house = background("outside").convert_alpha()
        for x in range(460):
            alpha = max(0, round(255 * (x - 320) / 140))
            house.fill((255, 255, 255, alpha), (x, 0, 1, 720),
                       special_flags=pg.BLEND_RGBA_MULT)
        sky.blit(house, (205, 0))
        return sky

    def _night(self, screen: pg.Surface, ms: int) -> None:
        """夜景のズーム、風雨、霧と雷をタイトル文字の奥に描く。"""
        seconds = ms / 1000
        zoom = round(9 * (1 - math.cos(math.tau * seconds / 24)))
        scene = pg.transform.scale(self.back, (1280 + 2 * zoom, 720 + zoom))
        screen.blit(scene, (-zoom, -zoom // 2))
        age = ms - self.flash_at
        if age > 260:
            self.flash_at = ms + self.rng.randint(4000, 12000)
        elif age >= 0:
            light = max(0, 1 - abs(age - 40) / 60, .54 - abs(age - 160) / 160)
            screen.fill((int(41 * light), int(54 * light), int(69 * light)),
                        special_flags=pg.BLEND_RGB_ADD)
            if light > .28:
                pg.draw.circle(screen, "#0a1017", (857, 476), 6)
                pg.draw.ellipse(screen, "#0a1017", (848, 481, 18, 46))
        drift = 118 * seconds - 80 * math.cos(math.tau * seconds / 6.8)
        for x, y, speed in self.rain:
            px = int((x + drift) % 1300) - 10
            py = int((y + seconds * speed) % 780) - 30
            near = speed > 600
            pg.draw.line(screen, "#566878" if near else "#303e4b", (px, py),
                         (px + (4 if near else 2), py + (21 if near else 9)))
        offset = int(230 * math.sin(math.tau * seconds / 36))
        screen.blit(self.fog, (100 + offset, 438), special_flags=pg.BLEND_RGB_ADD)
        screen.blit(self.shade, (0, 0))
        screen.blit(self.ui, (0, 0))

    def run(self, screen: pg.Surface) -> bool:
        """開始はEnter・Space・クリック。Mはタイトル曲だけを切り替える。"""
        clock = pg.time.Clock()
        muted = False
        started = None
        try:
            while True:
                clock.tick(60)
                now = pg.time.get_ticks()
                for event in pg.event.get():
                    if event.type == pg.QUIT:
                        return False
                    if event.type == pg.KEYDOWN:
                        if event.key == pg.K_ESCAPE:
                            return False
                        if event.key == pg.K_m and self.music:
                            muted = not muted
                            self.music.set_volume(0 if muted else 0.44)
                    key = event.type == pg.KEYDOWN and event.key in (pg.K_RETURN, pg.K_SPACE)
                    click = event.type == pg.MOUSEBUTTONDOWN and event.button == 1
                    if key or click:
                        if started is None:
                            started = now
                            if self.music:
                                self.music.play(loops=-1, fade_ms=300)
                        elif now - started >= 1500:
                            return True
                if started is None or now - started < 1500:
                    screen.fill("#05070b")
                    if started is None:
                        self.gate.set_alpha(140 + int(115 * abs(math.sin(now * .002827))))
                        screen.blit(self.gate, self.gate.get_rect(center=(640, 360)))
                    pg.display.flip()
                    continue
                self._night(screen, now - started - 1500)
                hover = self.start.collidepoint(pg.mouse.get_pos())
                color = "#e5f5fc" if hover else "#92afc1"
                pg.draw.line(screen, color, self.start.bottomleft, self.start.bottomright)
                label(screen, "START    /    ENTER", (122, 482), color, 31)
                sound = "OFF" if muted or not self.music else "ON"
                label(screen, f"M   MUSIC {sound}       ESC   QUIT", (120, 572), "#8293a3", 21)
                pg.display.flip()
        finally:
            if self.music:
                self.music.fadeout(250)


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
        text = "Enter   Test clear" if ready else "Collect 3 clues first"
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
        self.alert = self.alert or floor == 2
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
                if clue is not None:
                    if clue in s.found:
                        self.apply_result("field")
                    else:
                        s.found.add(clue)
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
            if key == "D" and self.floor == 1 and not self.alert:
                return
            self.travel(self.floor + (1 if key == "U" else -1))
        elif key == "H":
            was_hidden = s.hidden
            s.hidden = self.map.toggle_hide(key, True, s.hidden)
            if s.hidden != was_hidden:
                self.transition("hide" if s.hidden else "leave_hide", "field")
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
                if key == "D" and self.floor == 1 and not self.alert:
                    hint = "Locked    /    Visit the laboratory upstairs first"
            elif key == "H":
                hint = "E   Leave" if s.hidden else "E   Hide spot"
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
    if not StartScreen().run(screen):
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
    walk("H")
    assert near_target(s.pos, g.world) == "H"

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
    stairs("U", 2)
    collect("1")
    stairs("D", 1)
    stairs("D", 0)
    collect("2")
    assert s.found == {0, 1, 2}
    stairs("U", 1)
    walk("X")
    send("use")
    send("enter")
    assert s.scene == "clear"
    send("restart")
    assert not g.state.found and g.state.scene == "field" and g.floor == 1
    # テスト用インスタンスだけにダミーの長さを設定。映像素材は不要。
    g.story.CUTSCENES = {"floor_2": 1.0, "first_encounter": 2.0, "ending": 1.0,
                         "travel_2_1": 1.0, "intro": 1.0, "manor_entry": 1.0}
    g.story.REPEAT = frozenset({"travel_2_1"})
    g.seen_events.clear()
    g.transition("intro", "field", "manor_entry")
    assert g.state.scene == "movie/intro"
    send("enter")
    assert g.state.scene == "movie/manor_entry"
    send("enter")
    g.travel(2)
    assert g.state.scene == "movie/floor_2"
    send("enter")
    assert g.state.scene == "movie/first_encounter"
    before = g.state.pos.copy(), g.state.enemy
    g.update(FrameInput(.25, pg.Vector2(1, 0), "use"))
    assert (g.state.pos, g.state.enemy) == before
    send("enter")
    assert g.state.scene == "field"
    for _ in range(2):
        g.travel(1)
        assert g.state.scene == "movie/travel_2_1"
        send("enter")
        g.travel(2)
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
