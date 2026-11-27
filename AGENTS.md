# Create_Tool — SERA共通制作基盤の運用

このリポジトリは制作基盤統合の入口。既存ツールの移設・改名は別の指示なしに行わない。
正本: [SERA本体](https://github.com/shejklgaia-png/-), [SERA_knowledge](https://github.com/shejklgaia-png/SERA_knowledge)。
SERA関連の作業では両リポジトリの最新 AGENTS.md と開発台帳を着手前に確認し、最新ユーザー指示を優先する。

## ナレッジ活用基盤 v2（2026-11-27）
- 最新mainを取得したローカル作業環境が利用できる場合、SERA_knowledgeの `python3 tools/knowledge.py search "対象 課題" --full` を着手時に実行し、関連する原文・成功失敗・制約を選ぶ。複数テーマなら検索語を分ける。検索は毎回現存Markdownから索引を構築し、旧index.jsonに依存しない。必要なら index --output で作業環境だけに索引を出力する。
- GitHub接続だけの環境ではコマンドを実行したと偽らず、分類別フォルダ・コミット履歴・固有ID・GitHub検索を組み合わせて本文を取得する。検索結果なしと取得不能を区別。読み取り専用の取得を優先し、最新mainを確認できない場合は明記する。
- 信頼度・関連性の順位は検索補助。未検証案は検証済み手法と扱わず、実際の結果を台帳に記録。検索のヒットだけで採用を決めない。重要度は対象との関連度、失敗防止、根拠状態を判断材料とする。
- 複数知見をまとめる場合は synthesis コマンドで本文付き比較パケットを生成し、AIが合意点・矛盾・条件・転用可否を吟味する。統合案は候補から開始し、証拠がない限り verified に昇格しない。
- 制作終了時に参照ID・採否・理由・観測結果・証拠・再現条件を記録。公開可能性を別途確認し、feedback コマンドで候補をリポジトリ外に作成できる。審査後のみ experience/success、experience/failure、methodology、evaluation、synthesis へ新規記録する。未測定・未検証・不採用は成功と混同しない。公開前に秘密情報・個人情報・非公開成果物を除く。
- 既存のユーザー指示、ゲームCI制限、制作専用の例外、台帳運用を変更しない。ナレッジ検索のためにCIを起動しない。

## ナレッジ活用基盤 V3（2026-11-27）
- 制作時に共通ナレッジを参照する自動取得経路を追加。SERA本体の tools/knowledge_bridge.py は公開 main を浅く取得して、Markdownをデータとして読む（取得先コードは実行しない）。制作クエリは外部送信しない。取得不能・部分取得・該当なしを区別する。1プロセス中は同一コミットのスナップショットを使用し、オフラインは SERA_KNOWLEDGE_OFFLINE=1 で明示。
- モデスタ、モーラボの build.py、テクスタの ai_pipeline.py CLI とパーファクの design_knowledge.py、texture_bridge.py に接続。結果は knowledge_snapshot.json または設計briefの shared_knowledge。制作完了時の knowledge_evidence.json は該当成果物のSHA256を記録する。取得・生成はAIによる本文評価や品質承認の代替ではない。着手前のAI参照義務は維持。
- SERA_knowledge の tools/evidence_review.py は制作成果物のハッシュと検索スナップショットを確認し、審査用パケットを生成する。審査者・対象・条件・制約・観測結果・実際のJSON数値の位置を明示した判断を受けた場合のみ reviewed_draft を作成。独立審査者の実在・測定の妥当性・再現性は別途確認する。自動公開・自動verified昇格は禁止。既存の制作承認ゲート・CI制限・ゲームの実行時処理は変更しない。

## ナレッジ活用基盤 V4（2026-11-27）
- 実制作で得た knowledge_snapshot.json / knowledge_evidence.json を保全。SERA_knowledge/tools/usage_log.py に審査済み実結果と各参照IDの adopt/reject/defer/not_applicable、理由、比較条件、観測日時を渡す。イベントはローカル保存し、公開・アップロードは自動化しない。未計測は unmeasured として分離。
- tools/analytics.py report で収集済み成果物の参照件数と審査イベントの採用件数を別集計する。同一scope/protocol/metric/unit/direction内の観測値のみ時系列化し、未計測を0扱いしない。失敗タグと悪化指標の反復は再発候補として扱い、因果関係を断定しない。
- analytics.py audit で関連ID欠落・重複・共有タグと肯否表現に基づく矛盾候補・review_due_jst/supersedes・鮮度を確認。期限やキーワードは再審査の目安であり、機械的な失効や自動削除はしない。transferで異分野資料を意図的に取得し、対象分野の原理・制約と比較する。実装判断・品質承認は従来通りAI監修と実証を必要とする。
- ナレッジ利用の集計値は実在する記録のみ。架空の成功率、計測値、審査者は禁止。制作/ゲームCI制限と既存品質ゲートを変更しない。

## ナレッジ活用基盤 V5（2026-11-27）
- SERA_knowledge/tools/decision.py の select で制作前の検索、関連失敗警告、成功手法候補、方式判断のルーブリックをまとめる。profile は同一kind/scope/protocolの実審査イベントのうち、当時と現行の本文一致をGit履歴で確認できるものだけを集計する。順位補正は最大±15%の範囲とし、未実測・不一致・履歴不足は反映しない。実績相関を因果と扱わない。
- SERA tools/knowledge_bridge.py はローカルの SERA_KNOWLEDGE_PROFILE、SERA_KNOWLEDGE_SCOPE、SERA_KNOWLEDGE_PROTOCOL が一致する場合のみ順位を調整し、関連する過去の失敗本文を別枠で取得する。警告は作者が制作前に検討し、品質承認の代替としない。
- template は既存の審査済み成功・手法から明示された適用条件・工程・受入基準・失敗条件・復旧方法・根拠を再利用候補にする。compare は同一測定条件の実審査イベントを、明示重み・尺度・必須制約で比較する。合格候補なしは選ばない。未計測や品質審査未済を自動採用しない。
- graph は公開資料の宣言リンク・分類・タグ・欠落参照をJSON/オフラインHTMLで可視化する。maintenance は鮮度・矛盾候補・統合候補・利用結果を再審査キューにする。定期再評価でも既存知識を無断で削除・上書き・昇格せず、公開可能な新しい統合候補のみ新規記録。実データがない場合は明記する。
- ゲーム本体、既存制作承認、CI禁止、画像生成禁止のルールを維持する。
