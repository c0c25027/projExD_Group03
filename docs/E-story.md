# 鈴木｜ストーリー・ムービー

共通版では起動時もRでの再開時も1階から操作できる。オープニングの台詞、文字配置、場面順、操作、表示時間は担当Eが決める。

## 接続箇所

- [aoitori.py](../aoitori.py) の Story と README の担当E節を編集する。Game と main の変更は不要。
- 開始時は step_story に scene="field" と action="start" が渡る。共通版では field を維持する。導入を作るときはここで intro を返し、導入が終わったら field を返す。
- draw_story には画面、シーン名、経過秒数が渡る。描画中に独自ループや sleep を使わない。caught と clear の結果表示は維持する。
- 画像は background("lastbus")、background("campusnight")、background("forest")、background("outside")、background("hall") で個別に参照できる。立ち絵は fig/common/portrait.png。使用する画像だけ読み込む。
- 差し替え先は fig/E_story/ と sound/E_story/。音声の初期化・読込・再生・停止はすべてEが実装する。共通部は play_cue に画面名、arrival、chase、mute と消音状態を通知するだけで、無音。詳しくは[素材仕様](assets.md)参照。
- 自動テストは共通版での1階開始を確認する。導入を実装したら、結合時に代表者とテストの開始操作を更新する。

## 単独確認

`uv run aoitori.py` で確認。結果画面のテストは次の通り。caught を clear に変更すると脱出画面になる。

```sh
uv run python -c "import aoitori as a; a.pg.display.init(); a.pg.font.init(); s=a.pg.display.set_mode(a.SIZE); g=a.Game(); g.apply_result('caught'); g.draw(s); a.pg.display.flip(); a.pg.time.wait(2000); a.pg.quit()"
```

音や画像の読み込みは必要なときだけ行う。RではStoryも作り直されるため、前の音や再生位置を残さない。
