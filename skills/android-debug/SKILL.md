---
name: android-debug
description: Mac に USB 接続した Android 実機を操作・デバッグする。引数なしでは会話・プロジェクト・起動中サーバーから対象を判断し、Mac 直接実行と sbx からの SSH 実行に対応する。Web はブラウザ・CDP、Native は対象プロジェクトの検証手順を使う。
targets:
  - claudecode
  - codexcli
claudecode:
  argument-hint: "[URL] [port...]"
---

# Android 実機のデバッグ

## 引数なしを既定として対象を決める

`/android-debug` / `$android-debug` だけで開始できる。引数は省略可能な `[URL] [port...]`。URL がないことだけを理由に質問して止まらない。明示された URL・ポート・端末は優先する。

1. 直前の依頼・会話で対象にした画面、URL、アプリ、操作シナリオを確認する。
2. 現在のプロジェクトの AGENTS.md、package.json の起動スクリプト、公開設定例、既存の起動ログを読み、対象と既定ポートを絞る。秘密を含む .env を探索しない。
3. sbx と Mac の実行場所を区別し、候補ポートの待受プロセス・起動元と HTTP 応答を確認する。応答があるだけで別プロジェクトのサーバーを選ばない。API の追加ポートも公開設定・対象通信から特定する。
4. 対象が一意なら、選んだ URL / アプリ・端末・ポートと理由を短く伝えて開始する。端末が1台ならそれを使い、複数でも会話で指定済みなら再確認しない。
5. サーバーが未起動でも、対象と既存の起動手順が明確なら依頼の範囲で起動する。データ消去や本番変更を起動準備に含めない。複数の候補を絞れない、対象プロジェクトが不明、端末側のUSB許可が必要など、調査では解消できない点だけを具体的に確認する。

Web はスキームなしの URL に `http://` を補い、USB 接続した端末のブラウザで開く。追加ポートは必要な API / バックエンドだけを転送する。既定の 3000 や 8082 を根拠なく決め打ちしない。
会話の対象が Native アプリなら Web URL を無理に求めず、プロジェクトの pr-verify 等の native 手順に従って package / development build を確認し、ADB で操作する。以下のブラウザ起動・CDP の手順は Web にだけ適用する。
スクリーンショットなどの一時ファイルは scratchpad に置き、プロジェクトの証跡保存規約があれば優先する。

## sbx から Mac の ADB を使う

Mac 直接実行と、sbx 内の AI からの実行の両方に対応する。sbx では既存 SSH 経由で Mac の ADB / scrcpy を使う。sbx に ADB を追加したり、USB を渡したり、Mac の 5037 番を外部公開したりする必要はない。sbx 内に adb がないことだけで検証不能と判断せず、別エージェントへの引き渡しも必須としない。

以下は既存設定の例。最初に SSH 接続先と Mac のツール実体を確認し、他環境では実際の設定に置き換える。Mac 直接実行時は SSH 接頭辞を使わない。

```sh
# sbx で実行。既存の認証・ホスト鍵検証を使う。
ssh -G -F /home/agent/.config/ssh/config mac-host
ssh -T -F /home/agent/.config/ssh/config -o BatchMode=yes mac-host 'command -v adb scrcpy'
ssh -T -F /home/agent/.config/ssh/config -o BatchMode=yes mac-host '/opt/homebrew/share/android-commandlinetools/platform-tools/adb devices -l'
```

SSH は設定済みのポート（この環境では 22）を使う。ADB のパスは Mac で確認する。mise shim が未設定なら既存 SDK の実体や設定済み mise の実行方法を調べる。ツール導入も Mac 側で行い、sbx の未導入と混同しない。SSH 接続失敗と端末の未接続・unauthorized を分けて報告する。

以降の adb / scrcpy / Mac 側 lsof は、sbx では SSH 経由で実行する。対象 serial を選択後は毎回 `-s <serial>` を付ける。URL・入力文字などの動的な引数はリモートシェル用に正しく引用し、文字列へ未処理で連結しない。JSON のエスケープはシェル引用の代わりにならない。

### dev server と転送先

`adb -s <serial> reverse` の転送先は ADB サーバーの動く **Mac**。sbx の localhost ではない。

1. サーバーの動く環境で応答を確認する。
2. sbx のサーバーなら、既存のプロジェクト手順で sbx → Mac の転送を作る。プロジェクトで許可された専用の転送方法を使い、別ツール用のトンネルを流用しない。
3. Mac の lsof / curl でも今回のサーバーに届くことを確認する。
4. Mac の ADB で既存 reverse / forward を記録し、必要な reverse だけ追加する。別サービスや異なる転送先のポートを上書きしない。

フロントエンドだけでなく、利用する API / Supabase のポートも確認する。Mac 上のサーバーなら手順 2 は不要。既存の転送と今回追加した転送を区別する。

### 画像とファイル

画像は SSH の標準出力を sbx で保存できる。PTY (`-t` / `-tt`) を付けず、標準出力にログを混ぜない。以下の serial と保存先は実際の値へ置き換え、保存先を先に作る。

```sh
ssh -T -F /home/agent/.config/ssh/config mac-host '/opt/homebrew/share/android-commandlinetools/platform-tools/adb -s <serial> exec-out screencap -p' > <scratchpad>/android.png
```

保存後は画像を実際に開いて確認する。証跡の保存規約はプロジェクトを優先する（AI Diary の pr-verify は `plan/<検証名>/screenshots/`、画像は Git 管理外）。SSH 内で実行した `adb -s <serial> install` / `push` / `pull` のパスは **Mac 側**。sbx の APK は Mac の作業専用一時ディレクトリへ転送してから install し、pull の出力は必要に応じ sbx へ回収する。共有パスは同じ内容が見えることを先に確認する。

### scrcpy・CDP・後片付けの実行場所

scrcpy は Mac にウィンドウを表示する。Mac 側の作業専用ディレクトリにログと PID を保存し、SSH 経由では `nohup` と標準入出力の切り離しで起動する。SSH 内で `wait` してセッションを占有しない。終了時も Mac 側で PID とプロセスを照合して停止する。Mac の PID を sbx で kill しない。

ブラウザの CDP 用 `adb -s <serial> forward` も Mac 側に待ち受ける。sbx の CDP クライアントから使うなら、両側の空きポートを確認し、次の SSH を管理できるバックグラウンドプロセスで起動して sbx 側の PID を記録する。

```sh
nohup ssh -N -T -F /home/agent/.config/ssh/config -o BatchMode=yes -o ExitOnForwardFailure=yes -L 127.0.0.1:<sbx-cdp-port>:127.0.0.1:<devtools-port> mac-host > <scratchpad>/cdp-tunnel.log 2>&1 < /dev/null &
echo $! > <scratchpad>/cdp-tunnel.pid
```

この例の scratchpad は sbx 側。`<devtools-port>` は後述の Mac 側 ADB forward と同じポートを使う。PID が得られただけで成功とせず、ログ・プロセス生存・ローカル待受を確認してから進む。
sbx の CDP クライアントは `<sbx-cdp-port>` に接続する。スクリプトと Node がある環境で実行し、既存トンネルは再利用する。CDP はブラウザ用で、Native アプリの検証は ADB / UI hierarchy / logcat 等を使う。

後片付けでは、Mac の scrcpy / ADB 転送は SSH 経由、sbx の watcher / SSH トンネルは sbx 側で扱う。今回作成したプロセス・転送・一時ファイルだけを片付ける。端末設定を変更した場合は元に戻す。USB 切断で解除を確認できない転送は未完了と記録し、次回接続時に確認する。

## 手順

Web の場合は全手順を実行する。Native の場合は端末接続・表示・操作・証跡取得を共用し、URL の HTTP 確認とブラウザ起動は省く。必要な Metro / API の接続とアプリ起動は対象プロジェクトの native 手順に従う。

1. Mac 上で `command -v scrcpy adb` で導入を確かめる。無ければ `mise install github:Genymobile/scrcpy` で入れる。scrcpy の配布物に adb も入っている。
   設定に無い環境では、`brew install` ではなく `mise use --path ~/dotfiles/config/mise/config.<env>.toml github:Genymobile/scrcpy@<version>` で、
   その Mac 用の設定に追加する。`--path` を省くと、デバッグ中のプロジェクトの `mise.toml` に書き込まれる。
2. `adb devices -l` と会話の指定から先に対象を選ぶ。指定済みの serial を優先し、未指定で `device` が1台ならそれを使う。対象を特定できない場合だけ確認する。
   選択した端末が `unauthorized` の場合だけ USB デバッグ許可を依頼して待つ。`offline` は接続不良として調べ、未接続なら接続を依頼する。無関係な端末の `unauthorized` で止まらない。以降のすべての adb / scrcpy は選択した `-s <serial>` を使う。
3. `curl -s -o /dev/null -w '%{http_code}' -- '<URL>'` で dev server の応答を確かめる。`000`（接続できない）なら、上記の対象選択に従いサーバーの起動と転送経路を確認・準備する。解消できない場合だけ具体的な阻害要因を報告する。
   4xx・5xx でも dev server は動いているので先に進み、画面とログで原因を調べる。
   続けて `adb -s <serial> reverse --list` と `adb -s <serial> forward --list` を控える。URL・明示引数・設定・通信から選んだ全ポートを照合し、既に別の宛先へ転送されていたら、何も起動・転送せずユーザーに伝えて止まる。
4. Mac 上で scrcpy をバックグラウンド起動し、後片付けのために scrcpy 自身の PID を控える。前景で起動すると session が止まる。

   ```bash
   # scratchpad は Mac 側の作業専用ディレクトリ
   nohup scrcpy -s <serial> --window-title 'Android' --stay-awake --max-size 1200 --window-x 100 --window-y 60 > <scratchpad>/scrcpy.log 2>&1 < /dev/null &
   echo $! > <scratchpad>/scrcpy.pid
   ```

   `--stay-awake` でデバッグ中のスリープを防ぐ。起動前の端末設定を記録し、終了後に復旧を確認する。異常終了で戻らない場合は、今回変更された設定だけを元に戻す。
   位置を指定しないと外部ディスプレイ側に出て見つからないことがある。osascript でウィンドウを動かすには補助アクセスの権限が要るため、位置は起動オプションで決める。

5. 対象URLと公開設定・対象通信から特定した必要ポート（明示引数があれば優先）をそれぞれ `adb -s <serial> reverse --no-rebind tcp:<port> tcp:<port>` で転送し、`adb -s <serial> reverse --list` で確かめる。
   手順 3 で控えた一覧に同じ `tcp:<port> tcp:<port>` があれば転送し直さず、後片付けでも外さない。
   必要ポートは `lsof -nP -iTCP:<port> -sTCP:LISTEN` で Mac 側の待ち受けを確かめ、待ち受けていなければユーザーに伝える。
6. URL を開き、3 秒待ってスクリーンショットを撮って Read tool で見る。端末の既定ブラウザが Chrome でなければ `com.android.chrome` を外す。

   ```bash
   adb -s <serial> shell am start -a android.intent.action.VIEW -d '<URL>' com.android.chrome
   sleep 3
   adb -s <serial> exec-out screencap -p > <scratchpad>/android.png
   ```

   読み込み中は白い画面になるので、空に見えたら数秒後に撮り直す。

## 操作

- タップ: `adb -s <serial> shell input tap <x> <y>`。Read tool で見た画像は縮小表示されるため、表示に添えられた倍率を掛けて実機の座標にする。
- 文字入力: `adb -s <serial> shell input text '<text>'`（空白は `%s`）。パスワードや認証コードはユーザーが入力するか、ユーザーから渡されたときだけ入れる。
- 送信などの副作用がある操作（ログイン、確認コードの再送になるボタン）は、押す前にその影響をユーザーに伝える。

## DevTools でのデバッグ

画面だけで原因が分からないとき（ログインできない、API が失敗するなど）は、端末のブラウザの DevTools に接続する。

1. `adb -s <serial> shell cat /proc/net/unix | grep -o '@[a-z_]*devtools_remote[_0-9a-z]*' | sed 's/^@//' | sort -u` でソケットを探す。
   先頭の `@` は抽象名前空間の印で、`localabstract:` に渡す名前には含めない。
   `chrome_devtools_remote` は前面のブラウザ（Chrome とは限らず、Edge のこともある）、`chrome_devtools_remote_<pid>` は pid のブラウザ。
   `adb -s <serial> shell ps -A | grep <pid>` でどのアプリか確かめる。
2. `adb -s <serial> forward --no-rebind tcp:<devtools-port> localabstract:<socket>` で転送する。`<devtools-port>` には、`adb -s <serial> forward --list` にも
   `lsof -nP -iTCP:<devtools-port> -sTCP:LISTEN` にも出ない空きポート（例: 9222）を選ぶ。
3. このスキルのディレクトリの `scripts/cdp-watch.mjs` を background 実行し、対象タブの通信・コンソール・例外を記録する。
   sbx 実行では下記の `<devtools-port>` を SSH 転送先の `<sbx-cdp-port>` に置き換える。
   `<対象URL>` は端末で開いた URL の scheme・host・port・path を保ち、秘密の query / fragment は除く。watcher は origin と path prefix が一致する候補が1件のときだけ接続し、複数なら接続前にエラー終了する。対象の path を絞って再実行し、一意にできなければ監視を開始せず報告する。無関係なタブを閉じて調整しない。
   ユーザーに操作を再現してもらい、ログを読む。URL のクエリやフラグメントの値は伏せて記録される。

   ```bash
   nohup node <skill-dir>/scripts/cdp-watch.mjs '<対象URL>' 300 <devtools-port> > <scratchpad>/cdp.log 2>&1 < /dev/null &
   echo $! > <scratchpad>/cdp-watch.pid
   ```

   接続した直後には、接続前に出ていたコンソールメッセージがまとめて再送され、同じ時刻で並ぶ。
   対処の前に出た古いエラーと取り違えないよう、`attached` の後に再現した操作のログで判断する。

`/json` のタブ一覧には、無関係な個人のタブの URL も含まれる。対象の URL の行だけを扱い、それ以外は回答に書かない。

## よくある原因

- `net::ERR_CONNECTION_REFUSED http://localhost/...`: フロントエンドが別ポート（`localhost` は 80）の API やバックエンドを呼んでいるのに、そのポートを転送していない。
  Mac 側で `lsof -nP -iTCP:<port> -sTCP:LISTEN` で待ち受けを確かめ、`adb -s <serial> reverse --no-rebind tcp:<port> tcp:<port>` を足す。
  判明した必要ポートと根拠を検証記録に残し、次回の引数なし実行でも対象プロジェクトの設定・待受と照合して利用する。ユーザーに毎回ポート引数を指定させない。
  外部の認証（Cognito など）が通っても、バックエンドへの login API が失敗するとアプリがサインアウトしてサインイン画面に戻る。
- USB を挿し直すと、`adb -s <serial> reverse` / `adb -s <serial> forward` の設定は消え、scrcpy も終了する。手順 2・4・5 をやり直す。
- 原因を探すためにプロジェクトの `.env` など秘密情報を含むファイルを読まない。待ち受けているポートと DevTools のログから判断する。

## 後片付け

作業を終えるときは、このスキルで起動したプロセスと、追加した転送だけを外す。始める前からあった scrcpy や転送は残す。
端末が複数あるときは、DevTools の手順や後片付けを含むすべての `adb` に `-s <serial>` を付ける。

以下は Mac 直接実行時の例。sbx 実行では上記の実行場所に従い、scrcpy と watcher の停止を分ける。

PID ファイルを一括で kill する例は使わない。各プロセスの起動直後に、PID と起動時刻・コマンド引数を同じマシンで記録する。

```sh
ps -p <今回起動したPID> -o pid=,lstart=,args=
```

終了時も同じ情報を取得し、起動記録と時刻・実行ファイル・serial（scrcpy）または対象URL/ポート（watcher/SSH）が一致することを確認する。一致を確認できない PID は停止せず報告する。確認できたプロセスだけ `kill <確認済みPID>` で停止し、終了を確認して対応する PID ファイルを削除する。

```sh
adb -s <serial> forward --remove tcp:<今回追加したdevtools-port>
adb -s <serial> reverse --remove tcp:<今回追加したポート>  # 今回追加した各ポートで繰り返す
```

開始時と追加時の記録を照合し、今回追加した forward / reverse の全ポートで削除を繰り返す。削除後はそれぞれ `--list` で確認し、開始前からあった転送は残す。
