# 青鳥｜実装仕様書

Group03・2026年12月22日。**[共通仕様](common.md) → 自分の担当ページ → [結合試験](testing.md)** の順に確認する。仕様の基準は [共通ベース 83d2ef5](https://github.com/c0c25027/projExD_Group03/blob/83d2ef587ad935bb82c9cf42253dadd20274cd27/aoitori.py)。各ページの「完成条件」は今後の目標であり、試験済みを意味しない。

終バスに乗り遅れた大学生が、こうかとんを避けて校内の3地点で数字を集め、出口の暗証番号を解く。目標プレイ時間は3〜5分。一定速での逃走と、立ち止まって調べる時間を交互に作る。

| 役割 | 編集クラス | 最初に動かすもの |
|---|---|---|
| [A 橘田・マップ](A-map.md) | CampusMap | 3室をつなぐ通路と障害物 |
| [B 竹内・こうかとんの移動](B-enemy.md) | KokatonAI | 仮マップ上の巡回と壁回避 |
| [C 小林・一人称の謎解き](C-search.md) | Investigation | 調査点1つの小物と正解判定 |
| [D 徳田・暗証番号](D-lock.md) | ExitLock | 未発見桁の表示、入力と削除 |
| [E 鈴木・ストーリー／ムービー](E-story.md) | Story | 大学の導入と成功・捕獲の分岐 |

## Word版

- [Aoitori_Plan.docx](Aoitori_Plan.docx)　プロジェクト計画・要求定義・15の受入条件
- [Aoitori_Development.docx](Aoitori_Development.docx)　設計・担当関数・WBS・スプリント・試験計画

## 作業開始

Python 3.13、pygame 2.6.1、GUI環境でリポジトリ直下から実行。uvがなければ、依存関係を準備した環境で `uv run` を `python` に読み替える。

```sh
uv run aoitori.py
uv run aoitori.py --test-c
uv run aoitori.py --test-d
```

代表者以外は自分のフォークで作業する。作業前にmainを同期し、半角大文字の自分の学籍番号と機能名を使う個人ブランチを作る。すでに変更中の人は作業を保存したうえで同期する。第5回の個人作業は各自のブランチに残し、第6回に順次統合する。

- 変更対象は [aoitori.py](../aoitori.py) の担当クラス内、担当素材、[README](../README.md) の自分の担当節。補助関数も自クラス内へ。別の実行用pyは増やさない。
- main、Game、共通型、引数や戻り値を変更したいときは先に代表者へ相談。全体整形・importの一括整理をしない。差分は `git diff main` と `git status --short` で確認する。
- 公開用素材だけを登録する。講義資料、便覧、個人情報、仮想環境は登録しない。自分の追加処理を型ヒントとdocstring付きで実装し、自分で説明できる状態にする。
