# 共通仕様｜状態を更新する場所を一つにする

[担当一覧](README.md) ・ [実装本体](../aoitori.py)

## 座標と入力

- 1280×720、目標60 FPS。左上が原点、右が+x、下が+y。マップは32列×15行、1タイル40px。上端60pxを除いた中心は (40x+20, 40y+80)。主人公の中心はVector2、判定は24×24px。180px/秒、斜めを正規化。Shiftによる加速なし。
- FrameInput は dt（秒）、direction（方向）、action（文字列）、click（左クリック座標かNone）。キーやクリックはdt=0、移動は毎フレーム末尾の1回。入力のないフレームもメソッドが呼ばれる。秒数をフレーム数で代用しない。
- E→use、Enter→enter、Backspace→delete、R→restart、M→mute。数字は文字列。Escは調査・入力中だけback、それ以外は終了。各クラスでイベントキューを読み直さない。
- MapData は rows、walls、points、spawn、enemy_spawn。壁と対象のRectを直接変更しない。画像は担当クラスの初期化時または初回利用時に読み込み、描画ごとの読み込みを避ける。

## 画面遷移

下表は代表例。入館、方向別の階移動、任意の範囲などは[全イベント一覧](cutscenes.md)を参照。同時イベントは順番に再生する。

|きっかけ|共通部での処理|登録できる演出|復帰先|
|---|---|---|---|
|起動・R|全クラス再生成、取得履歴消去|intro|1階 field|
|2階到着後にBのis_presentが初めて真|描画・捕獲の前に初出現を通知|first_encounter|field|
|初回の地下到着|移動先の階段直下へ配置|basement|field|
|Cが整数を返す|取得済みの集合へ追加|clue_0、clue_1、clue_2|field|
|Dが成功を返す|Storyに解錠を通知|ending|clear|
|Bが接触を通知|Storyに捕獲を通知|capture|caught|

Game.transitionがイベントを標準で1プレイにつき1度だけ処理する。Story.CUTSCENESの初期値は空で、映像なしなら即復帰。登録時はmovie/イベント名の間、主人公・敵・調査・捕獲を停止。Enterまたは指定秒数で終了。Rで履歴を消す。Eのstep_storyは復帰先を返し、同じ導入シーンを重複して返さない。

fieldでは移動、敵更新、捕獲、E操作の順。上下左右の候補は距離優先、同距離ならH、U、D、X、0、1、2の順。追跡・隠密中は調査と入力を開始できない。HはAの実装後に隠密を切り替える。searchとkeypadの間は双方の移動を停止し、Escでfieldへ戻る。階移動では敵を再生成し、取得集合とCのインスタンスを維持する。

## CとDをつなぐ境界

| データ | 作成元 | 共通部の処理 |
|---|---|---|
| target | Aの地図上の文字列 "0"、"1"、"2" | X、H、U、Dは調査対象外。Cへ文字列で渡す |
| clue | Cから整数0、1、2またはNone | None以外をGameState.foundの集合へ追加。0は有効 |
| code | Dから3文字 | 開始時だけ作成。Cには渡さない |
| found | Gameの整数集合 | Cへ当該桁の取得済み真偽値、Dへfrozensetのコピー |
| typed、ok | Dから入力文字列と解錠の真偽 | 入力を保持し、成功時のみEへ通知 |

例として正解047で、調査点3→1→1を発見すると集合は {0, 2}、HUDは 0 ? 7。Cが「7」を返したり、DがCの内部変数を読んだりしない。

## 描画と結合

床→鬼→主人公→暗幕→案内とHUDの順。searchはC、keypadはD、その他の演出画面はEが描画する。画面の更新と終了は共通部だけが行う。CとDのテストはGameを作らない。単一ファイルなので、全体の構文エラーやモジュール直下の素材読み込み失敗は全員に影響する。

参考　[pygame入力](https://www.pygame.org/docs/ref/key.html) ・ [矩形判定](https://www.pygame.org/docs/ref/rect.html) ・ [音声](https://www.pygame.org/docs/ref/mixer.html)（2026年12月22日確認）
