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

## 1　自分のForkを同期する

本家は [c0c25027/projExD_Group03](https://github.com/c0c25027/projExD_Group03) の main。自分のGitHubアカウント側のForkで main を選び、Sync fork → Update branch。GitHub上の同期だけではUbuntuの作業ファイルや既存の個人ブランチには反映されない。

初めて取得する場合は自分のForkのCodeからURLをコピーしてcloneする。すでに取得済みならそのリポジトリ直下で次を確認。

```bash
git remote -v
git status
git branch --show-current
```

originが自分のForkであることを確認。未保存の変更があれば個人ブランチで保存してから進む。代表者のoriginは本家。変更を破棄する操作は不要。

```bash
git fetch origin
git switch main
git pull --ff-only origin main
git log -1 --oneline
uv run aoitori.py --self-test
uv run aoitori.py
```

fast-forwardできない場合は `git log --oneline --left-right main...origin/main` で分岐を確認し、班内で相談する。旧図書館版 C0C25027/map と旧試作 common/manor は同期元に使わない。

## 2　個人作業を開始する

新規の場合は次の例の学籍番号と担当名を自分に合わせて変更。既存ブランチがある場合は新規作成せず、2つ目の手順を使う。

```bash
git switch -c C0C25XXX/search
```

既存ブランチの場合のみ実行。

```bash
git switch C0C25XXX/search
git merge origin/main
```

衝突時は共通の関数名・引数を維持し、担当クラスの個人変更を残す。分からなければ作業保存済みの状態から `git merge --abort` でマージ前に戻せる。

## 3　個人提出前

- [担当別仕様](README.md)に沿って担当クラス・専用素材・ルートREADMEの担当節だけを変更する。全体の自動整形を避ける。
- `git diff --check` と `git status --short` で意図しない変更がないか確認。コミット後は `git diff --stat origin/main...HEAD` で個人差分を確認する。
- 自分の機能ブランチで `git push -u origin HEAD`。第6回の統合は班内の順番に合わせる。
- [確認項目](testing.md)に沿い、担当の操作例・失敗例・確認結果を残す。共通版の自動テストは個人機能完成後の採点テストではない。

[GitHub公式の同期手順](https://docs.github.com/ja/pull-requests/how-tos/work-with-forks/syncing-a-fork)
