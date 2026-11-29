# SERA Preview Portal

GitHub Pages の公開ソースを main /docs に設定する。サイトURLは https://shejklgaia-png.github.io/Create_Tool/ （Pages設定・公開完了後）。固定最新版リンクは ?open=birdleg のようにプロジェクトIDを指定する。

## 制作時の登録手順
1. 公開可否を確認する。未公開指定・個人情報・認証情報・第三者の転載禁止素材は登録しない。
2. 実際に生成した自己完結HTMLを docs/previews/<tool>/<project>/<version>.html に登録する。tool は motion / modeling / texture / parts。複数ファイルが必要な場合は同じ版のディレクトリ内に相対パスで格納し、動作確認前に完成と表記しない。
3. docs/previews.json の projects に版を追加し latest を更新する。旧版は保持し、同一版の無断上書きはしない。成果物・manifestは同じコミットで更新する。公開用のファイルだけを追加し、ゲーム本体・CIは変更しない。
4. ファイルのGit blob SHA照合とmanifestのパス確認を行い、Pages公開後はHTTPSの実起動確認を別途行う。未確認は明記。制作プレビューとゲーム採用は別。
5. ユーザーへ固定ポータルURLまたは固定最新版URLを案内する。Raw URLをアプリの起動リンクとしない。

初期登録は鳥脚R18のみ。R18にR07〜R17の比較とR06待機が内蔵されている。他の制作ツールの作品は追加登録が必要。GitHub Pagesのブランチ配信もGitHub側のデプロイ処理を伴うが、独自CI・ゲームテストは追加・実行しない。

## ポータル公開必須（2026-11-29 ユーザー指示）
- 全制作ツールのビューワーは常に SERA Preview Portal へ登録し、最新版と履歴を更新してからユーザーへポータルの直接起動URLを案内する。オフラインHTMLは代替手段に限り、単独で完了としない。
- 公開できない素材や配信・権限・接続上の問題がある場合は無断公開せず、理由と未完了範囲を明示する。公開登録とHTTPS実機起動確認を区別する。
