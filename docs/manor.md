# 青鳥｜謎の館の共通基盤

[使い方](../README.md) ・ [素材の場所](assets.md)

共通部は主人公の移動、壁判定、階段接続、入力の振り分け、取得IDの保管、画面間の受け渡しを担当する。各担当の機能は自分のクラス内に実装する。main関数を個別に変更する必要はない。

|担当|編集するクラス|共通版で試せること|個人で作ること|
|---|---|---|---|
|[A 橘田](A-map.md)|CampusMap|3層のテスト地図、Hの入力枠|館の構造・家具・視界・隠密|
|[B 竹内](B-enemy.md)|KokatonAI|2階到着後に敵の更新・描画を呼ぶ。敵は未表示|画像表示・巡回・追跡・捕獲|
|[C 小林](C-search.md)|Investigation|ボタンで桁IDを返す|一人称探索、差分、所持品、謎解き|
|[D 徳田](D-lock.md)|ExitLock|047の表示例と全取得後のEnterによる仮クリア|番号生成、入力、照合、再入力|
|[E 鈴木](E-story.md)|Story|開始・状態変更通知と仮の結果文字|導入・結末・文字配置・音楽・効果音|

## Forkの同期

GitHubの自分のForkで main を選び Sync fork → Update branch。独自変更は破棄しない。Ubuntuでは作業を保存してから実行する。

```bash
git fetch origin
git switch main
git pull --ff-only origin main
uv run aoitori.py --self-test
uv run aoitori.py
```

新しい個人ブランチは同期後のmainから作る。既存の作業は対象ブランチに戻り git merge origin/main で取り込む。旧図書館版の C0C25027/map や旧試作 common/manor は同期元に使わない。旧Word資料と異なる部分は本表を優先する。
