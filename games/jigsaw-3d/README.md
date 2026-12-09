# クリスマス3Dパズル

試遊する場合は `CHRISTMAS_JIGSAW_3D=1` を環境変数に設定します。
イベントサイトのルートで `npm run build:pages` を実行すると、
`dist-pages/games/jigsaw-3d/index.html` にゲームが出力されます。
確認時はサイト全体をHTTPで配信し、ミニゲーム一覧から開いてください。
note記事の公開時に、GitHub Actionsのリポジトリ変数 `CHRISTMAS_JIGSAW_3D` を
`1` に設定して `Publish Christmas site` を実行すると公開できます。

## 素材の出典と公開条件

| 対象 | 出典と配布内容 |
| --- | --- |
| Three.js | MIT。ビルドでパッケージのライセンスを同梱します。 |
| Varela Round | SIL Open Font License。フォントと同梱の `OFL.txt` を配信します。 |
| お菓子の家とツリー、12ピース | Blenderのモデル生成とVoronoi分割のスクリプトが同梱されています。 |
| BGM | 新規に作曲した旋律を、チェレスタ、ハープ、弦、そりの鈴を模した合成音で演奏しています。生成コードは `scripts/generate_christmas_bgm.py` です。 |
| 効果音 | 同梱スクリプトが5種類の効果音を合成しています。 |
| 木目テクスチャ | ZIPに収録されています。現行のゲーム画面からの参照はなく、配布出力から除外しています。 |

同梱の `LICENSES.txt` は書き出し時の第三者ライブラリの表記です。
