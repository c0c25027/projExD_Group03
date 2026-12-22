# 青鳥／謎の館　共通素材と動作確認

2026年12月22日版。旧教室・図書館の資料と異なる箇所は本書と同じブランチのソースが基準。共通版は本家 main を基準にする。過去の C0C25027/map は図書館版なので合流しない。

## ForkとUbuntuの同期

1. 自分のForkのmainで Sync fork → Update branch。独自変更を破棄する操作は避ける。
2. 手元の作業を保存し、自分のForkをoriginとして次を実行する。

```bash
git status
git fetch origin
git switch main
git pull --ff-only origin main
uv run aoitori.py --self-test
uv run aoitori.py
```

新しい個人ブランチは更新後のmainから作る。既存の機能ブランチはそれを開いてから git merge origin/main で取り込む。分岐していてpullできない場合は履歴を確認し、強制リセットしない。

## 一人称だけ確認

`uv run aoitori.py --test-c` の数字1〜3で部屋を切り替える。Tで追跡・Hで隠れ状態のテスト、Rで初期化。調査中のEscは本編では戻る、単体テストでは終了。

## 一人称の差分

|場所|開けるもの|調査対象|寄り道|連番差し替え先|
|---|---|---|---|---|
|1階 事務室|中央の引き出し|鍵札|電話・紙束・ランプ|fig/C_search/drawer/|
|2階 資料室|瓶→古い紙→手形→ふすま|白い封筒|ラジオ・時計・人形|fig/C_search/fusuma/|
|地下 倉庫|配電盤|白レバー|メーター・工具・ランタン|fig/C_search/panel/|

標準は各4コマを0.8秒で補間。開いた状態で中身以外の扉部分をクリックすると逆再生。外部動画を使う場合は閉→開の順に16対9のPNG連番 000.png、001.png … を対象フォルダに2枚以上入れて再起動する。全画面を同じ構図に揃え、最後のコマを開いた状態にする。標準と位置が変わるときは Investigation.OBJECTS と DETAILS を合わせる。机は下端の鍵を見せるため43px上に表示。動作確認は各場面で、空振り→開く→閉じる→再び開く→取得→再入室。

[ディレクトリ・音源名・拾得物の仕様](assets.md)

## 素材の呼び出し

- 共通の background(名前) を screen.blit で表示。返り値は共有するため直接書き換えない。lastbus と campusnight は終バスの出発と夜の校舎。bus は予備の広場。story.png 左上の旧バス案は使用しない。forest、outside、hall、lab、storage、caught、clear は物語用。desk、book、breaker、chain は小物・鍵の近景。draw_motion は drawer、fusuma、panel と開き具合0〜1を受け取る。
- 主人公 player.png は下・左・右・上の4行、各行は待機・歩行2コマ。portrait.png は立ち絵。
- こうかとんは本人の [第4回の素材](https://github.com/c0c25027/ProjExD_4/tree/main/fig) のPNG全10枚を同梱。fig/B_enemy/ の同番号WebPがあればそちらを優先する。原画は等倍。公式キャラクターの利用条件は大学の案内に従い、授業利用の範囲を守る。
- sound/common/ に合成音 wind・pulse・chime・latch を収録。音声デバイスなしでも起動できる。
- 生成した背景は創作。バスで隠れていた建物の部分は画像生成で補完している。

## 担当境界

|担当|クラス|fig/ と sound/ の下の担当フォルダ|
|---|---|---|
|橘田|CampusMap|A_map|
|竹内|KokatonAI|B_enemy|
|小林|Investigation|C_search|
|徳田|ExitLock|D_lock|
|鈴木|Story|E_story|

共通のGame、main、素材読込は代表者が管理。各担当はクラスと自分のフォルダだけを変更。既存の原画は common に保持する。マップは0＝地下、1＝1階、2＝2階。UDは上り下り。階段下1タイルは到着用に空ける。初回2階到着まで地下は閉鎖。Cは桁IDを返し、Dは取得済み集合と番号を受ける。共通版は館の1階から開始。導入の台詞・配置・進行は[担当E](E-story.md)がStory内で実装する。Story.play_cueは追加演出専用。

自動テスト中は捕獲停止。通常起動で追跡・音量・プレイ時間を別途確認する。
