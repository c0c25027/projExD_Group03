# 鈴木｜イベント演出・音声

**今回のゴール**　導入・初遭遇・脱出の演出と音声を担当する。共通版は演出登録なし、音声初期化なし。

[同期手順](manor.md) ・ [素材](assets.md) ・ [共通API](common.md)

## 最初に試す順番

1. 通常起動で現在の1階開始を確認する。Storyだけを編集し、最初はfirst_encounterの描画1場面を登録して2階に上がる。
2. Bのis_presentは初期値True。Bの画像表示が未完成でも初遭遇イベントを試せる。1階へ戻って再度2階に上がっても再生せず、Rで再び有効になることを確認。
3. CとDが仮実装のままでも、1階・2階・地下の調査地点でE→Enter、1階XでE→Enterと進めればendingを確認できる。
4. introと結果画面、音声を順に追加。pg.mixer初期化に失敗した場合や曲が未配置でも進めるようにする。Mはmute、階段はarrival、追跡開始はchase、解除はfieldとしてplay_cueに届く。

**完了チェック**　各演出で時間満了とEnterの両方を試す。演出中は捕まらず、開けた扉や取得IDが保持されること、Rで音が二重再生されないことを確認。


共通版は無音で1階から開始する。演出の台詞、文字配置、画像、再生方法、音声はEが決める。編集は [aoitori.py](../aoitori.py) の Story、担当フォルダ、READMEのE節に限定できる。

**[全イベント一覧・階ごとの設定・特定の場所で発火させる手順](cutscenes.md)**

## 途中に演出を入れる

Story.CUTSCENES は空。例えば初遭遇を5秒、脱出を8秒にする場合、Story 内で次のように指定し、draw_cutscene に各場面の描画を追加する。秒数だけ登録すると黒い画面になるので描画と一緒に有効化する。

```python
CUTSCENES = {"first_encounter": 5.0, "ending": 8.0}
```

|イベント名|発火時点|終了先|
|---|---|---|
|intro|開始・Rで再開|1階|
|first_encounter|Bが最初に出現を通知した時。標準は初回2階到着時|出現時の探索位置|
|clue_0・clue_1・clue_2|Cが対応する調査IDを返した直後|探索|
|basement|地下への初到着|地下|
|ending|Dが解錠成功を返した直後|clear|
|capture|Bが捕獲を返した直後|caught|

- 未登録または0秒なら即通過。標準は1プレイ中1回。REPEATで反復可能。Rでリセットする。
- draw_cutscene(screen, event, elapsed) には描画先、上の名前、経過秒が届く。時間経過またはEnterで復帰。ゲーム内の移動・敵更新・接触判定・調査は停止する。Mは音声通知、Rは再開、Escは終了。sleepや独自ループは不要。
- step_story は通常の遷移先を返す。導入のために別途 intro を返す必要はない。draw_story は結果画面用。
- play_cue には演出開始時に movie/first_encounter 等、復帰時に field や clear 等が届く。音声初期化、BGM、効果音、消音はEの担当。未実装時は無音。
- Bは KokatonAI.is_present で出現時点を指定できる。標準は2階到着から有効。共通版の draw_enemy は空で、敵画像は表示しない。
- 素材は fig/E_story/cutscenes/イベント名/ と sound/E_story/cutscenes/イベント名/ に置ける。自動再生されない。フレーム列・動画の読込はE側で実装。既存素材は [素材一覧](assets.md) を参照。

## 確認

`uv run aoitori.py --self-test` は共通版用。テスト時だけ入館・階移動・初遭遇・独自範囲・結末にダミーの秒数を設定し、移動停止・Enter復帰・再訪時の省略・時間満了・再開を検査する。個人実装後は通常起動で実際の表示とスキップも確認する。
