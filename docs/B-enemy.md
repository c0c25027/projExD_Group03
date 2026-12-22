# 竹内｜こうかとんの移動・追跡

**今回のゴール**　こうかとんが壁を避けて移動し、主人公を発見・追跡・見失い、接触時は捕獲を通知する。

[同期手順](manor.md) ・ [素材](assets.md) ・ [共通API](common.md)

## 最初に作るもの

1. `fig/common/kokaton/0.png` を等倍でGに描く。初回の通常起動では1階に敵は出ない。UPの隣でEを押して2階へ。
2. 移動、壁回避、視認、追跡と解除、接触の順で追加。現在地の単位は画面ピクセル。階移動でKokatonAIは再生成される。
3. `is_present(world, enemy) -> bool` を維持。標準では2階初到着時にTrue。登場を遅らせるなら、非表示中のstep_enemyは追跡Falseを返す。is_presentは1フレームに複数回呼ばれるためタイマーを進めない。
4. 初めてTrueになった時だけGameがEの first_encounter を通知する。終了まで移動・捕獲停止。E未実装なら即探索に進む。BからStoryや演出を直接呼ばない。

**完了チェック**　通常起動で2階へ進み、障害物の周りを1周、遮蔽、接触、Rで再試行。Aの隠密が未完成なら、次の独立チェックで隠密中の視認と接触を試す。捕獲後は共通の CAUGHT 表示で合格。

```bash
uv run python - <<'PY'
import pygame as pg
import aoitori as a
pg.display.init()
pg.display.set_mode(a.SIZE)
w = a.CampusMap().build_map(2)
b = a.KokatonAI()
p = pg.Vector2(w.enemy_spawn)
assert not b.can_see(w, w.enemy_spawn, p, True)
assert not b.check_catch(w.enemy_spawn, a.body(p), True)
pg.quit()
PY
```


[担当一覧](README.md) ・ [共通仕様](common.md) ・ [結合試験](testing.md)

編集範囲は [aoitori.py](../aoitori.py) の `KokatonAI` クラス内と、READMEの担当B節。素材は `fig/B_enemy/` に分ける。以下は実装目標。メソッドの引数はselfを省略している。

共通版では敵は不可視で捕獲なし。最初は仮の円と既存地図で移動を確認し、使用条件を確認済みの画像に差し替える。公式画像は縦横比・配色を維持し、流血などの加工はしない。

1. draw_enemy(screen, enemy) → None。enemyは画面上の中心座標。画像サイズと接触矩形を分け、描画だけを行う。
2. can_see(world, enemy, pos, hidden) → bool。隠密中はFalse。範囲内か調べ、敵と主人公を結ぶ線がworld.wallsと交差すれば新たに発見しない。
3. step_enemy(world, enemy, pos, hidden, dt) → (中心座標, 追跡中か)。巡回・追跡・最後に見た位置と見失い時間を自クラス内で管理。dt=0で歩数を増やさない。隠密時は追跡を解除する。
4. check_catch(enemy, player, hidden) → bool。playerはpg.Rect。隠密中は必ずFalse。接触の真偽だけを返し、結果画面を直接開かない。

## 実装の順序

仮地図のGから開始。通行可能な上下左右のタイルを使う。幅優先探索で次の1マスを求め、中心まで進んでから方向を変える案が扱いやすい。経路なしでは停止して次の目標を選ぶ。壁を無視して直進しない。
速度は巡回90、追跡145px/秒、発見距離240pxを調整用の初期案とする。主人公は180px/秒。視線が切れてから2秒で巡回へ。小数位置を自クラスに保持し、整数化による速度のずれを防ぐ。

## 単独確認

通常起動し、2階の仮のGで巡回→廊下で発見→角を曲がって2秒→解除を確認。隠密と接触も比較する。捕獲した瞬間の表示は仮のCAUGHTでよい。Aの完成マップ、Eの完成動画は不要。
