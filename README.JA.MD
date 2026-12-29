# NeonPulse

[English](README.MD) | 日本語

LinuxのサブモニターにPCの状態を表示する、PythonとPySide6のデスクトップアプリです。
画面を作り替えながら、センサーの値がグラフやメーターになるまでを追える教材として公開しています。

## スクリーンショット

![NeonPulseの動作画面。左にCPU、中央に通信・ストレージ・プロセス、右にメモリ・Codex・GPUを配置](docs/screenshot.png)

1920×720での表示例です。プロセス一覧にはサンプルデータを使用しています。撮影時はCodexの取得をオフにし、GPUは未検出の状態です。

## 主な機能

- CPU、メモリ、GPUの使用状況を円形メーターとグラフで表示
- ネットワークの送受信速度、ストレージの読み書き、プロセスごとの負荷を一覧表示
- 日時、稼働時間、Codexの利用枠を同じ画面で確認

## 動作環境・依存関係

- Linux、Python 3.13系（3.13.18で動作確認）
- PySide6（画面と描画）、psutil（システム情報）、python-dotenv（環境設定）
- ストレージ情報には `lsblk`、NVIDIA GPUの監視にはNVML、Codexの利用枠にはログイン済みのCodexが必要です。

直接使うパッケージは [pyproject.toml](pyproject.toml)、依存先を含むバージョン一覧は [requirements.txt](requirements.txt) にまとめています。

## インストール

プロジェクトのルートで次のコマンドを実行します。既存の `.env` はそのまま残ります。

```bash
python3.13 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
```

## 使い方

```bash
.venv/bin/python main.py
```

起動すると指定した画面に枠なしのウィンドウが開き、監視が始まります。終了するにはウィンドウを選択して **Esc** を押します。

Linuxのアプリメニューに登録する場合は次を実行します。ログイン時にも起動する場合は末尾に `--autostart` を付けます。

```bash
.venv/bin/python packaging/install_desktop.py
```

登録時はプロジェクトの場所と実行中のPythonを自動で使います。別の場所を指定する場合は `.env` の `NEONPULSE_ROOT` と `NEONPULSE_PYTHON` を設定してください。移動したときは再登録が必要です。個人設定やログは公開しないでください。

## 設定

初期設定のまま起動できます。必要に応じてプロジェクト直下に `.env` を作り、次の例を参考に設定して再起動してください。

```dotenv
NEONPULSE_SCREEN=
NEONPULSE_CODEX=
NEONPULSE_ROOT=
NEONPULSE_PYTHON=
NEONPULSE_PROCESS_LABELS='*flask*=FLASK
*django*=DJANGO'
```

| 項目 | 設定方法 |
| --- | --- |
| `NEONPULSE_SCREEN` | 表示先の名前を指定（例：`DP-1`）。空欄なら設定した解像度と一致する画面を優先し、見つからなければメイン画面を使用 |
| `NEONPULSE_CODEX` | Codexの実行ファイルのパス。空欄なら自動検出 |
| `NEONPULSE_PROCESS_LABELS` | プロセスの表示名。1行に `*flask*=FLASK` の形式で書き、上から最初に一致した設定を標準ルールより優先します。 |
| `NEONPULSE_ROOT`、`NEONPULSE_PYTHON` | メニュー登録用のプロジェクトとPythonのパス。通常は空欄で使用 |

画面サイズや取得周期は [config/settings.py](config/settings.py)、配色とフォントは [config/theme.py](config/theme.py) で変更します。

## カスタマイズ

### カラーテーマの変更

`config/theme.py` の `BACKGROUND_COLOR` で背景色、`TEXT_PRIMARY` で主な文字色を変えられます。時計だけ色を変えたい場合は `SYSTEM_TIME_COLOR` に直接色を指定します。

### フォントの変更

共通の書体は `FONT_FAMILY` です。時計だけ変える場合は `SYSTEM_TIME_FONT_FAMILY` と `SYSTEM_TIME_FONT_PIXELS` で書体と大きさを調整します。

### レイアウトの変更

| やりたいこと | 最初に開くファイル |
| --- | --- |
| 解像度を変える | [config/settings.py](config/settings.py) の `WINDOW_WIDTH` と `WINDOW_HEIGHT`。初期値は1920×720 |
| パネルの位置や幅の配分を変える | [panels/main_window.py](panels/main_window.py) の `MainWindow`。ここで画面の大枠を作ります |
| 一つのパネルのサイズやデザインを変える | `panels/*_panel.py` と、その下の各ビュー。CPUなら [panels/cpu/main_view.py](panels/cpu/main_view.py) |
| 数値の取り方を変える | `monitors/` の該当ファイル。取得した値の配信は [core/monitor_manager.py](core/monitor_manager.py) |

解像度は自由に変更できます。画面の縦横比を大きく変えたときは、大枠の配分を決めてから各パネルの余白や部品のサイズを調整してください。

### CPUメーターを例にコードをたどる

表示側は **panels → widgets → drawing** の順に呼び出します。

1. [CPUのビュー](panels/cpu/main_view.py) が、メーターやグラフをどこに置くか決めます。
2. [メーターの部品](widgets/meters/circular_01.py) が、受け取った値に合わせて表示を更新します。
3. [円形メーターの描画処理](drawing/circular.py) が、円弧や目盛りを描きます。

メーターを移動するなら1、動き方を変えるなら2、形を変えるなら3から始めてください。共通部品の変更は、それを使っている他の画面にも反映されます。

### 監視項目の追加

1. `monitors/` に値を取得する処理を追加します。CPUなら [cpu_monitor.py](monitors/cpu_monitor.py) の `read()` が出発点です。
2. [MonitorManager](core/monitor_manager.py) の `update_all()` で値を読み、`cpu_updated` と同じようにシグナルで通知します。
3. [MainWindow](panels/main_window.py) で通知をパネルの `update_data()` につなぎ、表示する部品を配置します。

### 更新間隔の変更

**値の取得と描画は別の周期です。** CPUなどの値は標準で1秒ごとに取得し、アニメーションは毎秒24フレームを目安に動きます。次の測定までの間は表示する値を滑らかに変化させます。取得周期は `SENSOR_INTERVAL_MS`、描画は `ANIMATION_FPS` で調整できます。

### Windowsに移植するには

表示側を再利用し、主に `monitors/` のLinux依存部分をWindows向けに書き換える方針です。
CPUと稼働時間の `/proc`、ストレージの `lsblk`、GPUの `libnvidia-ml.so.1` が主な確認箇所です。
各モニターが返すキーと単位をそろえると、パネル側をそのまま使いやすくなります。
Windowsでの動作は未確認です。起動方法やフォント、タイムゾーンも環境に合わせて確認してください。

## プロジェクト構成

| ファイル・ディレクトリ | 役割 |
| --- | --- |
| [main.py](main.py) | アプリとGUI監視の起動・終了 |
| [config/](config/) | 画面設定、テーマ、プロセスの表示名 |
| [monitors/](monitors/) → [core/](core/) | データの取得と各パネルへの配信 |
| [history/](history/) | グラフに使う直近の測定値を保持 |
| [panels/](panels/) → [widgets/](widgets/) → [drawing/](drawing/) | 画面の配置、部品の動作、図形や文字の描画 |
| [logger/](logger/) | ログの記録とGUIの応答監視 |
| [packaging/](packaging/) | Linuxの起動設定の生成 |
| [tests/](tests/) | データ取得や表示のテスト |

## トラブルシューティング

### 表示先が違う・画面が収まらない

`NEONPULSE_SCREEN` と `WINDOW_WIDTH`、`WINDOW_HEIGHT` を確認してください。表示先を変えてもウィンドウのサイズは自動では変わりません。

### 長時間起動すると数値の更新が止まる

Python 3.14系で履歴の追加時に例外が繰り返し発生したため、現在は3.13系を使用しています。原因と長時間運転での解消は未確認です。再発時は `logs/neonpulse.log` と起動した端末のエラーを確認してください。

### Codexの利用枠が表示されない

Codexの利用枠は通常5分ごとに、ログイン済みのCodexの `app-server` から取得します。
通信仕様や応答形式の変更で表示できなくなる可能性があります。その際は [取得処理](monitors/codex_usage_reader.py) と [更新処理](monitors/chat_gpt_monitor.py) を確認してください。使わない場合は設定の `CHAT_GPT_ENABLED` を `False` にします。

## 謝辞

NeonPulseは、以下のオープンソースソフトウェアを
利用して開発されています。

- [Python](https://www.python.org/)
- [PySide6 / Qt for Python](https://doc.qt.io/qtforpython-6/)
- [psutil](https://github.com/giampaolo/psutil)
- [python-dotenv](https://github.com/theskumar/python-dotenv)

素晴らしいソフトウェアを開発・維持してくださっている
開発者およびコミュニティの皆様に感謝します。

## ライセンス

学習、改造、再配布は自由です。改善や環境ごとの調整は各自で楽しんでください。
商品化する場合は、NeonPulseとは別の名前を使ってください。使用料も連絡も不要です。詳しくは [利用条件](LICENSE) をご覧ください。
