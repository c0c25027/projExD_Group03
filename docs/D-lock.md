# 徳田｜暗証番号・出口

**今回のゴール**　全3桁が揃ってからだけ、正しい3桁で出口が開くようにする。

[同期手順](manor.md) ・ [素材](assets.md) ・ [共通API](common.md)

## 実装の順番

1. `uv run aoitori.py --test-d` でF1・F2・F3を切り替える。共通版のEnterによる仮成功を置き換える。実装後にEnterだけで突破できないことを確認する。
2. make_code で3文字を返し、draw_code で未発見の桁を隠す。Cが3→1→1の順に成功すると、受け取るfoundはfrozenset({0,2})。codeが047なら0 ? 7になる。Cの完成を待たずF2で再現可能。
3. `background("chain")` の上にテンキーを描く。描画とクリックで同じ矩形を使い、キーボードとマウスの判定を共通化する。
4. step_keypad は入力文字列と成功フラグを返す。成功時にGameが ending → clear を処理する。Dは映像を呼ばない。未登録時は直ちにclear。単体テストはUNLOCKEDだけで正しい。


[担当一覧](README.md) ・ [共通仕様](common.md) ・ [結合試験](testing.md)

編集範囲は [aoitori.py](../aoitori.py) の `ExitLock` クラス内と、READMEの担当D節。素材は `fig/D_lock/` に分ける。以下は実装目標。メソッドの引数はselfを省略している。

最初に `uv run aoitori.py --test-d` を実行。Cの画面に入らず、任意の取得状況を再現できる。共通版の固定047をランダムな3文字に変え、画面テンキーを加える。

1. make_code(rng) → str。受け取った乱数生成器で000〜999をゼロ埋めした文字列にする。先頭0と重複桁を許可し、1プレイ中は固定。再抽選では偶然同じ値になることもある。
2. draw_code(screen, code, found) → None。位置0、1、2の順に並べる。foundは整数のfrozenset。未取得桁は?、取得済みだけcodeの対応位置を描く。
3. draw_keypad(screen, typed, ready) → None。0〜9、削除、入力履歴、未収集または誤答時の案内を描く。画面上端60pxは共通表示用。判定と描画に同じボタン矩形を使う。
4. step_keypad(frame, typed, code, found) → (新しい入力文字列, 解錠の真偽)。frame.actionの数字・deleteとframe.clickを同じ操作に変換する。全桁取得前は空文字とFalse。3文字入力時だけ照合し、誤答後の次の数字で新しい入力を開始する。正答時だけTrueを返す。

## 単独確認

以下は個人実装後の期待値。共通版の確認はF3→Enterで行う。

| 操作 | 期待結果 |
|---|---|
| R → F1 → 047 | 未取得。解錠不可 |
| F2 → 047 | 0 ? 7。解錠不可 |
| F3 → 074 | 誤答。閉じずに再入力可能 |
| 0 → 4 → Backspace → 4 → 7 | 047でUNLOCKED |
| N → F3 | 生成した3桁が見える。同じ番号をマウスで入力して成功 |

Rは単独モードでは047に固定し、取得段階を維持する。Nはmake_codeを呼ぶ。Escは単独では終了、本編では入力を中断する。Cのインスタンスを作らず、Eの結果画面も直接呼ばない。
