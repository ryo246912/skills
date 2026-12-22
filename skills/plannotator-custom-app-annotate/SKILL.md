---
name: plannotator-custom-app-annotate
description: devcontainer 内のローカルアプリをホストブラウザで確認し、Plannotator でレビューを受けるときに使う。依存サービスの起動、SSH リバーストンネルの準備、レビュー終了までの待機を扱う。
targets:
  - claudecode
  - codexcli
claudecode:
  argument-hint: "<app-url> <port> [port...]"
---

# Plannotator でローカルアプリをレビューする

前提: コンテナ内で `plannotator` が使え、`$HOME/.config/devcontainer/scripts/ensure-plannotator-tunnel` が実行可能であること。この helper と接続先 `mac-host` の SSH 設定は dotfiles 側が管理し、このスキルは導入・変更しない。helper がない環境では、必要なコンテナ設定を用意してから実行する。

公開範囲: 起動前に helper の SSH 転送が `-R 127.0.0.1:<port>:127.0.0.1:<port>` を使用し、SSH 設定の `mac-host` が意図したホストを指すことを確認する。ホスト側 sshd の接続ユーザー・接続元に対する実効 `GatewayPorts` は `no` または `clientspecified` とし、`yes`（ワイルドカードでの待ち受けを強制）の環境では起動しない。設定を確認できない場合も起動を保留する。トンネル準備後はホストの `lsof -nP -iTCP:<port> -sTCP:LISTEN` などで、各対象ポートが loopback だけで待ち受けることを確認してからレビューする。helper の存在だけでは公開範囲を保証しない。設定の意味は [OpenSSH の GatewayPorts](https://man.openbsd.org/sshd_config#GatewayPorts) を参照する。

1. プロジェクトの手順に従って frontend、backend、Supabase など必要なサービスを起動し、各サービスがコンテナ内で待ち受けていることを確認する。
2. ホストブラウザが直接接続するポートを確認する。アプリの URL に加え、API、Supabase、アセットサーバーなども含める。Plannotator が自動で転送するのは annotation editor と live-app proxy のポート。
3. このスキルに同梱の `scripts/annotate.sh` にアプリの URL と上記すべてのポートを渡す。スクリプトは既存の `ensure-plannotator-tunnel` でポートを順に準備し、全部成功したら Plannotator をフォアグラウンドで起動する。失敗した場合はエラーの原因を解消してから再実行する。

   Expo Web が `8081`、API が `3000`、Supabase API が `54321` の場合、このスキルの実際のインストール先を特定し、そのディレクトリから次を実行する。

   ```bash
   bash scripts/annotate.sh http://localhost:8081 8081 3000 54321
   ```

4. ホストブラウザからレビュー画面を開き、実際の接続経路で画面操作、API リクエスト、認証などを確認する。実行ツールがセッション ID を返した場合は同じセッションをポーリングし、レビュー担当者がフィードバックを送信するかセッションを閉じるまで、プロセスを終了、バックグラウンド化、再起動せずに待つ。
