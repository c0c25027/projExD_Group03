# 共通仕様｜状態を更新する場所を一つにする

[担当一覧](README.md) ・ [実装本体](../aoitori.py)

## 座標と入力

- 1280×720、目標60 FPS。左上が原点、右が+x、下が+y。マップは32列×15行、1タイル40px。上端60pxを除いた中心は (40x+20, 40y+80)。主人公の中心はVector2、判定は24×24px。180px/秒、斜めを正規化。Shiftによる加速なし。
- FrameInput は dt（秒）、direction（方向）、action（文字列）、click（左クリック座標かNone）。キーやクリックはdt=0、移動は毎フレーム末尾の1回。入力のないフレームもメソッドが呼ばれる。秒数をフレーム数で代用しない。
- E→use、Enter→enter、Backspace→delete、R→restart、M→mute。数字は文字列。Escは調査・入力中だけback、それ以外は終了。各クラスでイベントキューを読み直さない。
- MapData は rows、walls、points、spawn、enemy_spawn。壁と対象のRectを直接変更しない。画像は担当クラスの初期化時または初回利用時に読み込み、描画ごとの読み込みを避ける。

## 画面遷移

| 現在 | 条件 | 結果 |
|---|---|---|
| 初期化 | Storyがstartを受け取る | 共通版field、完成版はintroを返してEnterでfieldへ |
| field | 接触済み | 捕獲が最優先。Storyに通知してcaughtへ |
| field | Hに隣接してE | 隠れる／出る。追跡中も可。隠れている間は移動停止 |
| field | 安全時に0〜2の隣でE | search。クリック成功でIDを記録しfieldへ |
| field | 安全時にXの隣でE | keypad。全桁取得と正答を満たせばclearへ |
| search／keypad | Esc | fieldに戻る。取得済みIDを保持 |
| 任意 | R | 全担当クラスを再生成。記録消去、初期画面へ |

移動→敵更新→捕獲→Eの順。隣接は上下左右。複数の操作候補は距離を優先し、同距離ならH、X、0、1、2の順。追跡中と隠密中は調査と入力を開始できない。調査と入力中は移動・追跡を更新しない。

## CとDをつなぐ境界

| データ | 作成元 | 共通部の処理 |
|---|---|---|
| target | Aの地図上の文字列 "0"、"1"、"2" | XとHは調査対象外。Cへ文字列で渡す |
| clue | Cから整数0、1、2またはNone | None以外をGameState.foundの集合へ追加。0は有効 |
| code | Dから3文字 | 開始時だけ作成。Cには渡さない |
| found | Gameの整数集合 | Cへ当該桁の取得済み真偽値、Dへfrozensetのコピー |
| typed、ok | Dから入力文字列と解錠の真偽 | 入力を保持し、成功時のみEへ通知 |

例として正解047で、調査点3→1→1を発見すると集合は {0, 2}、HUDは 0 ? 7。Cが「7」を返したり、DがCの内部変数を読んだりしない。

## 描画と結合

床→鬼→主人公→暗幕→案内とHUDの順。searchはC、keypadはD、その他の演出画面はEが描画する。画面の更新と終了は共通部だけが行う。CとDのテストはGameを作らない。単一ファイルなので、全体の構文エラーやモジュール直下の素材読み込み失敗は全員に影響する。

参考　[pygame入力](https://www.pygame.org/docs/ref/key.html) ・ [矩形判定](https://www.pygame.org/docs/ref/rect.html) ・ [音声](https://www.pygame.org/docs/ref/mixer.html)（2026年12月22日確認）
