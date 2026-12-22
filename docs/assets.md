# 素材配置表

画像と音源、設定例を用意した。配置しただけでは演出や音声は再生されない。各自が必要なファイルを担当クラスから利用する。共通の画像読込補助は background(名前)、asset(種別, ファイル名, 担当フォルダ名) 。共有画像は変更する前にコピーする。

|担当|画像の追加先|効果音の追加先|
|---|---|---|
|A|fig/A_map/|sound/A_map/sfx/|
|B|fig/B_enemy/|sound/B_enemy/sfx/|
|C|fig/C_search/|sound/C_search/sfx/|
|D|fig/D_lock/|sound/D_lock/sfx/|
|E|fig/E_story/|sound/E_story/sfx/|

## 音源の予定

Eが pg.mixer の初期化、音源選択、ループ、音量、消音、デバイスなしの処理を実装する。共通版はミキサーを起動しない。

- sound/E_story/bgm/ に intro、field、chase、search、keypad、clear、caught の曲を置く想定。拡張子は .ogg を推奨。BGMは未同梱。
- sound/E_story/ambient/ に環境音 wind。効果音は上表の sfx 配下に階段 stairs、警告 warning、捕獲 caught、調査 inspect、入力 keypad、脱出 clear を置く案。
- sound/common/ の wind.wav、pulse.wav、latch.wav、chime.wav は未使用の合成音素材。

## 同梱画像

- fig/common/ の player.png は歩行用。portrait.png は立ち絵。kokaton/0.png〜9.png はこうかとん原画。WebPを追加する場合は fig/B_enemy/ を使用。
- 背景名 lastbus、campusnight、forest、outside、hall、lab、storage、caught、clear はE用。chain はD用。
- drawer、fusuma、panel は左上から横順で4段階の素材。background("drawer0") から background("drawer3") のように1枚ずつ読める。アニメーションはCが実装する。追加連番は fig/C_search/ の drawer/、fusuma/、panel/ に配置。
- bottle、broken、hands は謎解き用。fig/C_search/items/letter/ の paper.png は独立した小物、item.json は設定例。別の小物は items/ の下に専用フォルダを作る。拾得・使用・表示や設定読込はCの実装範囲。

## イベント素材

Eの画像は `fig/E_story/cutscenes/イベント名/`、音声は `sound/E_story/cutscenes/イベント名/`。イベント名は intro、first_encounter、basement、clue_0、clue_1、clue_2、ending、capture。フォルダだけでは再生されない。[登録方法と復帰先](E-story.md)を確認する。
