# 青鳥｜図書館棟版・再同期の手順

2026-12-22 更新。旧版のWordと各担当資料のうち、仮マップ・敵なし・素材なしの記述はこのページで更新する。

## 再同期

作業途中の変更を自分の機能ブランチにコミットしておく。GitHub の自分の fork の main で Sync fork → Update branch を選ぶ。独自の変更があるときは破棄しない。Ubuntu では自分の機能ブランチを開いて次を実行する。

```bash
git status
git fetch origin
git merge origin/main
uv run aoitori.py --self-test
uv run aoitori.py
```

本家で直接作業する場合も同じ。新規なら更新後の origin/main から自分のブランチを作る。衝突した場合は担当クラス以外の差分を確認してから解消する。既存作業のない人は新しいブランチから始めるとよい。

## 編集範囲

|担当|クラス|fig と sound 配下の専用ディレクトリ|
|---|---|---|
|橘田|CampusMap|A_map|
|竹内|KokatonAI|B_enemy|
|小林|Investigation|C_search|
|徳田|ExitLock|D_lock|
|鈴木|Story|E_story|

共通担当が Game、PlayerSprite、main、fig/common を管理。個人作業は自分のクラスと専用ディレクトリ、README の自分の節に限定。未使用の .gitkeep は残してよい。合流前に個人実装分と共通のサンプルを区別する。

- A は build_map(floor=1) で1〜4の指定に応える。外周を壁にし、各階に S G L H を1つずつ置く。到着点 (18,3) を空ける。出口Xは1階のみ。階別の points は存在するキーのみ。1階の屋外への戻り制限は共通部で制御。
- B は階ごとに再生成。共通版の最短経路追跡をベースに、実際の巡回・見失い・難易度調整を行う。提供原画 0.webp〜9.webp は fig/B_enemy/ に配置。未配置なら影になる。番号は向きを意味すると仮定しない。実際の絵柄に合わせて採用するコマを調整する。
- C は調査ID 0＝4階返却台、1＝3階テーブル、2＝2階窓口前。文字列のIDを受け、整数で返す。Dは階を参照せず found と code を使用。--test-c と --test-d は従来通り。
- E は既存の Story の開始・結末・音声を担当。lift / arrival / warning は Game が担当。夜景は fig/common/night.png の左上から行順で1〜4階。主人公の立ち絵は portrait.png、歩行は player.png の16×24px、下左右上の4行、待機と左右の足の3列。
- --self-test は追跡による捕獲を止めて4フロアの移動と解除を確認。実機での追跡・捕獲・時間計測は別途必要。初見3〜5分を目標にする。

## ロケーション資料

大学の[図書館棟案内](https://jyuken.teu.ac.jp/campus/map/daigaku/006611.html)と[館内図](https://www.teu.ac.jp/lib/guide/floorguide/)を参照。階の用途を取り入れたゲーム用配置。封鎖と夜間の場面は創作。生成した4場面はゲーム用で、大学の実写ではない。

- 1F [広報課1](https://jyuken.teu.ac.jp/campus/images/2022/006611_02_1_2022.jpg)・[広報課2](https://jyuken.teu.ac.jp/campus/images/2022/006611_02_2_2022.jpg)
- 2F [キャリアコーオプセンター・就職資料室](https://jyuken.teu.ac.jp/campus/images/2019/006611_03_1.jpg)・学務課は上記棟案内参照。閉鎖中の写真は未確認。
- 3F [ラウンジ](https://www.teu.ac.jp/albums/528/abm00001066.webp)
- 4F [円形書架](https://www.teu.ac.jp/infomation/2025/images/lib_renewal01.jpg)
