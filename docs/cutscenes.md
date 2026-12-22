# 途中演出を追加する手順

担当Eは [Story](../aoitori.py) 内の CUTSCENES にイベント名と秒数を登録し、draw_cutscene で同名の描画を追加する。初期値は空。ファイルだけ置いても再生されない。動画のデコードや音の再生は個人実装の範囲。

## 登録例

```python
CUTSCENES = {
    "manor_entry": 3.0,
    "floor_change": 1.0,
    "first_encounter": 4.0,
    "ending": 6.0,
}
REPEAT = frozenset({"floor_change"})
```

この例では館に入る場面は一度、階段移動は毎回、初遭遇は一度、クリア直前に結末を表示する。各場面の内容はEが決める。秒数だけ設定すると黒画面になるため、描画とセットで登録する。

## イベント一覧

|発生条件|イベント名（同時の場合は左から順）|復帰先|
|---|---|---|
|起動、R|intro → manor_entry → floor_1|1階の開始位置|
|階移動|floor_change → travel_移動元_移動先 → floor_移動先 → 地下なら basement → 初出現なら first_encounter|到着階|
|敵が遅れて出現|first_encounter|探索|
|追跡の開始、解除|chase_start、chase_end|探索|
|隠れる、出る|hide、leave_hide|探索|
|調査に入る|search_0、search_1、search_2|対応する調査画面|
|未取得の桁を発見|clue_0、clue_1、clue_2 のいずれか → 3つ揃うと all_clues|探索|
|出口を調べる|未収集なら exit_locked、全取得なら exit_ready|入力画面|
|解錠成功、捕獲|ending、capture|clear、caught|

地下は0。階指定は floor_0、floor_1、floor_2。方向指定は travel_1_2、travel_2_1、travel_1_0、travel_0_1。1階から2階へ初めて上がった場合、該当するものを登録順ではなく上表の順で再生する。階全体と方向別の両方を登録すると両方流れる。floor_1 は開始時も対象。帰還時だけなら travel_2_1 などを使う。

- 未登録・0秒は即通過。標準は1プレイ1回。毎回使うものだけ REPEAT に追加する。初遭遇・新規取得など、発生自体が1回の条件は繰り返さない。
- Enterは現在の1本のみスキップ。全演出終了まで移動と捕獲は停止。Rで待機列と履歴をリセット。Mは消音通知、Escは終了。
- 画像は fig/E_story/cutscenes/イベント名/、音は sound/E_story/cutscenes/イベント名/。独自イベントのフォルダも同じ規則で追加する。

## 特定の場所で演出する

Story.field_events が現在成立しているイベント名のタプルを返す。引数は floor、tile（左上が0,0）、found（取得IDの集合）、hidden、chasing。例えば次をメソッド内に置くと、1階で3桁取得済みの時に玄関付近へ入ったら door_shadow が発生する。

```python
x, y = tile
if floor == 1 and 13 <= x <= 17 and y >= 11 and len(found) == 3:
    return ("door_shadow",)
return ()
```

この名前も CUTSCENES と draw_cutscene に追加する。REPEAT に登録しても範囲内にいるだけでは再発火しない。いったん出て入り直すと再発火する。Aがマップを変えたら座標を合わせる。既存の入力や main の修正は不要。

## 動作確認

通常起動で入館→2階初到着→1階→2階と進み、初遭遇だけ一度か確認する。Enterで1本ずつ送る、演出中にRを押す、全桁取得後にXから脱出する場合も試す。共通版の --self-test では演出を仮登録して順序、停止、反復、時間満了、範囲への再進入を検査する。
