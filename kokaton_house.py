"""研究棟Aの13階 — 5フロアを移動する共通ベース。"""
import os
from pathlib import Path

import pygame as pg

os.chdir(os.path.dirname(os.path.abspath(__file__)))

TILE = 40
SIZE = (1000, 640)
START = (2, 9)
EXIT = (22, 9)
FLOORS = (3, 4, 5, 12, 13)
ROOMS = {
    3: ("302", "303", "BRIDGE"),
    4: ("402", "403", "404"),
    5: ("502", "503", "DETOUR"),
    12: ("LAB", "1207", "LAB"),
    13: ("???", "1307", "???"),
}


def tile(pos: tuple[int, int]) -> pg.Rect:
    """列・行を画面上の矩形に変換する。"""
    return pg.Rect(pos[0] * TILE, pos[1] * TILE, TILE, TILE)


class Floor:
    """通行可能な床から描画と衝突判定を作る。"""

    def __init__(self, number: int) -> None:
        self.number = number
        self.cells: set[tuple[int, int]] = set()
        for x in range(1, 24):
            top = 7 + abs(x - 12) // 5
            for y in range(top, top + 3):
                self.cells.add((x, y))
        for center in (5, 12, 19):
            self.open_area(center - 3, 2, 7, 4)
            self.open_area(center, 6, 1, 4)
        if number == 4:
            self.open_area(8, 7, 9, 7)
            self.cells.difference_update(pg_grid(11, 9, 3, 3))
        if number == 5:
            self.open_area(8, 9, 9, 5)
            # 中央を塞ぎ、下側に迂回路を残す。
            self.cells.difference_update(pg_grid(12, 6, 1, 6))
        self.walls = [tile(p) for p in pg_grid(0, 0, 25, 16)
                      if p not in self.cells]

    def draw(self, screen: pg.Surface, font: pg.font.Font) -> None:
        """階ごとの通路、部屋番号、出口を描く。"""
        screen.fill((10, 16, 28))
        color = (83, 47, 65) if self.number == 13 else (40, 64, 79)
        for pos in self.cells:
            screen.fill(color, tile(pos).inflate(-1, -1))
        for x, name in zip((5, 12, 19), ROOMS[self.number]):
            label = font.render(name, True, "#bedce4")
            screen.blit(label, label.get_rect(center=tile((x, 3)).center))
        screen.fill("#f6bd60", tile(EXIT))
        screen.blit(font.render("EXIT", True, "#f6bd60"), (865, 328))
        title = f"{self.number}F    |    WASD / Arrows: Move     E: Exit tile     R: Restart     Esc: Quit"
        screen.blit(font.render(title, True, "white"), (36, 22))


def pg_grid(x: int, y: int, w: int, h: int) -> set[tuple[int, int]]:
    """長方形の範囲に含まれるタイル座標を返す。"""
    return {(i, j) for i in range(x, x + w) for j in range(y, y + h)}


class Player:
    """画像サイズと独立した当たり判定を持つ。"""

    def __init__(self) -> None:
        self.pos = pg.Vector2(tile(START).center)
        self.rect = pg.Rect(0, 0, 26, 26)
        self.rect.center = self.pos
        self.image = None
        for path in (Path("fig/0.webp"), Path("fig/0.png")):
            if path.is_file():
                try:
                    self.image = pg.image.load(str(path)).convert_alpha()
                    break
                except pg.error:
                    continue

    def move(self, direction: pg.Vector2, dt: float, floor: Floor) -> None:
        """斜め速度を揃え、軸ごとに壁を判定する。"""
        if not direction.length_squared():
            return
        delta = direction.normalize() * 180 * min(dt, 0.05)
        for axis in (0, 1):
            candidate = self.pos.copy()
            candidate[axis] += delta[axis]
            box = self.rect.copy()
            box.center = round(candidate.x), round(candidate.y)
            if box.collidelist(floor.walls) == -1:
                self.pos, self.rect = candidate, box

    def draw(self, screen: pg.Surface) -> None:
        """公式画像は原寸で表示し、素材がなければ丸を描く。"""
        if self.image is None:
            pg.draw.circle(screen, "#8fffe0", self.rect.center, 13)
        else:
            screen.blit(self.image, self.image.get_rect(midbottom=self.rect.midbottom))


# A: Lighting
# B: Investigation
# C: Pursuer
# D: Stealth
# E: Presentation


def main() -> None:
    """共通入力と階の切り替えを管理する。"""
    pg.display.init()
    pg.font.init()
    screen = pg.display.set_mode(SIZE)
    pg.display.set_caption("Kokaton | Floor 13")
    font = pg.font.Font(None, 28)
    clock = pg.time.Clock()
    levels = [Floor(n) for n in FLOORS]
    index, player = 0, Player()
    while True:
        dt = clock.tick(60) / 1000
        for event in pg.event.get():
            if event.type == pg.QUIT:
                return
            if event.type != pg.KEYDOWN:
                continue
            if event.key == pg.K_ESCAPE:
                return
            if event.key == pg.K_r:
                index, player = 0, Player()
            elif (event.key == pg.K_e and index < len(levels)
                  and tile(EXIT).collidepoint(player.rect.center)):
                index, player = index + 1, Player()
        if index == len(levels):
            screen.fill("#0a101c")
            screen.blit(font.render("ESCAPED    |    R: Restart    Esc: Quit", True, "white"), (300, 300))
        else:
            floor = levels[index]
            keys = pg.key.get_pressed()
            direction = pg.Vector2(
                (keys[pg.K_d] or keys[pg.K_RIGHT]) - (keys[pg.K_a] or keys[pg.K_LEFT]),
                (keys[pg.K_s] or keys[pg.K_DOWN]) - (keys[pg.K_w] or keys[pg.K_UP]),
            )
            # D: 移動前にダッシュ・隠密を判定
            player.move(direction, dt, floor)
            # B: 調査と解錠
            # C: 追跡と接触
            floor.draw(screen, font)
            player.draw(screen)
            # A: 照明
            # E: HUDと音声
        pg.display.flip()


if __name__ == "__main__":
    try:
        main()
    finally:
        pg.quit()
