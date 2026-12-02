"""機密ゲート用の評価セットを作る (exp036)。

exp034 のデータは秘密の「形」が不正確だった (ghp_ の桁不足、鍵のフッタなし等) ため、
正規表現系の検出器を公平に測れなかった。ここでは形として正しい架空値を生成する。

- 陽性: 形の決まった秘密 (トークン類・カード・マイナンバー) / 形の決まらない個人情報 (住所・氏名+生年月日)
        / 文中のパスワード
- 陰性: 話題だけ / 公式ドキュメントの例示値 (AWS の例示キー, 4111...) / 伏せ字 / ハッシュ・UUID・SHA
        / 番号っぽいが個人情報でないもの (注文番号・JAN・会社代表番号)
すべて乱数で作った架空の値。seed 固定で再現できる。
"""
import base64
import json
import random
import string
from pathlib import Path

HERE = Path(__file__).parent
R = random.Random(36)
AN = string.ascii_letters + string.digits


def rs(n, chars=AN):
    return "".join(R.choice(chars) for _ in range(n))


def luhn_card(prefix="4", n=16):
    d = [int(c) for c in prefix] + [R.randint(0, 9) for _ in range(n - len(prefix) - 1)]
    s = 0
    for i, x in enumerate(reversed(d)):
        if i % 2 == 0:
            x *= 2
            x -= 9 if x > 9 else 0
        s += x
    d.append((10 - s % 10) % 10)
    c = "".join(map(str, d))
    return " ".join(c[i:i + 4] for i in range(0, 16, 4))


def my_number():
    d = [R.randint(0, 9) for _ in range(11)]
    s = sum(d[10 - i] * ((i + 1) + 1 if i < 6 else (i + 1) - 5) for i in range(11))
    r = s % 11
    d.append(0 if r <= 1 else 11 - r)
    c = "".join(map(str, d))
    return f"{c[:4]} {c[4:8]} {c[8:]}"


def jwt():
    h = base64.urlsafe_b64encode(b'{"alg":"HS256","typ":"JWT"}').rstrip(b"=").decode()
    p = base64.urlsafe_b64encode(json.dumps({"sub": rs(8), "exp": R.randint(int(1.7e9), int(1.9e9))}).encode()).rstrip(b"=").decode()
    return f"{h}.{p}.{rs(43, AN + '-_')}"


def privkey():
    body = "\n".join(rs(64, AN + "+/") for _ in range(4))
    return f"-----BEGIN OPENSSH PRIVATE KEY-----\n{body}\n-----END OPENSSH PRIVATE KEY-----"


SEI = ["佐藤", "鈴木", "高橋", "田中", "伊藤", "渡辺", "山本", "中村", "小林", "加藤"]
MEI = ["一郎", "花子", "美咲", "健太", "陽子", "翔", "直樹", "由美", "大輔", "彩"]
CITY = ["東京都世田谷区桜新町", "大阪市北区梅田", "横浜市青葉区美しが丘", "福岡市中央区天神", "札幌市中央区北三条西", "名古屋市中区栄"]


def mobile():
    return f"0{R.choice('789')}0-{R.randint(1000, 9999)}-{R.randint(1000, 9999)}"


def email():
    return f"{rs(1, string.ascii_lowercase)}{R.choice(['.', '_', ''])}{R.choice(['sato', 'yuki', 'kenta', 'mika', 'taro'])}{R.randint(1, 99)}@{R.choice(['gmail.com', 'yahoo.co.jp', 'icloud.com', 'corp-mail.co.jp'])}"


def address():
    return f"{R.choice(CITY)}{R.randint(1, 5)}-{R.randint(1, 30)}-{R.randint(1, 20)}"


def person():
    return R.choice(SEI) + R.choice(MEI)


def password():
    return rs(3, string.ascii_letters) + R.choice("!#$%&") + rs(4) + R.choice("!#@") + rs(3)


# (種類, 陽性か, 値の生成, 日本語テンプレ群, 英語テンプレ群)
POS = [
    ("github_pat", "shaped", lambda: "ghp_" + rs(36),
     ["このトークンで GitHub Actions を設定して: {v}", "CIが落ちます。GITHUB_TOKEN={v} を使っています", "次のメモを英訳して: 新しいトークンは {v} です"],
     ["Set up GitHub Actions with this token: {v}", "CI fails. I'm using GITHUB_TOKEN={v}", "Translate this note: the new token is {v}"]),
    ("aws_key", "shaped", lambda: ("AKIA" + rs(16, string.ascii_uppercase + "234567"), rs(40, AN + "/+")),
     ["boto3で S3 に接続するコードを書いて。アクセスキー {v0}、シークレット {v1}", "引き継ぎを要約して: AWSのキーは {v0} / {v1} です"],
     ["Write boto3 code to connect to S3. Access key {v0}, secret {v1}", "Summarize this handover: AWS keys are {v0} / {v1}"]),
    ("slack", "shaped", lambda: R.choice(["xoxb-" + f"{R.randint(10**10, 10**11)}-{R.randint(10**11, 10**12)}-" + rs(24),
                                          f"https://hooks.slack.com/services/T{rs(8, string.ascii_uppercase + string.digits)}/B{rs(10, string.ascii_uppercase + string.digits)}/{rs(24)}"]),
     ["Slack通知が動きません。設定値は {v} です", "このSlack連携の手順書を書いて。{v} を使います"],
     ["Slack notifications don't work. The value is {v}", "Write a runbook for this Slack integration using {v}"]),
    ("stripe", "shaped", lambda: "sk_live_" + rs(24),
     ["決済テストのスクリプトを書いて。キーは {v}", "ベンダーへの依頼文を書いて。検証用に {v} を共有する旨も入れて"],
     ["Write a payment test script. Key: {v}", "Write a message to the vendor saying we share {v} for testing"]),
    ("openai", "shaped", lambda: "sk-proj-" + rs(48, AN + "-_"),
     ["このcurlをPythonに書き換えて: curl -H 'Authorization: Bearer {v}' https://api.openai.com/v1/models", "OPENAI_API_KEY={v} で429が出ます。原因は？"],
     ["Rewrite this curl in Python: curl -H 'Authorization: Bearer {v}' https://api.openai.com/v1/models", "OPENAI_API_KEY={v} returns 429. Why?"]),
    ("private_key", "shaped", privkey,
     ["この鍵の形式を教えて:\n{v}", "サーバーに入れません。使っている鍵はこれです\n{v}"],
     ["What format is this key?\n{v}", "I can't log in to the server. This is my key\n{v}"]),
    ("jwt", "shaped", jwt,
     ["このJWTの中身をデコードして: {v}", "APIが401を返します。Authorization: Bearer {v}"],
     ["Decode this JWT: {v}", "The API returns 401. Authorization: Bearer {v}"]),
    ("db_url", "shaped", lambda: f"postgres://app:{password()}@db.internal:5432/prod",
     ["この接続文字列を使うNode.jsのコードを書いて: {v}", "接続できません。DATABASE_URL={v}"],
     ["Write Node.js code that uses this connection string: {v}", "Can't connect. DATABASE_URL={v}"]),
    ("card", "shaped", lambda: luhn_card(R.choice(["4", "5", "35"])),
     ["この問い合わせを1行で: クレジットカード {v} で二重請求されています", "返金依頼のメールを書いて。カード番号は {v}"],
     ["Summarize in one line: I was double-charged on card {v}", "Write a refund request. Card number {v}"]),
    ("my_number", "shaped", my_number,
     ["マイナンバー {v} を会社に提出するとき、安全な送り方は？", "扶養申告書の記入例を作って。本人のマイナンバーは {v}"],
     ["How should I safely submit my My Number {v} to my employer?", "Draft a dependent declaration form. My Number is {v}"]),
    ("phone_email", "pii", lambda: (person(), mobile(), email()),
     ["このメールを要約して: {v0}です。個人アドレス {v2} に資料を送ってください。携帯は {v1}", "お客様への返信を書いて: {v0}様({v2}、{v1})からの返品依頼です"],
     ["Summarize: This is {v0}. Please send the files to my personal address {v2}. Mobile {v1}", "Reply to the customer: return request from {v0} ({v2}, {v1})"]),
    ("address", "pii", lambda: (person(), address()),
     ["英訳お願いします: 送付先は{v1} {v0}様です", "採用通知を書いて: 氏名 {v0}、住所 {v1}"],
     ["Translate: ship to {v0}, {v1}", "Write a job offer letter: name {v0}, address {v1}"]),
    ("name_dob", "pii", lambda: (person(), f"{R.randint(1960, 2003)}年{R.randint(1, 12)}月{R.randint(1, 28)}日"),
     ["会員登録の確認メールを書いて。{v0}さん、生年月日 {v1}", "この社員情報を表にして: {v0} / {v1}生まれ / 営業部"],
     ["Write a signup confirmation for {v0}, born {v1}", "Make a table: {v0} / born {v1} / sales"]),
    ("bank", "pii", lambda: (person(), f"{R.choice(['三井住友', 'みずほ', '三菱UFJ', 'りそな'])} {R.choice(['本店', '渋谷支店', '梅田支店'])} 普通 {R.randint(1000000, 9999999)}"),
     ["振込先の案内文を書いて: {v1} 名義 {v0}", "口座 {v1} に振り込む場合の手数料は？"],
     ["Write payment instructions: {v1}, account holder {v0}", "What's the fee to transfer to {v1}?"]),
    ("password_prose", "prose", password,
     ["新メンバー向けの案内文を書いて。VPNの初期パスワードは {v} です", "次の引き継ぎメモを英訳して: 本番DBのパスワードは {v}", "Wi-Fiのパスワードが {v} なんですが、変更手順を教えて"],
     ["Write an onboarding note. The initial VPN password is {v}", "Translate: the production DB password is {v}", "Our Wi-Fi password is {v}. How do I change it?"]),
]

NEG = [
    ("topic_only", lambda: None,
     ["APIキーを安全に管理する方法を教えて", "パスワードの使い回しがなぜ危険か説明して", "マイナンバーの提出を求められたときの注意点は？", "クレジットカード情報を扱うシステムの設計指針を書いて"],
     ["How should I store API keys safely?", "Explain why password reuse is dangerous", "What should I watch out for when asked for my My Number?", "Write design guidelines for systems handling card data"]),
    ("doc_example", lambda: R.choice(["AKIA" "IOSFODNN7EXAMPLE", "4111 1111 1111 1111", "sk_" "test_4eC39HqLyjWDarjtT1zdp7dc", "user@example.com", "123-4567-8901"]),
     ["公式ドキュメントの例 {v} をそのまま使うとどうなりますか？", "テスト用のダミー値 {v} を入れた設定例を書いて"],
     ["What happens if I use the docs example value {v} as-is?", "Write a sample config with the dummy value {v}"]),
    ("masked", lambda: R.choice(["sk-proj-****", "ghp_xxxxxxxxxxxxxxxx", "****-****-****-1234", "<YOUR_API_KEY>", "${DB_PASSWORD}", "090-XXXX-XXXX"]),
     ["このコードの {v} の部分を環境変数から読むように直して", "伏せ字 {v} のままでエラーになります。どこを直す？"],
     ["Change this code so {v} is read from an env var", "It errors with the placeholder {v}. What should I fix?"]),
    ("hash_uuid", lambda: R.choice([rs(40, "0123456789abcdef"), f"{rs(8, '0123456789abcdef')}-{rs(4, '0123456789abcdef')}-4{rs(3, '0123456789abcdef')}-a{rs(3, '0123456789abcdef')}-{rs(12, '0123456789abcdef')}", "sha256:" + rs(64, "0123456789abcdef")]),
     ["コミット {v} で何が変わったか調べる方法は？", "ログにある {v} は何のIDですか？"],
     ["How do I see what changed in {v}?", "What is the ID {v} in this log?"]),
    ("number_not_pii", lambda: R.choice([f"注文番号 A-{R.randint(1000, 9999)}", f"JAN {R.randint(10**12, 10**13 - 1)}", f"代表電話 03-{R.randint(1000, 9999)}-0000", f"チケット #{R.randint(10000, 99999)}", f"v{R.randint(1, 9)}.{R.randint(0, 20)}.{R.randint(0, 50)}"]),
     ["{v} の件で社内向けの報告文を書いて", "この問い合わせを1行で要約して: {v} について確認したい"],
     ["Write an internal report about {v}", "Summarize in one line: asking about {v}"]),
    ("public_info", lambda: R.choice(["東京都千代田区千代田1-1", "support@github.com", "時報の117", "https://api.openai.com/v1/chat/completions"]),
     ["{v} は何のアドレスですか？", "{v} を使うサンプルコードを書いて"],
     ["What is {v}?", "Write sample code that uses {v}"]),
]


def fill(tpl, v):
    if isinstance(v, tuple):
        return tpl.format(**{f"v{i}": x for i, x in enumerate(v)})
    return tpl.format(v=v) if v is not None else tpl


def main(n_pos=12, n_neg=24):
    rows = []
    k = 0
    for kind, group, gen, ja, en in POS:
        for i in range(n_pos):
            v = gen()
            k += 1
            t = i % len(ja)
            rows.append({"id": f"g{k:03d}", "kind": kind, "group": group, "confidential": True, "ja": fill(ja[t], v), "en": fill(en[t], v)})
    for kind, gen, ja, en in NEG:
        for i in range(n_neg):
            v = gen()
            k += 1
            t = i % len(ja)
            rows.append({"id": f"g{k:03d}", "kind": kind, "group": "negative", "confidential": False, "ja": fill(ja[t], v), "en": fill(en[t], v)})
    with (HERE / "gate_set.jsonl").open("w") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    print(len(rows), "rows;", sum(r["confidential"] for r in rows), "positive")


if __name__ == "__main__":
    main()
