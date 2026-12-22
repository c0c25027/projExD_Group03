# 青鳥の素材配置

ファイル名は半角小文字。任意素材の追加後は再起動する。標準素材を消さずに自分の担当フォルダだけを変更する。空フォルダの .gitkeep は残してよい。

導入用の画像と intro 音源の配置先は準備済み。共通版では起動時に導入を再生しない。

## 音源

|配置先|追加できるファイル名（拡張子を除く）|用途|
|---|---|---|
|sound/common/|wind, pulse, latch, chime|同梱の代替音。編集不要|
|sound/E_story/bgm/|intro, field, chase, search, keypad, clear, caught|順に導入、移動、近距離追跡、一人称、暗証番号、脱出、捕獲|
|sound/E_story/ambient/|wind|ループ環境音|
|sound/A_map/sfx/|stairs|階段移動|
|sound/B_enemy/sfx/|warning, caught|遭遇、捕獲|
|sound/C_search/sfx/|inspect|調査開始|
|sound/D_lock/sfx/|keypad|暗証番号画面|
|sound/E_story/sfx/|clear|脱出|

BGM は .ogg → .mp3 → .wav の順で1曲を自動選択しループする。たとえば `sound/E_story/bgm/field.ogg` の1曲だけでも動く。chase・search・keypad は未用意なら field を使う。ほかの未配置曲は無音。環境音と効果音は .wav → .ogg → 共通音の順。Mで消音。音声デバイスがない環境でもプレイ可能。BGMの曲そのものは未同梱。

## 画像

|ディレクトリ|用途|
|---|---|
|fig/common/|同梱背景、主人公、各種シート|
|fig/common/kokaton/|0.png〜9.png、授業の原画|
|fig/A_map/|館の床、壁、家具、階段の追加先。描画の追加はCampusMapで行う|
|fig/B_enemy/|0.webp〜9.webp の同番号を優先。縦横比は変更しない|
|fig/C_search/|bottle.png、broken.png、hands.png、drawer.png、fusuma.png、panel.png。後ろ3つは2×2シート|
|fig/C_search/drawer/・fusuma/・panel/|各場所の連番PNGを2枚以上。名前順に再生|
|fig/C_search/items/|小物ごとに独立したフォルダ|
|fig/D_lock/|chain.png で出口の背景を変更|
|fig/E_story/|lastbus.png、campusnight.png、forest.png、outside.png、hall.png、lab.png、storage.png、clear.png、caught.png を個別に上書き|

個別背景と連番は16対9を推奨。解像度は1280×720に揃える。画像を変更して対象の位置も移動した場合は担当クラス内の当たり判定も調整する。

## 拾える小物を追加する

`fig/C_search/items/letter/` が動作例。紙は背景から独立している。新規の例は `fig/C_search/items/photo/photo.png` と同じ場所の `item.json`。

```json
{
  "image": "photo.png",
  "scene": "drawer",
  "rect": [75, 390, 142, 88],
  "ja": ["古い集合写真だ。"],
  "en": ["An old group photo."]
}
```

scene は drawer、bottle、broken、hands、fusuma、panel。rect は左上x、y、横幅、高さ。上部と下部60px、既存の調査箇所、所持品欄を避ける。文字を重ねない場合は ja と en を空配列にする。拾うと消え、右上のアイコンから再表示できる。閉じる操作はクリックかEnter。リスタート時に初期化する。新しい小物が謎の解除条件になる場合だけ Investigation の判定を追加する。

## 共有前の確認

- `uv run aoitori.py --self-test` で移動・調査・拾得・誤答・解錠・再開を確認。
- `uv run aoitori.py --test-c` → 2 → 瓶 → 紙 → 右上の紙 → 閉じる → 手形 → 封筒。手紙はBackspaceでも読める。
- 通常起動で音、Mの切替、追跡、階段を確認。任意素材を入れたら対象場面をもう一度確認する。
