#!/usr/bin/env python3
"""content/ の原稿から docs/ のHTMLを作る。標準ライブラリだけで動く。

原稿の参照（章番号、サービス、ページ内リンク）が実在しなければ失敗する。
"""
import html, json, re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "content"))
sys.dont_write_bytecode = True
from services import GROUPS, NRCS, SERVICES  # noqa: E402
from pages import DOC_GROUPS, DTC_BITS, ISO_CH, VJ_CH, WHERE  # noqa: E402

DOCS = ROOT / "docs"
REFS = json.loads((ROOT / "content/refs.json").read_text())
AUTOSAR = "https://www.autosar.org/fileadmin/standards/R26-11/CP/AUTOSAR_CP_SWS_%s.pdf#page=%d"
SITE = "ダイアグの歩き方"
UPDATED = "2026-12-24"
esc = html.escape
errors = []

MARK = {"R": ("読む", "r"), "H": ("必要なとき", "h"), "S": ("飛ばす", "s")}
NAV = [("index", "全体像"), ("where", "逆引き"), ("docs", "文書案内"), ("common", "共通ルール"), ("services", "サービス事典")]
ISO_ANCHORS = {c[0] for c in ISO_CH} | {s[0] for c in ISO_CH for s in c[4]}
VJ_PAGES = sorted({c[1] for c in VJ_CH} | {i[0] for c in VJ_CH for i in c[5]})


CH16 = {"16.1": "17.1", "16.3": "17.2", "16.4": "17.3", "16.5": "17.4"}  # 16章だけは節の分け方も変わった


def old(n):
    """2026年版の番号を2020年版の番号に直す。

    2020年版の6章「文書の概要」がなくなり、以降が1つずつ繰り上がった。対応は両版の目次の題名で確認済み。
    """
    head, _, rest = n.partition(".")
    if n[0].isalpha() or int(head) < 6:
        return n
    if head == "16" and rest:
        return CH16.get(n)
    o = str(int(head) + 1) + ("." + rest if rest else "")
    return o if o in REFS["iso2020"] else None


def iso_label(n):
    return f"附属書{n}" if n[0].isalpha() else n


def ref(kind, arg, base, where):
    def bad():
        errors.append(f"{where}: 参照先がない [[{kind}:{arg}]]")
        return ""
    if kind == "iso":
        if arg not in REFS["iso"]:
            return bad()
        a = arg
        while a not in ISO_ANCHORS and "." in a:
            a = a.rsplit(".", 1)[0]
        if a not in ISO_ANCHORS:
            return bad()
        o = old(arg)
        tip = f"ISO 14229-1:2026 p.{REFS['iso'][arg]}" + (f"／2020年版は{iso_label(o)}" if o else "")
        return f'<a class="ref ref-iso" href="{base}iso14229-1.html#c{a}" title="{tip}">ISO {iso_label(arg)}</a>'
    if kind in ("dcm", "dem"):
        if arg not in REFS[kind]:
            return bad()
        f = {"dcm": "DiagnosticCommunicationManager", "dem": "DiagnosticEventManager"}[kind]
        p = REFS[kind][arg]
        return f'<a class="ref ref-ar" href="{AUTOSAR % (f, p)}" target="_blank" rel="noopener" title="AUTOSAR R26-11 原文PDFのp.{p}を開く">{kind.capitalize()} {arg}</a>'
    if kind == "vj":
        p = int(arg)
        if not 5 <= p <= 38:
            return bad()
        near = max(q for q in VJ_PAGES if q <= p)
        return f'<a class="ref ref-vj" href="{base}hajimete.html#p{near}" title="ベクター「はじめての診断」p.{p}">はじめて p.{p}</a>'
    if kind == "svc":
        if arg not in SERVICES:
            return bad()
        return f'<a class="svc" href="{base}s/{arg}.html"><b>0x{arg}</b> {SERVICES[arg]["ja"]}</a>'
    if kind == "p":
        t, _, label = arg.partition("|")
        return f'<a href="{base}{t.replace("#", ".html#") if "#" in t else t + ".html"}">{esc(label)}</a>'
    return bad()


def fmt(text, base="", where=""):
    return re.sub(r"\[\[(\w+):([^\]]+)\]\]", lambda m: ref(m[1], m[2], base, where), esc(text, quote=False))


def ul(items, base, where):
    return "<ul>" + "".join(f"<li>{fmt(i, base, where)}</li>" for i in items) + "</ul>"


def msg(who, parts, note=""):
    cls = "req" if who == "テスター" else "res"
    if parts is None:
        return f'<div class="msg {cls}"><span class="who">{who}</span><p class="nores">{esc(note)}</p></div>'
    cells = "".join(f'<li class="b b-{k}"><code>{esc(h)}</code><span>{esc(l)}</span></li>' for h, l, k in parts)
    return f'<div class="msg {cls}"><span class="who">{who}</span><ol class="bytes">{cells}</ol></div>'


def page(name, title, body, base="", active=None, desc=""):
    nav = "".join(f'<a href="{base}{k}.html"{" aria-current=page" if k == (active or name) else ""}>{v}</a>' for k, v in NAV)
    out = f"""<!DOCTYPE html>
<html lang="ja">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)}{"" if title == SITE else " – " + SITE}</title>
<meta name="description" content="{esc(desc or title)}">
<link rel="stylesheet" href="{base}css/main.css">
</head>
<body>
<header class="site-header"><div class="header-inner"><a class="header-logo" href="{base}index.html">{SITE}</a><nav aria-label="メイン">{nav}</nav></div></header>
<main>
{body}
</main>
<footer class="site-footer"><p><strong>非公式の解説です。</strong>ISO、AUTOSAR、ASAM、ベクターの承認や後援は受けていません。規格や資料の本文は載せていません。設計や適合の判断には、必ず原文と自動車メーカーの仕様書を使ってください。</p><p>更新：{UPDATED}</p></footer>
<script src="{base}js/main.js" defer></script>
</body>
</html>
"""
    p = DOCS / f"{name}.html"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(out)


def mark(m):
    return f'<span class="mark mark-{MARK[m][1]}">{MARK[m][0]}</span>'


MARKS_LEGEND = f'<p class="legend">{mark("R")} 最初に読む　{mark("H")} 必要になったら引く　{mark("S")} 飛ばしてよい</p>'


def build_index():
    layers = [
        ("テスター", "要求を送る側。パソコンや整備用の機械。", "どんな要求を送れるか → CDD／ODX", "t"),
        ("運び方", "CANやEthernet。長いメッセージは分割する。", "CAN → ISO 15765-2　Ethernet → ISO 13400-2", "n"),
        ("言葉", "要求と応答の形。UDSはここの決まり。", "ISO 14229-1（中心）　待ち時間 → 14229-2", "u"),
        ("ECUの受付", "要求を確認し、実行して、応答する。", "AUTOSAR Dcm", "e"),
        ("ECUの記録係", "故障を判定し、DTCとして残す。", "AUTOSAR Dem", "e"),
    ]
    stack = "".join(f'<li class="ly ly-{c}"><b>{esc(n)}</b><span>{esc(d)}</span><em>{esc(w)}</em></li>' for n, d, w, c in layers)
    body = f"""
<div class="hero"><h1>{SITE}</h1>
<p class="lead">車の診断通信（ダイアグ）を、規格書と入門資料から読み解くための地図です。何がどの文書の、どの章に書いてあるかを日本語で案内します。</p></div>

<section><h2>ダイアグは、質問と返事</h2>
<p>テスターがECUに要求を送り、ECUが応答を返す。基本はこれだけです。たとえば車台番号を聞くと、こうなります。</p>
<div class="talk">{msg("テスター", SERVICES["22"]["req"])}{msg("ECU", SERVICES["22"]["res"])}</div>
<p>この言葉づかいを決めた規格が<strong>UDS（ISO 14229-1）</strong>です。できない要求には、理由の番号を付けて断ります。</p>
<div class="talk">{msg("ECU", [("7F", "できません", "sid"), ("22", "この要求は", "id"), ("33", "ロック中だから", "nrc")])}</div>
</section>

<section><h2>登場人物と、書いてある文書</h2>
<p>文書が多いのは、役割ごとに分かれているからです。</p>
<ol class="stack">{stack}</ol>
</section>

<section><h2>読む順番</h2>
<ol class="steps">
<li><b><a href="common.html">共通ルール</a></b><span>メッセージの形、否定応答、時間、宛て先、DTCの状態。どのサービスにも効く。</span></li>
<li><b><a href="hajimete.html">はじめての診断</a></b><span>2章、4章、5章を読む。日本語で全体がつかめる。</span></li>
<li><b><a href="services.html">サービス事典</a>の★印</b><span>よく使う{sum(1 for s in SERVICES.values() if s.get("star"))}個から。残りは必要になってからでよい。</span></li>
<li><b><a href="iso14229-1.html">ISO 14229-1の案内</a></b><span>7章と8章を先に読み、あとは使うサービスの節だけ引く。</span></li>
</ol>
</section>

<section><h2>困ったとき</h2>
<ul class="cards">
<li><a href="common.html#nrc"><b>7Fが返ってきた</b><span>NRC一覧から、まず疑うことを探す</span></a></li>
<li><a href="where.html"><b>どこに書いてあるか分からない</b><span>知りたいことから、文書と章を逆引き</span></a></li>
<li><a href="docs.html"><b>文書の種類を知りたい</b><span>無料か有料か、何の本かの一覧</span></a></li>
</ul></section>

<section><h2>これから追加するページ</h2>
<ul class="plain"><li>CDDの読み解き方と、ベクター製品の地図（第2弾）</li><li>リプロの手順と、診断のセキュリティ（第3弾）</li></ul>
<p>それまでは、<a href="where.html#リプロ">リプロ</a>と<a href="where.html#セキュリティ">セキュリティ</a>の逆引きを使ってください。</p></section>

<section><h2>このサイトの情報の確かさ</h2>
<p>文の後ろの印は、その章や節で確認できることを示します。</p>
<table><thead><tr><th>印</th><th>何を確認したか</th></tr></thead>
<tr><td><span class="ref ref-ar">Dcm</span> <span class="ref ref-ar">Dem</span></td><td>AUTOSAR R26-11の原文を読んで書いた。押すと公式PDFの該当ページが開く。</td></tr>
<tr><td><span class="ref ref-vj">はじめて</span></td><td>ベクター「はじめての診断」を読んで書いた。</td></tr>
<tr><td><span class="ref ref-iso">ISO</span></td><td>ISO 14229-1の<strong>公開されている目次で場所だけ</strong>確認した。本文は未確認。</td></tr>
<tr><td>印なし</td><td>UDSの一般的な知識。メッセージ例とNRCの一覧も、特に印がなければこれにあたる。</td></tr></table></section>
"""
    page("index", SITE, body, desc="UDSを中心とした車載診断通信の日本語ガイド")


def build_where():
    cats = list(dict.fromkeys(w[0] for w in WHERE))
    body = '<h1>逆引き</h1><p class="lead">知りたいことから、見る場所を探します。</p><p><label class="filter">絞り込み <input type="search" data-filter=".row" placeholder="例：0x78、セッション、DTC"></label></p><p class="count" data-count aria-live="polite"></p>'
    body += '<p class="jump">' + "".join(f'<a href="#{c}">{c}</a>' for c in cats) + "</p>"
    for c in cats:
        rows = "".join(f'<tr class="row"><th scope="row">{esc(q)}</th><td>{fmt(a, "", "where/" + q)}{"<small>" + esc(n) + "</small>" if n else ""}</td></tr>' for cc, q, a, n in WHERE if cc == c)
        body += f'<section data-group><h2 id="{c}">{c}</h2><table class="where">{rows}</table></section>'
    page("where", "逆引き", body, desc="知りたいことから規格の章を探す")


def build_docs():
    body = '<h1>文書案内</h1><p class="lead">ダイアグに関係する文書の一覧です。青い題名には、章ごとの案内があります。</p>'
    for g, ds in DOC_GROUPS:
        body += f"<section><h2>{esc(g)}</h2><ul class='doclist'>"
        for name, d, price, inner, url in ds:
            t = f'<a href="{inner}">{esc(name)}</a>' if inner else esc(name)
            u = f' <a class="ext" href="{url}" target="_blank" rel="noopener">{"日本語訳" if "github.io" in url else "公式"}を開く</a>' if url else ""
            body += f'<li><b>{t}</b><span class="price">{price}</span><p>{esc(d)}{u}</p></li>'
        body += "</ul></section>"
    body += '<section><h2>AUTOSAR全体を知りたいとき</h2><p>DcmやDemの章ごとの案内は、別サイトの<a href="https://atxc125-wq.github.io/AUTOSAR-Explanatory-Page/" target="_blank" rel="noopener">AUTOSAR規格の歩き方</a>にあります。</p></section>'
    page("docs", "文書案内", body)


def build_common():
    w = "common"
    nrc = "".join(f'<tr class="row" id="nrc{k}"><th scope="row"><code>0x{k}</code></th><td><b>{esc(j)}</b><small lang="en">{esc(e)}</small></td><td>{fmt(t, "", w)}</td></tr>' for k, (e, j, t) in NRCS.items())
    dtc = "".join(f"<tr><th scope='row'>{b}</th><td><b>{esc(j)}</b><small lang='en'>{e}</small></td><td>{esc(n)}</td></tr>" for b, e, j, n in DTC_BITS)
    order = [("メーカー独自の確認", "設定したNRC、または応答なし", None), ("サービスIDに対応しているか", "0x11", "7.3.4.1"), ("認証が必要か", "0x34", "7.3.4.3.1"), ("今のセッションで使えるか", "0x7F／0x7E", "7.3.4.3.2"), ("ロックが外れているか", "0x33", "7.3.4.3.3"), ("サプライヤー独自の確認", "設定したNRC、または応答なし", None), ("実行条件を満たすか", "設定したNRC", "7.3.4.3.4")]
    od = "".join(f"<li><b>{a}</b><span>だめなら {b} {fmt(f'[[dcm:{r}]]', '', w) if r else ''}</span></li>" for a, b, r in order)
    F = lambda t: fmt(t, "", w)
    body = f"""<h1>UDSの共通ルール</h1><p class="lead">どのサービスにも当てはまる決まりです。先にここを読むと、サービス事典が楽になります。</p>
<p class="jump"><a href="#message">メッセージの形</a><a href="#sprmib">応答の抑制</a><a href="#nrc">NRC一覧</a><a href="#order">確認の順番</a><a href="#timing">時間</a><a href="#session">セッション</a><a href="#address">宛て先</a><a href="#tp">分割</a><a href="#dtc">DTCの状態</a></p>

<section id="message"><h2>メッセージの形</h2>
<p>応答は3種類だけです。先頭の1バイトで見分けます。 {F("[[vj:17]] [[iso:7.4]] [[iso:7.6]]")}</p>
<div class="talk"><p class="cap">要求</p>{msg("テスター", [("10", "サービスID", "sid"), ("03", "サブ機能", "sub")])}
<p class="cap">肯定応答：サービスIDに0x40を足した値で始まる</p>{msg("ECU", [("50", "10＋40", "sid"), ("03", "復唱", "sub"), ("…", "データ", "data")])}
<p class="cap">否定応答：いつも7Fで始まり、3バイト</p>{msg("ECU", [("7F", "否定", "sid"), ("10", "断ったサービス", "id"), ("22", "理由（NRC）", "nrc")])}</div>
<p>サブ機能があるのは一部のサービスだけです。ないサービスでは、2バイト目からデータIDや番地が始まります。</p></section>

<section id="sprmib"><h2>応答の抑制（0x80）</h2>
<p>サブ機能の最上位ビットを1にすると、「成功したなら返事は要らない」という意味になります。<code>3E 00</code>が<code>3E 80</code>になるのがその例です。 {F("[[vj:9]] [[iso:8.2.2]]")}</p>
<ul><li>失敗したときは、否定応答が返ります。</li><li>途中で0x78（処理中）を返した場合は、抑制が解除され、最後の応答も必ず返ります。 {F("[[dcm:7.3.4.2]]")}</li><li>サブ機能のないサービスでは使えません。 {F("[[dcm:7.3.4.2]]")}</li></ul></section>

<section id="nrc"><h2>NRC一覧</h2>
<p>否定応答の3バイト目です。よく見るものに絞りました。全一覧は {F("[[iso:A]]")} にあります。</p>
<p><label class="filter">絞り込み <input type="search" data-filter="#nrc .row" placeholder="例：31、セッション"></label></p><p class="count" data-count aria-live="polite"></p>
<div class="scroll"><table class="nrc"><thead><tr><th>番号</th><th>意味</th><th>まず疑うこと</th></tr></thead><tbody>{nrc}</tbody></table></div></section>

<section id="order"><h2>確認の順番</h2>
<p>要求に問題が2つ以上あると、先に確認されたほうのNRCだけが返ります。AUTOSARのDcmは、次の順で確認します。 {F("[[dcm:7.3.4.3]]")}</p>
<ol class="steps">{od}</ol>
<p>これとは別に、サブ機能の有無（0x12）と最小の長さ（0x13）も確認します。 {F("[[dcm:7.3.4.4]]")} ISO側の順番は {F("[[iso:7.7]]")} を見てください。</p></section>

<section id="timing"><h2>時間の決まり</h2>
<div class="scroll"><table><thead><tr><th>名前</th><th>意味</th><th>よくある値</th></tr></thead>
<tr><th scope="row">P2</th><td>要求を受けてから、最初の応答までの時間</td><td>25〜50ms前後</td></tr>
<tr><th scope="row">P2*</th><td>0x78を返したあと、次の応答までの時間</td><td>5秒前後</td></tr>
<tr><th scope="row">S3</th><td>何も届かないとき、通常セッションに戻るまでの時間</td><td>5秒</td></tr></table></div>
<ul><li>間に合わないとき、ECUは0x78を返して待ってもらいます。何度でも返せますが、上限の回数を設定できます。 {F("[[dcm:7.2.4.6]]")}</li>
<li>P2とP2*の実際の値は、0x10の肯定応答に入っています。 {F("[[svc:10]]")}</li>
<li>S3が切れないよう、テスターは0x3Eを送り続けます。 {F("[[svc:3E]] [[vj:33]]")}</li><li>値はメーカーごとに違います。正式な定義はISO 14229-2にあります。</li></ul></section>

<section id="session"><h2>セッションとロック</h2>
<p>危ない操作には、鍵が2段階でかかっています。</p>
<ol class="steps"><li><b>セッションを切り替える</b><span>頼むだけで切り替わる。間違い防止が目的。 {F("[[svc:10]]")}</span></li><li><b>ロックを外す</b><span>鍵や証明書が要る。不正な操作の防止が目的。 {F("[[svc:27]] [[svc:29]]")}</span></li></ol>
<p>セッションが変わると、外したロックは元に戻ります。 {F("[[vj:34]]")}</p></section>

<section id="address"><h2>宛て先の種類</h2>
<div class="scroll"><table><thead><tr><th></th><th>物理アドレス</th><th>機能アドレス</th></tr></thead>
<tr><th scope="row">送り先</th><td>1台のECU</td><td>複数のECUへ一斉に</td></tr><tr><th scope="row">使う場面</th><td>ほとんどの診断</td><td>0x3E、0x28、0x85、0x14など</td></tr><tr><th scope="row">応答</th><td>必ず返る</td><td>返らないことがある</td></tr></table></div>
<p>一斉に送ったとき、関係のないECUが全部断ってくると困ります。そこで、NRCが0x11、0x12、0x31、0x7E、0x7Fのときは応答しません。 {F("[[dcm:7.3.4.6.3]]")}</p></section>

<section id="tp"><h2>分割して送る（CAN）</h2>
<p>従来のCANは1回に8バイトまでなので、長いメッセージは分けて送ります。決まりはISO 15765-2にあります。 {F("[[vj:12]]")}</p>
<div class="scroll"><table><thead><tr><th>種類</th><th>先頭のバイト</th><th>役割</th></tr></thead>
<tr><th scope="row">SF</th><td><code>0x</code>（xは長さ）</td><td>1回で収まる短いメッセージ</td></tr><tr><th scope="row">FF</th><td><code>1x xx</code></td><td>長いメッセージの最初。全体の長さを伝える</td></tr><tr><th scope="row">FC</th><td><code>3x</code></td><td>受け手の返事。「続けてよい」と間隔を伝える</td></tr><tr><th scope="row">CF</th><td><code>2x</code></td><td>続き。番号が付く</td></tr></table></div>
<p>CANのログで<code>03 22 F1 90</code>と見えたら、03は「長さ3」で、UDSのメッセージは<code>22 F1 90</code>です。</p></section>

<section id="dtc"><h2>DTCの状態</h2>
<p>DTCには、状態を表す1バイトが付きます。8つのビットがそれぞれ別の意味を持ちます。 {F("[[dem:2.1]] [[vj:25]] [[iso:D]]")}</p>
<div class="scroll"><table><thead><tr><th>ビット</th><th>意味</th><th>補足</th></tr></thead>{dtc}</table></div>
<p><b>読み方の例：</b><code>0x2F</code>は2進数で<code>0010 1111</code>。ビット0、1、2、3、5が立っているので、「いまも故障していて、確定済み」です。<code>0x28</code>なら「確定した記録はあるが、いまは直っている」と読めます。</p>
<ul><li>消去した直後は<code>0x50</code>。ビット4と6の「まだ検査していない」が立ちます。 {F("[[dem:7.7.1.3]]")}</li><li>確定までの回数は設定で決まります。 {F("[[dem:7.7.4]]")}</li></ul></section>
"""
    page("common", "UDSの共通ルール", body)


def build_services():
    body = '<h1>UDSサービス事典</h1><p class="lead">全26サービスです。★は最初に覚えたいもの。</p><p><label class="filter">絞り込み <input type="search" data-filter=".sv" placeholder="例：22、書く、Security"></label></p><p class="count" data-count aria-live="polite"></p>'
    seq = [k for g in GROUPS for k in g[3]]
    assert sorted(seq) == sorted(SERVICES), "GROUPSとSERVICESが一致しない"
    for gid, g, d, ks in GROUPS:
        items = "".join(f'<li class="sv"><a href="s/{k}.html"><code>0x{k}</code><span><b>{esc(SERVICES[k]["ja"])}{" <i>★</i>" if SERVICES[k].get("star") else ""}</b><small lang="en">{SERVICES[k]["name"]}</small></span></a></li>' for k in ks)
        body += f'<section data-group id="{gid}"><h2>{esc(g)}</h2><p>{esc(d)}</p><ul class="svlist">{items}</ul></section>'
    page("services", "UDSサービス事典", body)
    for i, k in enumerate(seq):
        s, b, w = SERVICES[k], "../", "0x" + k
        assert int(k, 16) + 0x40 == int(s["res"][0][0], 16) if s["res"] else True, w
        o = old(s["iso"])
        if s["iso"] not in REFS["iso"] or not o:
            errors.append(f"{w}: ISOの節がない {s['iso']}")
            continue
        group = next(g[1] for g in GROUPS if k in g[3])
        h = f'<p class="crumb"><a href="../services.html">サービス事典</a>／{esc(group)}</p><h1 class="svtitle"><code>0x{k}</code> {esc(s["ja"])}{" <i title=よく使う>★</i>" if s.get("star") else ""}<small lang="en">{s["name"]}</small></h1><p class="lead">{fmt(s["one"], b, w)}</p><p>{fmt(s["why"], b, w)}</p>'
        h += f'<section><h2>やり取りの例</h2><div class="talk">{msg("テスター", s["req"])}{msg("ECU", s["res"], s.get("res_note", ""))}'
        for cap, rq, rs in s.get("more", []):
            h += f'<p class="cap">{esc(cap)}</p>' + (msg("テスター", rq) if rq else "") + (msg("ECU", rs) if rs else "")
        h += '</div><p class="hint">値は説明用の例です。</p></section>'
        if s["subs"]:
            r = "".join(f"<tr><th scope='row'><code>{esc(a)}</code></th><td>{esc(j)}<small lang='en'>{esc(n)}</small></td></tr>" for a, n, j in s["subs"])
            h += f'<section><h2>{esc(s.get("subs_label", "主なサブ機能"))}</h2><table>{r}</table></section>'
        nr = "".join(f'<li><a href="../common.html#nrc{n}"><code>0x{n}</code> {esc(NRCS[n][1])}</a></li>' for n in s["nrc"])
        d = {"○": "使える", "△": "内容による", "×": "使えない", "—": "包む中身による"}[s["default"]]
        h += f'<section><h2>断られるときの理由</h2><ul class="chips">{nr}</ul><p>通常セッションでは、一般に<b>{d}</b>。 {fmt("[[iso:9.2.1]]", b, w)}</p></section>'
        h += f'<section><h2>つまずきやすい点</h2>{ul(s["trap"], b, w)}</section>'
        h += f'<section><h2>ECU側ではどう動くか</h2>{ul(s["ecu"], b, w)}</section>'
        rows = f'<tr><th scope="row">ISO 14229-1:2026</th><td><a href="../iso14229-1.html#c{s["iso"]}">{s["iso"]}</a></td><td>p.{REFS["iso"][s["iso"]]}</td></tr><tr><th scope="row">ISO 14229-1:2020</th><td>{o}</td><td>p.{REFS["iso2020"][o]}</td></tr>'
        if s["dcm"]:
            rows += f'<tr><th scope="row">AUTOSAR Dcm R26-11</th><td>{fmt("[[dcm:" + s["dcm"] + "]]", b, w)}</td><td>p.{REFS["dcm"][s["dcm"]]}</td></tr>'
        h += f'<section><h2>規格のどこにあるか</h2><table>{rows}</table></section>'
        prev = f'<a href="{seq[i-1]}.html">← 0x{seq[i-1]} {esc(SERVICES[seq[i-1]]["ja"])}</a>' if i else "<span></span>"
        nxt = f'<a href="{seq[i+1]}.html">0x{seq[i+1]} {esc(SERVICES[seq[i+1]]["ja"])} →</a>' if i + 1 < len(seq) else ""
        page(f"s/{k}", f"0x{k} {s['ja']}", h + f'<nav class="pager" aria-label="前後のサービス">{prev}{nxt}</nav>', b, "services", s["one"])


def build_iso():
    b = f"""<h1>ISO 14229-1 の案内</h1><p class="lead">UDSの中心になる規格。約430ページあるが、最初に読むのは7章と8章だけでよい。</p>
<div class="notice">章番号とページは、公開されている2026年版（第4版）と2020年版（第3版）の目次で確認しました。本文は有料のため、説明は一般的な知識にもとづく要約です。</div>
<section><h2>2020年版を使っている人へ</h2>
<p>2020年版の6章「文書の概要」がなくなり、<b>7章以降の番号が1つずつ小さく</b>なりました。たとえば0x27は、2020年版の10.4が2026年版の9.4です。下の表には両方を載せています。</p>
<p>2026年版の前書きが挙げる主な変更は、0x86（ResponseOnEvent）の訂正です。2022年の追補も取り込まれました。会社の仕様書が2020年版を指しているなら、2020年版を読んで問題ありません。</p></section>
<section><h2>章ごとの案内</h2>{MARKS_LEGEND}"""
    for n, m, t, d, subs in ISO_CH:
        o = old(n)
        for x in [n] + [s[0] for s in subs]:
            if x not in REFS["iso"]:
                errors.append(f"ISO案内: 節がない {x}")
        num = "" if n[0].isalpha() else f'<span class="num">{n}</span> '
        os_ = f"p.{REFS['iso'][n]}" + (f"　2020年版：{iso_label(o)} p.{REFS['iso2020'][o]}" if o else "")
        rows = "".join(f'<tr id="c{x}"><th scope="row">{x}</th><td>{fmt(dd, "", "iso/" + x)}</td><td>{mark(mm)}</td><td class="pg">p.{REFS["iso"][x]}<small>{("旧" + old(x)) if old(x) else ""}</small></td></tr>' for x, mm, dd in subs)
        b += f'<div class="ch" id="c{n}"><h3>{num}{esc(t)} {mark(m)}</h3><p class="pg">{os_}</p>{"<p>" + esc(d) + "</p>" if d else ""}{"<table class=sub>" + rows + "</table>" if rows else ""}</div>'
    page("iso14229-1", "ISO 14229-1 の案内", b + "</section>", active="docs")


def build_vj():
    b = f"""<h1>「はじめての診断」の案内</h1><p class="lead">ベクター・ジャパンの入門書。40ページで、考え方からメッセージの実例までを日本語で説明している。最初の1冊に向く。</p>
<p><a class="button" href="https://www.vector.com/jp/ja/know-how/vj-beginners/diag-jp/" target="_blank" rel="noopener">公式ページで入手する</a></p>
<div class="notice">この案内は、ページ番号と独自の要約だけを載せています。本文と図は転載していません。</div>
<section><h2>この資料で分かること、分からないこと</h2>
<table><tr><th scope="row">分かる</th><td>要求と応答の仕組み、宛て先、時間、DTC、主なサービスの実例</td></tr><tr><th scope="row">概要だけ</th><td>リプロ、DoIP、セキュリティ</td></tr><tr><th scope="row">出てこない</th><td>0x29（証明書による認証）、CDDの読み方</td></tr></table></section>
<section><h2>章ごとの案内</h2>{MARKS_LEGEND}"""
    seen = set()
    for n, p, m, t, d, items in VJ_CH:
        rows = ""
        a = "" if p in seen else f' id="p{p}"'
        seen.add(p)
        for ip, it, dd, link in items:
            i_ = "" if ip in seen else f' id="p{ip}"'
            seen.add(ip)
            rows += f'<tr{i_}><th scope="row">{esc(it)}</th><td>{esc(dd)} {fmt(link, "", "vj/" + it)}</td><td class="pg">p.{ip}</td></tr>'
        b += f'<div class="ch"{a}><h3><span class="num">{n}</span> {esc(t)} {mark(m)}</h3><p class="pg">p.{p}〜</p><p>{esc(d)}</p>{"<table class=sub>" + rows + "</table>" if rows else ""}</div>'
    page("hajimete", "「はじめての診断」の案内", b + "</section>", active="docs")


def check_links():
    pages = {p.relative_to(DOCS).as_posix(): p.read_text() for p in DOCS.rglob("*.html")}
    ids = {k: re.findall(r'\bid="([^"]+)"', v) for k, v in pages.items()}
    for k, v in ids.items():
        dup = {x for x in v if v.count(x) > 1}
        if dup:
            errors.append(f"{k}: idが重複 {dup}")
    for k, v in pages.items():
        for h in re.findall(r'href="([^"]+)"', v):
            if h.startswith("http"):
                continue
            t, _, a = h.partition("#")
            tgt = k if not t else (Path(k).parent / t).as_posix().replace("s/../", "")
            if tgt.endswith(".css"):
                continue
            if tgt not in pages or a and a not in ids[tgt]:
                errors.append(f"{k}: リンク切れ {h}")
        if "[[" in v:
            errors.append(f"{k}: 未処理の参照が残っている")
    return len(pages)


if __name__ == "__main__":
    for f in (build_index, build_where, build_docs, build_common, build_services, build_iso, build_vj):
        f()
    n = check_links()
    if errors:
        print("\n".join(errors))
        sys.exit(f"{len(errors)}件の誤り")
    (DOCS / ".nojekyll").touch()
    print(f"OK: {n}ページ")
