# 鈴木｜ストーリー・ムービー

[担当一覧](README.md) ・ [共通仕様](common.md) ・ [結合試験](testing.md)

編集範囲は [aoitori.py](../aoitori.py) の `Story` クラス内と、READMEの担当E節。素材は `fig/e/` と `sound/e/` に分ける。以下は実装目標。メソッドの引数はselfを省略している。

大学で終バスを逃した導入、脱出の結末、捕獲時の失敗を担当する。現状は導入を省略し、本編と仮結果画面だけがある。最初は文字と静止画で通し、後から演出と音を足す。

1. step_story(scene, action, caught, unlocked) → str。最初はfieldとstartが入るのでintroを返す。introでenterならfield。捕獲通知ならcaught、解錠通知ならclear。無入力なら現在の画面を維持する。RとEscは共通部で処理済み。
2. draw_story(screen, scene, elapsed) → None。経過秒ごとに静止画や字幕を切り替える。描画中にsleep、独自ループ、画面更新を行わない。動画ファイルの再生を必須にせず、pygameだけで動く静止画の連続表示を推奨。
3. play_cue(cue, muted) → None。画面変更時の通知名はfield、search、keypad、caught、clearなど。初期化直後のintroは直接設定されるため通知なし。音がなくても進行する。Mは共通部が以降の通知に反映し、再生中の音を即時停止する通知はない。

## 演出案

- 0〜3秒　大学の場面と「終バスに乗り遅れた」。3〜6秒　「校舎の出口が開かない」。6秒以降　「3つの数字を探せ。Enterで開始」。途中のEnterでも進める。
- 脱出は大学での夜明け、失敗は暗転と短い結果表示。どちらもRとEscを案内する。架空の屋外景観は使わない。公開利用が確認できる大学の実写がなければ黒地の字幕で進める。実在の教員名は表示しない。

## 単独確認

通常起動で導入を確認。B・Dの完成前は次のコマンドで両結果の描画を個別に試せる。引数のcaughtをclearに変えて再実行する。これはローカルの動作確認専用で、ファイルの編集は不要。

```sh
uv run python -c "import aoitori as a; a.pg.display.init(); a.pg.font.init(); s=a.pg.display.set_mode(a.SIZE); g=a.Game(); g.apply_result('caught'); g.draw(s); a.pg.display.flip(); a.pg.time.wait(2000); a.pg.quit()"
```

音や画像の読み込みは必要なときだけ行う。RではStoryも作り直されるため、前の音や再生位置を残さない。
