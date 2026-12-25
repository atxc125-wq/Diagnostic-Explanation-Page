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
import flow as W  # noqa: E402
import j1939 as J  # noqa: E402
import vector as V  # noqa: E402

DOCS = ROOT / "docs"
REFS = json.loads((ROOT / "content/refs.json").read_text())
AUTOSAR = "https://www.autosar.org/fileadmin/standards/R26-11/CP/AUTOSAR_CP_%s.pdf#page=%d"
SITE = "ダイアグの歩き方"
UPDATED = "2026-12-25"
esc = html.escape
errors = []

MARK = {"R": ("読む", "r"), "H": ("必要なとき", "h"), "S": ("飛ばす", "s")}
NAV = [("index", "全体像"), ("where", "逆引き"), ("docs", "文書案内"), ("common", "共通ルール"), ("services", "サービス事典"), ("repro", "リプロ"), ("security", "セキュリティ"), ("cdd", "CDD"), ("vector", "製品の地図"), ("j1939", "J1939"), ("words", "用語集")]
ISO_ANCHORS = {c[0] for c in ISO_CH} | {s[0] for c in ISO_CH for s in c[4]}


def book_pages(chapters):
    return sorted({c[1] for c in chapters} | {i[0] for c in chapters for i in c[5]})


VJ_PAGES = book_pages(VJ_CH)
# 参照のキー: (表示名, 正式名, 案内ページ, 最後のページ番号, 案内にあるページ)
BOOKS = {b[0]: (n, f"{full}（{b[1]}）", pg, last, book_pages(b[4]))
         for bs, full, pg, names, lasts in ((V.CANDELA, "CANdelaStudio 設定のヒント", "candela", ("CANdela初級", "CANdela中上級"), (102, 39)),
                                            (V.INDIGO, "Indigo 設定のヒント", "indigo", ("Indigo初級", "Indigo中上級"), (103, 8)),
                                            (V.VFLASH, "vFlash 設定のヒント", "vflash", ("vFlash初級", "vFlash中上級"), (44, 11)),
                                            (V.CANOESEC, "CANoe/CANalyzer", "canoe", ("CANoeセキュリティ",), (64,)))
         for b, n, last in zip(bs, names, lasts)}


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
    if kind in ("dcm", "dem", "fota", "jdcm", "jtp", "jrm"):
        if arg not in REFS[kind]:
            return bad()
        f, label = {"dcm": ("SWS_DiagnosticCommunicationManager", "Dcm"), "dem": ("SWS_DiagnosticEventManager", "Dem"), "fota": ("EXP_FirmwareOverTheAir", "FOTA解説"),
                    "jdcm": ("SWS_SAEJ1939DiagnosticCommunicationManager", "J1939Dcm"), "jtp": ("SWS_SAEJ1939TransportLayer", "J1939Tp"), "jrm": ("SWS_SAEJ1939RequestManager", "J1939Rm")}[kind]
        p = REFS[kind][arg]
        return f'<a class="ref ref-ar" href="{AUTOSAR % (f, p)}" target="_blank" rel="noopener" title="AUTOSAR R26-11 原文PDFのp.{p}を開く">{label} {arg}</a>'
    if kind == "vj":
        p = int(arg)
        if not 5 <= p <= 38:
            return bad()
        near = max(q for q in VJ_PAGES if q <= p)
        return f'<a class="ref ref-vj" href="{base}hajimete.html#p{near}" title="ベクター「はじめての診断」p.{p}">はじめて p.{p}</a>'
    if kind in BOOKS:
        name, full, pg, last, pages = BOOKS[kind]
        p = int(arg)
        if not pages[0] <= p <= last:
            return bad()
        near = max(q for q in pages if q <= p)
        return f'<a class="ref ref-vj" href="{base}{pg}.html#{kind}-{near}" title="ベクター「{full}」p.{p}">{name} p.{p}</a>'
    if kind == "web":
        if arg not in V.WEB:
            return bad()
        name, url = V.WEB[arg]
        return f'<a class="ref ref-web" href="{url}" target="_blank" rel="noopener" title="公式サイトを開く">{esc(name)} 公式</a>'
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


FONT = "https://fonts.googleapis.com/css2?family=M+PLUS+Rounded+1c:wght@400;500;700;800&display=swap"


def page(name, title, hero, body, base="", active=None, desc="", bands=False):
    """hero は青い帯の中、body はその下。bands=True なら section ごとに背景を交互に変える。"""
    nav = "".join(f'<a href="{base}{k}.html"{" aria-current=page" if k == (active or name) else ""}>{v}</a>' for k, v in NAV)
    if bands:
        n = iter(range(99))
        body = re.sub(r"<section>(.*?)</section>", lambda m: f'<section class="band{" zone" if next(n) % 2 else ""}"><div class="wrap">{m[1]}</div></section>', body, flags=re.S)
    else:
        body = f'<div class="wrap page">{body}</div>'
    out = f"""<!DOCTYPE html>
<html lang="ja">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{esc(title)}{"" if title == SITE else " | " + SITE}</title>
<meta name="description" content="{esc(desc or title)}">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="{esc(FONT)}">
<link rel="stylesheet" href="{base}css/main.css">
</head>
<body data-base="{base}">
<a class="skip" href="#main">本文へ移動</a>
<header>
<div class="bar"><a class="brand" href="{base}index.html">{SITE}</a>
<form id="sform" role="search"><label class="vh" for="q">検索</label><input id="q" type="search" autocomplete="off" spellcheck="false" placeholder="サービス番号・NRC・知りたいこと"><div id="hits" hidden></div></form></div>
<nav id="nav" aria-label="ページ">{nav}</nav>
</header>
<main id="main" tabindex="-1">
<div class="hero"><div class="wrap">{hero}</div></div>
{body}
</main>
<footer><div class="wrap"><p>非公式の解説です。ISO、AUTOSAR、ASAM、ベクターの承認や後援は受けていません。日本語の説明は要約で、規格や資料の本文は載せていません。設計や適合の判断には、必ず原文と自動車メーカーの仕様書を使ってください。</p><p>更新：{UPDATED}</p></div></footer>
<script src="{base}js/search-data.js" defer></script>
<script src="{base}js/main.js" defer></script>
</body>
</html>
"""
    p = DOCS / f"{name}.html"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(out)


def build_search():
    """ヘッダーの検索で使う一覧。[題, 補足, リンク先]"""
    rows = [[f"0x{k} {s['ja']}", s["name"] + "　" + s["one"], f"s/{k}.html"] for k, s in SERVICES.items()]
    rows += [[f"NRC 0x{k} {j}", e, f"common.html#nrc{k}"] for k, (e, j, t) in NRCS.items()]
    rows += [[w[1], "逆引き・" + w[0] + ("　" + w[3] if w[3] else ""), f"where.html#w{i}"] for i, w in enumerate(WHERE)]
    rows += [[f"DTCの状態 ビット{b}：{j}", e, "common.html#dtc"] for b, e, j, n in DTC_BITS]
    rows += [[d[0], d[1], d[3] or "docs.html"] for g in DOC_GROUPS for d in g[1]]
    rows += [[f"ISO 14229-1 {iso_label(c[0])}" + ("" if c[0][0].isalpha() else "章") + f" {re.sub('^附属書. ', '', c[2])}", c[3], f"iso14229-1.html#c{c[0]}"] for c in ISO_CH]
    rows += [[f"CDD：{a}", re.sub(r"^同上。?", "サポートするインターフェイス　", p), "cdd.html#lookup"] for a, p, _ in V.CDD_WHERE]
    rows += [[f"CDDの言葉：{a}", m, "cdd.html#words"] for a, m, _, _ in V.CDD_WORDS]
    rows += [[p[0], f"{x[0]}　{p[1]}", f"vector.html#s{i}"] for i, x in enumerate(V.PRODUCTS, 1) for p in x[2] + x[3]]
    rows += [[f"リプロ：{t}", f"{n}　{q}", f"repro.html#{i}"] for i, n, _, st in W.REPRO for _, _, t, q, _, _ in st]
    rows += [[f"リプロが止まった：{a}", c, "repro.html#fail"] for a, c, _ in W.REPRO_FAIL]
    rows += [[t, d, f"security.html#{i}"] for i, t, d in SEC_PARTS] + [[t, d, f"repro.html#{i}"] for i, t, d in REPRO_PARTS]
    rows += [[t, d, f"j1939.html#{i}"] for i, t, d in J.PARTS] + [[f"{a} {c}", f"J1939　PGN 0x{b}（{int(b, 16)}）", "j1939.html#list"] for a, b, c, _, _ in J.DMS]
    rows += [[f"FMI {a} {b}", "J1939の故障の種類", "j1939.html#fmi"] for a, b, _ in J.FMI]
    rows += [[f"NRC 0x{n} {t}", "0x29の認証　" + d, "security.html#nrc29"] for n, t, d in NRC29]
    rows += [[f"用語：{a}", m, f"words.html#w{i}"] for i, (a, m, _) in enumerate(W.WORDS)]
    clean = [[re.sub(r"\[\[[^\]]*\]\]", "", x) for x in r] for r in rows]
    (DOCS / "js/search-data.js").write_text("window.SEARCH = " + json.dumps(clean, ensure_ascii=False, separators=(",", ":")) + ";\n")
    return [r[2] for r in rows]


def mark(m):
    return f'<span class="mark mark-{MARK[m][1]}">{MARK[m][0]}</span>'


MARKS_LEGEND = f'<p class="legend">{mark("R")} 最初に読む　{mark("H")} 必要になったら引く　{mark("S")} 飛ばしてよい</p>'


LAYER_LINK = {"CDD": "cdd.html", "ODX": "others.html#odx", "ISO 14229-1": "iso14229-1.html", "ISO 14229-2": "others.html#iso14229-2", "ISO 15765-2（CAN）": "others.html#iso15765-2",
              "ISO 13400-2（DoIP）": "others.html#iso13400-2", "UN R155": "security.html#law", "UN R156": "security.html#law", "ISO/SAE 21434": "others.html#iso21434", "ISO 24089": "others.html#iso21434"}


def build_index():
    layers = [
        ("テスター", "要求を送る側", "どんな要求を送れるかを書いたデータ。", [("CDD", ""), ("ODX", "")]),
        ("言葉", "要求と応答の形", "UDSの決まり。応答の待ち時間だけは14229-2に分かれている。", [("ISO 14229-1", "hit"), ("ISO 14229-2", "")]),
        ("運び方", "通信路ごとの送り方", "CANでは長いメッセージを分割する。Ethernetで使う方法はDoIPという。", [("ISO 15765-2（CAN）", ""), ("ISO 13400-2（DoIP）", "")]),
        ("ECUの受付", "確認し、実行し、応答する", "要求を受けられる状態かを順に調べ、だめなら理由の番号を返す。", [("AUTOSAR Dcm", "")]),
        ("ECUの記録係", "故障を残す", "検査の結果から故障を判定し、DTCとして記録する。", [("AUTOSAR Dem", "")]),
        ("守り", "だれに許すか", "法規と、開発の進め方の規格。", [("UN R155", ""), ("UN R156", ""), ("ISO/SAE 21434", ""), ("ISO 24089", "")]),
    ]
    arch = "".join(f'<div class="layer"><h3>{esc(n)}<small>{esc(d)}</small></h3><div class="cell">' + "".join(f'<a class="chip {c}" href="{LAYER_LINK.get(x, "docs.html")}">{esc(x)}</a>' for x, c in cs) + f"<small>{esc(w)}</small></div></div>" for n, d, w, cs in layers)
    hero = f"""<h1>ダイアグの文書は役割で分かれている。まず、地図を見る</h1>
<p>車の診断通信（ダイアグ）は、テスターとECUの会話です。どの文書が会話のどこを決めているかを、日本語で案内します。中心は、オレンジの1冊です。</p>
<div class="arch">{arch}</div>"""
    body = f"""
<section><h2>ダイアグは、質問と返事</h2>
<p>テスターがECUに要求を送り、ECUが応答を返す。基本はこれだけです。たとえば車台番号を聞くと、こうなります。</p>
<div class="talk">{msg("テスター", SERVICES["22"]["req"])}{msg("ECU", SERVICES["22"]["res"])}</div>
<p>この言葉づかいを決めた規格が<strong>UDS（ISO 14229-1）</strong>です。できない要求には、理由の番号を付けて断ります。</p>
<div class="talk">{msg("ECU", [("7F", "できません", "sid"), ("22", "この要求は", "id"), ("33", "ロック中だから", "nrc")])}</div>
</section>

<section><h2>読む順番</h2>
<ol class="steps">
<li><b><a href="common.html">共通ルール</a></b><span>メッセージの形、否定応答、時間、宛て先、DTCの状態。どのサービスにも効く。</span></li>
<li><b><a href="hajimete.html">はじめての診断</a></b><span>2章、4章、5章を読む。日本語で全体がつかめる。</span></li>
<li><b><a href="services.html">サービス事典</a>の★印</b><span>よく使う{sum(1 for s in SERVICES.values() if s.get("star"))}個から。残りは必要になってからでよい。</span></li>
<li><b><a href="cdd.html">CDDの読み解き方</a></b><span>自分のECUが何に対応しているかは、規格ではなくCDDに書いてある。</span></li>
<li><b><a href="repro.html">リプロの手順</a></b><span>ここまでのサービスが、1つの流れの中でどう使われるかが分かる。</span></li>
<li><b><a href="security.html">診断のセキュリティ</a></b><span>0x27と0x29の違い、書き込むソフトの守り方。</span></li>
<li><b><a href="iso14229-1.html">ISO 14229-1の案内</a></b><span>7章と8章を先に読み、あとは使うサービスの節だけ引く。</span></li>
</ol>
</section>

<section><h2>困ったとき</h2>
<ul class="cards">
<li><a href="common.html#nrc"><b>7Fが返ってきた</b><span>NRC一覧から、まず疑うことを探す</span></a></li>
<li><a href="where.html"><b>どこに書いてあるか分からない</b><span>知りたいことから、文書と章を逆引き</span></a></li>
<li><a href="repro.html#fail"><b>書き換えが途中で止まった</b><span>止まった所とNRCから、原因を探す</span></a></li>
<li><a href="security.html#s27"><b>ロックや認証が通らない</b><span>0x27と0x29の流れと、断られる理由</span></a></li>
<li><a href="j1939.html"><b>DM1やSPNが出てきた</b><span>トラックやバスの、J1939の診断</span></a></li>
<li><a href="words.html"><b>略語や用語が分からない</b><span>よく出る言葉を1行で説明</span></a></li>
<li><a href="cdd.html"><b>CDDを渡された</b><span>どこから見て、どう読むか</span></a></li>
<li><a href="vector.html"><b>どのツールを使うか迷う</b><span>やりたいことから、ベクターと他社の製品を選ぶ</span></a></li>
<li><a href="docs.html"><b>文書の種類を知りたい</b><span>無料か有料か、何の本かの一覧</span></a></li>
</ul></section>

<section><h2>このサイトの情報の確かさ</h2>
<p>文の後ろの印は、その章や節で確認できることを示します。</p>
<table><thead><tr><th>印</th><th>何を確認したか</th></tr></thead>
<tr><td><span class="ref ref-ar">Dcm</span> <span class="ref ref-ar">Dem</span> <span class="ref ref-ar">FOTA解説</span> <span class="ref ref-ar">J1939Dcm</span>など</td><td>AUTOSAR R26-11の原文を読んで書いた。押すと公式PDFの該当ページが開く。</td></tr>
<tr><td><span class="ref ref-vj">はじめて</span> <span class="ref ref-vj">CANdela</span> <span class="ref ref-vj">Indigo</span> <span class="ref ref-vj">vFlash</span> <span class="ref ref-vj">CANoe</span></td><td>ベクター・ジャパンの資料を読んで書いた。</td></tr>
<tr><td><span class="ref ref-web">公式</span></td><td>製品の公開情報を検索して、役割だけを確かめた。</td></tr>
<tr><td><span class="ref ref-iso">ISO</span></td><td>ISO 14229-1の<strong>公開されている目次で場所だけ</strong>確認した。本文は未確認。</td></tr>
<tr><td>印なし</td><td>UDSやJ1939の一般的な知識。メッセージ例とNRCの一覧も、特に印がなければこれにあたる。</td></tr></table></section>
"""
    page("index", SITE, hero, body, bands=True, desc="UDSを中心とした車載診断通信の日本語ガイド")


def build_where():
    cats = list(dict.fromkeys(w[0] for w in WHERE))
    hero = f'<h1>知りたいことから、文書と節を引く</h1><p>よくある疑問を{len(WHERE)}件選びました。</p>'
    body = '<p><label class="filter">絞り込み <input type="search" data-filter=".row" placeholder="例：0x78、セッション、DTC"></label></p><p class="count" data-count aria-live="polite"></p>'
    body += '<p class="jump">' + "".join(f'<a href="#{c}">{c}</a>' for c in cats) + "</p>"
    for c in cats:
        rows = "".join(f'<tr class="row" id="w{i}"><th scope="row">{esc(q)}</th><td>{fmt(a, "", "where/" + q)}</td><td class="sub">{esc(n)}</td></tr>' for i, (cc, q, a, n) in enumerate(WHERE) if cc == c)
        body += f'<section data-group><h2 id="{c}">{c}</h2><table class="where"><thead><tr><th>知りたいこと</th><th>見る場所</th><th>補足</th></tr></thead>{rows}</table></section>'
    page("where", "逆引き", hero, body, desc="知りたいことから規格の章を探す")


def build_docs():
    hero = '<h1>文書案内</h1><p>ダイアグに関係する文書の一覧です。題名がリンクになっているものには、章ごとの案内があります。</p>'
    body = ''
    for g, ds in DOC_GROUPS:
        body += f"<section><h2>{esc(g)}</h2><ul class='doclist'>"
        for name, d, price, inner, url in ds:
            t = f'<a href="{inner}">{esc(name)}</a>' if inner else esc(name)
            u = f' <a class="ext" href="{url}" target="_blank" rel="noopener">{"日本語訳" if "github.io" in url else "公式"}を開く</a>' if url else ""
            body += f'<li><b>{t}</b><span class="price">{price}</span><p>{esc(d)}{u}</p></li>'
        body += "</ul></section>"
    body += '<section><h2>AUTOSAR全体を知りたいとき</h2><p>DcmやDemの章ごとの案内は、別サイトの<a href="https://atxc125-wq.github.io/AUTOSAR-Explanatory-Page/" target="_blank" rel="noopener">AUTOSAR規格の歩き方</a>にあります。</p></section>'
    page("docs", "文書案内", hero, body)


def build_common():
    w = "common"
    nrc = "".join(f'<tr class="row" id="nrc{k}"><th scope="row"><code>0x{k}</code></th><td><b>{esc(j)}</b><small lang="en">{esc(e)}</small></td><td>{fmt(t, "", w)}</td></tr>' for k, (e, j, t) in NRCS.items())
    dtc = "".join(f"<tr><th scope='row'>{b}</th><td><b>{esc(j)}</b><small lang='en'>{e}</small></td><td>{esc(n)}</td></tr>" for b, e, j, n in DTC_BITS)
    order = [("メーカー独自の確認", "設定したNRC、または応答なし", None), ("サービスIDに対応しているか", "0x11", "7.3.4.1"), ("認証が必要か", "0x34", "7.3.4.3.1"), ("今のセッションで使えるか", "0x7F／0x7E", "7.3.4.3.2"), ("ロックが外れているか", "0x33", "7.3.4.3.3"), ("サプライヤー独自の確認", "設定したNRC、または応答なし", None), ("実行条件を満たすか", "設定したNRC", "7.3.4.3.4")]
    od = "".join(f"<li><b>{a}</b><span>だめなら {b} {fmt(f'[[dcm:{r}]]', '', w) if r else ''}</span></li>" for a, b, r in order)
    F = lambda t: fmt(t, "", w)
    hero = '<h1>UDSの共通ルール</h1><p>どのサービスにも当てはまる決まりです。先にここを読むと、サービス事典が楽になります。</p>'
    body = f"""<p class="jump"><a href="#message">メッセージの形</a><a href="#sprmib">応答の抑制</a><a href="#nrc">NRC一覧</a><a href="#order">確認の順番</a><a href="#timing">時間</a><a href="#session">セッション</a><a href="#address">宛て先</a><a href="#tp">分割</a><a href="#dtc">DTCの状態</a></p>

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
<tr><th scope="row">送り先</th><td>1台のECU</td><td>複数のECUへ一斉に</td></tr><tr><th scope="row">使う場面</th><td>ほとんどの診断</td><td>0x3E、0x28、0x85、0x14など</td></tr><tr><th scope="row">応答</th><td>原則として返る</td><td>返らないことがある</td></tr></table></div>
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
    page("common", "UDSの共通ルール", hero, body)


FLOW_LINK = {k: "[[p:repro#prog|リプロの手順]]" for k in ("31", "34", "36", "37")} | {k: "[[p:repro#prep|リプロの手順]]" for k in ("28", "85")} | {
    "27": "[[p:security#s27|0x27の流れ]]", "29": "[[p:security#s29|0x29の流れ]]", "84": "[[p:security#layers|守りの全体像]]", "10": "[[p:repro#boot|ブートローダへの移り方]]"}


def build_services():
    hero = '<h1>UDSサービス事典</h1><p>全26サービスです。★は最初に覚えたいもの。</p>'
    body = '<p><label class="filter">絞り込み <input type="search" data-filter=".sv" placeholder="例：22、書く、Security"></label></p><p class="count" data-count aria-live="polite"></p>'
    seq = [k for g in GROUPS for k in g[3]]
    assert sorted(seq) == sorted(SERVICES), "GROUPSとSERVICESが一致しない"
    for gid, g, d, ks in GROUPS:
        items = "".join(f'<li class="sv"><a href="s/{k}.html"><code>0x{k}</code><span><b>{esc(SERVICES[k]["ja"])}{" <i>★</i>" if SERVICES[k].get("star") else ""}</b><small lang="en">{SERVICES[k]["name"]}</small></span></a></li>' for k in ks)
        body += f'<section data-group id="{gid}"><h2>{esc(g)}</h2><p>{esc(d)}</p><ul class="svlist">{items}</ul></section>'
    page("services", "UDSサービス事典", hero, body)
    for i, k in enumerate(seq):
        s, b, w = SERVICES[k], "../", "0x" + k
        assert int(k, 16) + 0x40 == int(s["res"][0][0], 16) if s["res"] else True, w
        o = old(s["iso"])
        if s["iso"] not in REFS["iso"] or not o:
            errors.append(f"{w}: ISOの節がない {s['iso']}")
            continue
        group = next(g[1] for g in GROUPS if k in g[3])
        hero = f'<p class="crumb"><a href="../services.html">サービス事典</a>／{esc(group)}</p><h1 class="svtitle"><code>0x{k}</code> {esc(s["ja"])}{" <i title=よく使う>★</i>" if s.get("star") else ""}<small lang="en">{s["name"]}</small></h1><p class="one">{fmt(s["one"], b, w)}</p><p>{fmt(s["why"], b, w)}</p>'
        h = f'<section><h2>やり取りの例</h2><div class="talk">{msg("テスター", s["req"])}{msg("ECU", s["res"], s.get("res_note", ""))}'
        for cap, rq, rs in s.get("more", []):
            h += f'<p class="cap">{esc(cap)}</p>' + (msg("テスター", rq) if rq else "") + (msg("ECU", rs) if rs else "")
        h += '</div><p class="hint">値は説明用の例です。</p>' + (f'<p>前後の流れ：{fmt(FLOW_LINK[k], b, w)}</p>' if k in FLOW_LINK else "") + "</section>"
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
        page(f"s/{k}", f"0x{k} {s['ja']}", hero, h + f'<nav class="pager" aria-label="前後のサービス">{prev}{nxt}</nav>', b, "services", s["one"])


def build_iso():
    hero = '<p class="crumb"><a href="docs.html">文書案内</a></p><h1>ISO 14229-1 の案内</h1><p>UDSの中心になる規格。約430ページあるが、最初に読むのは7章と8章だけでよい。</p>'
    b = f"""<div class="notice">章番号とページは、公開されている2026年版（第4版）と2020年版（第3版）の目次で確認しました。本文は有料のため、説明は一般的な知識にもとづく要約です。</div>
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
    page("iso14229-1", "ISO 14229-1 の案内", hero, b + "</section>", active="docs")


def chapters(chs, prefix, where):
    """章ごとの案内。prefix+ページ番号 がリンク先になる。"""
    out, seen = "", set()

    def anchor(p):
        if p in seen:
            return ""
        seen.add(p)
        return f' id="{prefix}{p}"'
    for n, p, m, t, d, items in chs:
        a = anchor(p)
        rows = "".join(f'<tr{anchor(ip)}><th scope="row">{esc(it)}</th><td>{fmt(dd, "", where)} {fmt(link, "", where + "/" + it)}</td><td class="pg">p.{ip}</td></tr>' for ip, it, dd, link in items)
        out += f'<div class="ch"{a}><h3><span class="num">{n}</span> {esc(t)} {mark(m)}</h3><p class="pg">p.{p}〜</p>{"<p>" + esc(d) + "</p>" if d else ""}{"<table class=sub>" + rows + "</table>" if rows else ""}</div>'
    return out


def table(heads, rows, where, cls=""):
    """1列目を見出しにした表。各セルで参照が使える。"""
    h = "".join(f"<th>{x}</th>" for x in heads)
    body = "".join("<tr>" + "".join(f'<th scope="row">{fmt(c, "", where)}</th>' if i == 0 else f'<td data-l="{heads[i]}">{fmt(c, "", where)}</td>' for i, c in enumerate(r)) + "</tr>" for r in rows)
    return f'<table class="stack {cls}"><thead><tr>{h}</tr></thead>{body}</table>'


def build_cdd():
    w = "cdd"
    F = lambda t: fmt(t, "", w)
    steps = "".join(f"<li><b>{esc(a)}</b><span>{esc(d)} {F(r_)}</span></li>" for a, d, r_ in V.CDD_STEPS)
    hero = """<h1>CDDの読み解き方</h1><p>CDDは、ECU 1台の診断仕様を書いたファイルです。規格のUDSが「言葉の文法」なら、CDDは「このECUに何を聞けるか」の一覧にあたります。</p>"""
    body = f"""<div class="notice"><b>2つのCDDに注意</b><p>AUTOSARにも「CDD」という言葉がありますが、別物です。AUTOSARのCDDはComplex Driver（標準の層に収まらないドライバー）のこと。このページで扱うのは、ベクターのCANdelaStudioで作る診断仕様のファイル（拡張子 .cdd）です。</p></div>
<p class="jump"><a href="#order">読む順番</a><a href="#nest">入れ子の形</a><a href="#data">1つのデータの読み方</a><a href="#state">状態の表</a><a href="#lookup">どこを見るか</a><a href="#types">データタイプ</a><a href="#words">主な言葉</a><a href="#formats">形式の違い</a><a href="#traps">つまずきやすい点</a></p>
<section id="order"><h2>読む順番</h2>
<p>CANdelaStudioで開くと、左にツリーが出ます。上から順ではなく、次の順に見ると早くつかめます。 {F("[[cs:10]]")}</p><ol class="steps">{steps}</ol></section>

<section id="nest"><h2>入れ子の形をつかむ</h2>
<p>CDDの中身は、5段の入れ子になっています。どの項目を開いても、この形は同じです。</p>
<ol class="nest"><li><b>バリアント</b><span>例：Base Variant（共通部分）</span><ol><li><b>クラス</b><span>例：DIDのまとまり</span><ol><li><b>インスタンス</b><span>例：DID 0x2101「車輪速」</span><ol><li><b>サービス</b><span>例：0x22で読む</span><ol><li><b>データオブジェクト</b><span>例：左前輪の速度。直し方はデータタイプが決める</span></li></ol></li></ol></li></ol></li></ol></li></ol>
<p>クラスは用途のまとまり、インスタンスはその1つ1つです。UDSの「0x22 ＋ DID」は、CDDでは「インスタンスの中のサービス」として出てきます。 {F("[[cs:94]]")}</p></section>

<section id="data"><h2>1つのデータを最後まで読む</h2>
<p>ECUが次のように答えたとします。後ろの2バイトの意味は、規格を見ても分かりません。CDDの出番です。</p>
<div class="talk">{msg("テスター", [("22", "サービスID", "sid"), ("21 01", "DID：車輪速", "id")])}{msg("ECU", [("62", "22＋40", "sid"), ("21 01", "復唱", "id"), ("13 88", "これは何km/h？", "data")])}</div>
<ol class="steps"><li><b>DIDを探す</b><span>DID一覧で0x2101を開く。</span></li><li><b>並びを見る</b><span>テレグラムテーブルに「左前輪の速度、2バイト」とある。 {F("[[cs:13]]")}</span></li><li><b>データタイプを見る</b><span>「線形、符号なし、×1／100、単位km/h」とある。 {F("[[cs:69]]")}</span></li><li><b>計算する</b><span>0x1388は5000。5000 ÷ 100 ＝ <b>50.00 km/h</b></span></li></ol>
<p>バイトの順番と、符号のあり・なしも、同じ画面で決まります。値がおかしいときは、まずこの2つを確かめます。</p><p class="hint">DIDと値は、説明用に作った例です。</p></section>

<section id="state"><h2>状態の表の読み方</h2>
<p>「どのセッションやロックで使えるか」は、ツリーの「ステータス → 依存関係」に、1枚の表で出ます。NRC 0x7Fや0x33が返ってきたら、まずここを見ます。 {F("[[cs:42]]")}</p>
<div class="scroll"><table class="grid"><thead><tr><th>サービス</th><th>Default</th><th>Programming</th><th>Extended</th></tr></thead>
<tr><th scope="row">車輪速の読み出し</th><td>yes</td><td class="no">no</td><td>yes</td></tr>
<tr><th scope="row">調整値の書き込み</th><td class="no">no</td><td class="no">no</td><td>yes</td></tr>
<tr><th scope="row">Extendedへ切り替え</th><td class="go">Extended</td><td class="no">no</td><td class="go">Extended</td></tr></table></div>
<ul><li><b>yes</b>：その状態で使える。</li><li><b>no</b>：使えない。どのNRCで断るかは、ステートグループで決めてある。 {F("[[cs:40]]")}</li><li><b>状態の名前</b>：使えて、しかも実行するとその状態に移る。</li></ul>
<p>表はグループごとに分かれています。セッションの表で「yes」でも、ロック（SecurityAccess）の表で「no」なら使えません。<b>両方を見る</b>のがコツです。</p><p class="hint">表の中身は、説明用に作った例です。</p></section>

<section id="lookup"><h2>どこを見るか</h2>{table(("知りたいこと", "CDDの場所", "資料"), V.CDD_WHERE, w, "wide1")}</section>
<section id="types"><h2>データタイプの種類</h2><p>生の値を、人が読める値に直す方法です。 {F("[[cs:65]]")}</p>{table(("種類", "直し方", "使いみちの例", "資料"), V.CDD_TYPES, w)}<p>「無効値」を決めておくと、その値は換算せず、「センサー異常」などの言葉で表示できます。 {F("[[cs:81]]")}</p></section>
<section id="words"><h2>主な言葉</h2>{table(("CDDの言葉", "意味", "UDSでは", "資料"), V.CDD_WORDS, w)}</section>
<section id="formats"><h2>形式の違い</h2>{table(("形式", "だれの形式か", "使う場面", "資料"), V.CDD_FORMATS, w)}
<p>1つのCDDから、テスター用（CDDやODX）とECU用（DEXT）の両方を作れます。元が同じなので、テスターとECUの食い違いを減らせます。</p></section>
<section id="traps"><h2>つまずきやすい点</h2>{ul(V.CDD_TRAPS, "", w)}</section>
<section><h2>次に読むもの</h2><ul><li><a href="candela.html">CANdelaStudio 資料の案内</a>：実際に編集する人向け</li><li><a href="vector.html">製品の地図</a>：CDDを使う道具の全体像</li></ul></section>"""
    page("cdd", "CDDの読み解き方", hero, body, desc="ベクターのCDDファイルのどこに何が書いてあるか")


def build_vector():
    w = "vector"
    arch = ""
    for i, (n, d, vs, os_) in enumerate(V.PRODUCTS, 1):
        arch += f'<div class="layer"><h3>{i}　{esc(n)}<small>{esc(d)}</small></h3><div class="cell">' + "".join(f'<a class="chip" href="#s{i}">{esc(v[0])}</a>' for v in vs) + "</div></div>"
    hero = f"""<h1>製品は、作業の段階で並べると分かる</h1><p>ベクターの診断製品を、仕事の流れの順に並べました。多くの製品がCDDを受け渡しの軸にしています。</p><div class="arch">{arch}</div>"""
    body = f'<section id="pick"><h2>目的から選ぶ</h2>{table(("やりたいこと", "使うもの", "補足"), V.PRODUCT_PICK, w, "wide1")}</section>'
    for i, (n, d, vs, os_) in enumerate(V.PRODUCTS, 1):
        li = lambda xs: "<ul class='plist'>" + "".join(f"<li><b>{esc(a)}</b><p>{esc(t)} {fmt(r_, '', w)}</p></li>" for a, t, r_ in xs) + "</ul>"
        body += f'<section id="s{i}"><h2>{i}　{esc(n)}</h2><p>{esc(d)}。</p><div class="two"><div><h3>ベクター</h3>{li(vs)}</div><div><h3>他社なら</h3>{li(os_)}</div></div></section>'
    body += f"""<section><h2>CDDがつなぐもの</h2><ol class="steps"><li><b>CANdelaStudioでCDDを作る</b><span>自動車メーカーのひな形（CDDT）から始める。 {fmt("[[cs:15]]", "", w)}</span></li><li><b>DEXTに書き出し、ECUに組み込む</b><span>DaVinci ConfiguratorがDcmとDemの設定に使う。 {fmt("[[cs:49]] [[web:dext]]", "", w)}</span></li><li><b>同じCDDをテスターに読ませる</b><span>Indigo、CANoe、CANoe.DiVaが使う。 {fmt("[[ig:14]] [[web:canoe]] [[web:diva]]", "", w)}</span></li></ol>
<p>他社の製品と組み合わせるときは、CDDではなくODXで渡すのが基本です。</p></section>
<section><h2>工場や整備の現場では</h2><p>ここに並べたのは開発で使う道具です。工場や整備工場には、別の製品があります。たとえばSoftingのTDXや、DSAのPRODISシリーズです。 {fmt("[[web:softing]] [[web:dsa]]", "", w)}</p></section>
<div class="notice"><b>情報の確かさ</b><p>CANdelaStudio、Indigo、vFlashと、CANoeの0x27・0x29の部分は、手引きを読んで書きました。それ以外の製品は、2026年12月に各社の公開情報を検索して、役割だけを確かめたものです。機能や対応する版は変わるので、選ぶ前に公式サイトで確認してください。「他社なら」は役割が近い製品で、同じことができるという意味ではありません。</p></div>"""
    page("vector", "製品の地図", hero, body, desc="ベクターの診断製品と他社の近い製品")


def build_books():
    for key, title, books, lead, url in (
        ("candela", "CANdelaStudio 設定のヒント", V.CANDELA, "CDDを作る道具、CANdelaStudioの手引き。CDDを読むだけなら、初級編の2章と4.1.9節だけでよい。", V.WEB["cs"][1]),
        ("indigo", "Indigo 設定のヒント", V.INDIGO, "診断テスターIndigoの手引き。ECUに要求を送って、応答や故障を見る人のためのもの。", "https://www.vector.com/int/en/products/application-areas/diagnostics/"),
        ("vflash", "vFlash 設定のヒント", V.VFLASH, "ECUのソフトを書き換える道具、vFlashの手引き。流れそのものは「リプロの手順」のページで先に見ておくと読みやすい。", V.WEB["vflash"][1]),
        ("canoe", "CANoe/CANalyzer 診断機能 セキュリティ関連設定", V.CANOESEC, "CANoeとCANalyzerで、0x27のロック解除と0x29の認証を行うための手引き。", "https://www.vector.com/en/industries/automotive/application-areas/diagnostics/"),
    ):
        hero = f'<p class="crumb"><a href="docs.html">文書案内</a></p><h1>「{esc(title)}」の案内</h1><p>{esc(lead)}</p><p><a class="btn" href="{url}" target="_blank" rel="noopener">製品の公式ページ</a></p>'
        b = '<div class="notice">ベクター・ジャパンがユーザー向けに配っている資料です。入手には、ログインや担当営業への確認が必要です。この案内は、ページ番号と独自の要約だけを載せています。本文と図は転載していません。</div>' + MARKS_LEGEND.replace('class="legend"', 'class="legend" style="margin-top:20px"')
        for k, vol, ver, one, chs in books:
            b += f'<section id="{k}"><h2>{esc(vol)}</h2><p>{esc(one)}</p><p class="hint">{esc(ver)}</p>{chapters(chs, k + "-", key)}</section>'
        page(key, f"「{title}」の案内", hero, b, active="docs")


def build_vj():
    hero = '<p class="crumb"><a href="docs.html">文書案内</a></p><h1>「はじめての診断」の案内</h1><p>ベクター・ジャパンの入門書。40ページで、考え方からメッセージの実例までを日本語で説明している。最初の1冊に向く。</p><p><a class="btn" href="https://www.vector.com/jp/ja/know-how/vj-beginners/diag-jp/" target="_blank" rel="noopener">公式ページで入手する</a></p>'
    b = f"""<div class="notice">この案内は、ページ番号と独自の要約だけを載せています。本文と図は転載していません。</div>
<section><h2>この資料で分かること、分からないこと</h2>
<table><tr><th scope="row">分かる</th><td>要求と応答の仕組み、宛て先、時間、DTC、主なサービスの実例</td></tr><tr><th scope="row">概要だけ</th><td><a href="repro.html">リプロ</a>、DoIP、<a href="security.html">セキュリティ</a></td></tr><tr><th scope="row">出てこない</th><td><a href="security.html#s29">0x29（証明書による認証）</a>、<a href="cdd.html">CDDの読み方</a></td></tr></table></section>
<section><h2>章ごとの案内</h2>{MARKS_LEGEND}"""
    b += chapters(VJ_CH, "p", "vj")
    page("hajimete", "「はじめての診断」の案内", hero, b + "</section>", active="docs")


REPRO_PARTS = [("flow", "リプロの流れ", "準備、書き込み、後始末の3段階"), ("boot", "アプリとブートローダ", "移り方は4通り。どちらが応答を返すか"), ("files", "リプロで用意するもの", "本体、フラッシュドライバー、署名など"),
               ("time", "リプロの時間の見積もり", "CANの速さとSTminで決まる"), ("fail", "リプロが止まったとき", "止まった所とNRCから原因を探す"), ("ota", "無線の更新（OTA、FOTA）", "リプロとの違い")]
SEC_PARTS = [("layers", "診断の守りの全体像", "セッション、ロック解除、認証、暗号化、署名"), ("compare", "0x27と0x29の違い", "計算方法か、証明書か"), ("sign", "署名の検証", "チェックサム、ハッシュ、MAC、署名の違い"),
             ("law", "法規とのつながり", "R155、R156と診断"), ("dll", "鍵計算のDLLが動かないとき", "seed & key DLL　CANoe　vFlash")]
NRC29 = [("50", "期限が切れている", "まだ有効になっていない場合も含む。ECUの時刻も疑う"), ("51", "証明書の署名が不正", "改ざん、または別の発行元の証明書"), ("52", "信頼の鎖がつながらない", "途中の証明書をECUが持っていない。0x29 04で先に送る方法がある [[ca:61]]"),
         ("53", "証明書の種類が違う", "用途の合わない証明書"), ("54", "証明書の形式が違う", "ファイル形式の取り違え"), ("55", "証明書の中身が合わない", "役割や許可リストの大きさなど"),
         ("56", "使える範囲が違う", "証明書は正しいが、このECUには合わない"), ("57", "取り消された証明書", "失効している"), ("58", "秘密鍵の証明に失敗", "証明書と秘密鍵の組が違う。ハッシュの方式が違う"),
         ("59", "チャレンジを作れない", "ECUの乱数の問題")]


def seq(steps, start=1):
    """テスターとECUのやり取りの図。右の線の色が、ECUで動いているソフトを表す。"""
    out = ""
    for i, (mode, to, title, rq, rs, why) in enumerate(steps, start):
        back = "".join(f'<div class="arr back"><code>{esc(r)}</code></div>' for r in rs)
        out += f'<li class="on-{mode}"><div class="lane"><div class="arr go"><code>{esc(rq)}</code></div>{back}</div><div class="say"><h4><span>{i}</span>{esc(title)}</h4><small>{to}</small><p>{fmt(why, "", "seq/" + title)}</p></div></li>'
    return f'<div class="seq"><div class="heads" aria-hidden="true"><b>テスター</b><b>ECU</b></div><ol>{out}</ol></div>'


def build_repro():
    w = "repro"
    F = lambda t: fmt(t, "", w)
    n = [len(x[3]) for x in W.REPRO]
    over = "".join(f'<div class="layer"><h3>{i}　{esc(t)}<small>{"ブートローダが動く" if k == "prog" else "アプリが動く"}</small></h3><div class="cell">' + "".join(f'<a class="chip" href="#{k}">{esc(x[2].split("（")[0])}</a>' for x in st if "鍵を送る" not in x[2]) + "</div></div>" for i, (k, t, d, st) in enumerate(W.REPRO, 1))
    hero = f'<h1>リプロは、準備・書き込み・後始末の3段階</h1><p>ECUのソフトを、診断通信で書き換える手順です。細かい順番や番号は自動車メーカーごとに違いますが、骨組みは共通です。</p><div class="arch">{over}</div>'
    body = '<p class="jump"><a href="#flow">流れ</a><a href="#boot">アプリとブートローダ</a><a href="#files">用意するもの</a><a href="#time">時間の見積もり</a><a href="#fail">止まったとき</a><a href="#ota">無線の更新</a><a href="#read">もとの文書</a></p>'
    body += f"""<section id="flow"><h2>流れ</h2><p>左から右の矢印が要求、点線が応答です。ECU側の線の色は、そのとき動いているソフトを表します。</p>
<p class="legend"><span class="key key-app"></span>アプリ　<span class="key key-boot"></span>ブートローダ</p>
<p>作業中はずっと、全ECUに<code>3E 80</code>を送り続けます。やめると約5秒で通常セッションに戻り、止めた通信や故障の記録も元に戻ってしまいます。 {F("[[svc:3E]] [[dcm:7.4.2.9]] [[dcm:7.4.2.24]]")}</p>"""
    at = 1
    for i, (k, t, d, st) in enumerate(W.REPRO):
        body += f'<h3 class="phase" id="{k}">{i + 1}　{esc(t)}</h3><p>{esc(d)}</p>{seq(st, at)}'
        at += n[i]
    ways = "".join(f'<tr><th scope="row">{i}</th><td data-l="応答する側">{a}</td><td data-l="先に0x78">{b}</td><td><code>{d}</code></td><td><code>{c}</code></td></tr>' for i, (a, b, c, d) in enumerate(W.BOOT_WAYS, 1))
    body += f"""<p class="hint">一般的な順番をもとに作った例です。実際の順番、番号、値は、自動車メーカーのリプロ仕様書で確認してください。</p></section>

<section id="boot"><h2>アプリとブートローダ</h2>
<p>ECUには、ふだんの仕事をするアプリと、アプリを書き換えるためのブートローダの、2つのソフトが入っています。自分が動いている場所は消せないので、先にブートローダへ移ります。途中で失敗しても、ブートローダが残っていればやり直せます。</p>
<p><code>10 02</code>に「はい」と答えるのがどちらかで、作り方が変わります。AUTOSARのDcmは、4通りを挙げています。 {F("[[dcm:7.4.4.1]]")}</p>
<div class="scroll"><table><thead><tr><th></th><th>最後に応答する側</th><th>先に0x78を</th><th>DcmDspSessionForBoot</th><th>DcmSendRespPendOnRestart</th></tr></thead>{ways}</table></div>
<ul><li>再起動すると、アプリが覚えていたことは消えます。「書き換えの要求が来た」「応答がまだ」という印を、再起動しても消えない場所に残して渡します。 {F("[[dcm:7.4.4.1]]")}</li>
<li>印を保存できなければ移行はせず、NRC 0x22を返します。 {F("[[dcm:7.4.4.1]]")}</li>
<li>ブートローダ側の作りと、アプリ側の設定は、必ずそろえます。両方が応答する、またはどちらも応答しない、という不具合になりやすい所です。</li>
<li>書き込みが終わって起動したアプリは、「更新された」という印を見て、ほかの部品に知らせます。 {F("[[dcm:7.4.4.3]] [[dcm:7.4.4.4]]")}</li></ul></section>

<section id="files"><h2>用意するもの</h2>{table(("もの", "役目", "資料"), W.REPRO_FILES, w)}</section>

<section id="time"><h2>時間の見積もり</h2>
<p>1MBを送る時間の目安です。従来のCANでは、1フレームで運べる中身は7バイト。約15万フレームが要ります。</p>
<div class="scroll"><table><thead><tr><th>500kbpsのCAN</th><th>1フレームの間隔</th><th>1MBの転送</th></tr></thead>
<tr><th scope="row">STmin＝0</th><td>約0.25ms</td><td>約40秒</td></tr><tr><th scope="row">STmin＝1ms</th><td>約1.25ms</td><td>約3分</td></tr></table></div>
<ul><li>STminは、受け手のECUが求める間隔です。1ms増えるだけで、大きく効きます。 {F("[[p:common#tp|分割して送る]]")}</li><li>これに、消去、書き込み、検証、応答待ちの時間が加わります。</li><li>速くするには、CAN FDやEthernetを使う、1回のブロックを大きくする、変わった所だけ送る、圧縮する、といった方法があります。</li></ul>
<p class="hint">フレーム長を約125ビットとして計算した値です。ほかの通信がない、理想的な場合です。</p></section>

<section id="fail"><h2>止まったとき</h2>{table(("止まった所", "よくある原因", "次に見る所"), W.REPRO_FAIL, w, "wide1")}
<p>まず通信のログを残します。vFlashなら、CANのログを保存する設定があります。 {F("[[vf:19]] [[p:common#nrc|NRC一覧]]")}</p></section>

<section id="ota"><h2>無線の更新（OTA）</h2>
<p>無線で届いたソフトも、車の中では診断のサービスで各ECUに配れます。AUTOSARは、その方法を解説書にまとめています。ここではFOTAと呼びます。 {F("[[fota:1]] [[fota:3.3]]")}</p>
{table(("", "工場や整備でのリプロ", "FOTA"), W.OTA, w, "cmp")}
<p>裏で書くので、FOTA専用のセッションを用意し、ほかの診断が来たらそちらを優先します。 {F("[[fota:5.2.3.3]] [[fota:5.2.3.6]]")} 無線の更新には、法規の追加の要求もあります。 {F("[[p:security#law|法規とのつながり]]")}</p></section>

<section id="read"><h2>もとの文書</h2><ul><li>標準の手順：{F("[[iso:16.2]] [[iso:16.3]]")} 手順どおりのメッセージ例は {F("[[iso:16.5]]")}</li><li>ECUに求められること：{F("[[iso:16.4]]")}</li><li>転送の通し例：{F("[[iso:14.5.5]]")}</li><li>書き換えの道具：<a href="vflash.html">vFlash 設定のヒントの案内</a></li><li>最後に従うのは、自動車メーカーのリプロ仕様書です。</li></ul></section>"""
    page("repro", "リプロの手順", hero, body, desc="ECUのソフトをUDSで書き換える手順とメッセージ例")


def build_security():
    w = "security"
    F = lambda t: fmt(t, "", w)
    hero = '<h1>診断のセキュリティ</h1><p>診断は、ECUの中身を読み書きできる強い入り口です。守りは1つではなく、答える問いの違う仕組みを重ねます。</p>'
    law = "https://atxc125-wq.github.io/Regulations-to-ja/%s/overview.html"
    lawrows = "".join(f'<tr><th scope="row"><a href="{law % a[:4]}" target="_blank" rel="noopener">{a}</a></th><td>{b}</td><td>{c}</td></tr>' for a, b, c in W.SEC_LAW)
    body = f"""<p class="jump"><a href="#layers">全体像</a><a href="#s27">0x27の流れ</a><a href="#s29">0x29の流れ</a><a href="#compare">2つの違い</a><a href="#nrc29">認証のNRC</a><a href="#sign">署名の検証</a><a href="#dll">DLLが動かないとき</a><a href="#law">法規</a></p>
<section id="layers"><h2>全体像</h2>{table(("仕組み", "答える問い", "使うもの", "これだけでは"), W.SEC_LAYERS, w)}
<p>DoIPのTLSは、ISO 13400-2の10章にあります。 {F("[[p:others#iso13400-2|ISO 13400-2]]")}</p></section>

<section id="s27"><h2>0x27の流れ：計算方法を知っているか</h2>{seq(W.SEQ27)}
<ul><li>鍵を間違えるとNRC 0x35。上限の回数に達すると0x36になり、待ち時間に入ります。その間に種を求めると0x37です。 {F("[[dcm:7.4.2.8]]")}</li>
<li>失敗の回数は、電源を切っても残せます。起動時に回数を読み出せなければ、上限まで失敗した扱いになります。 {F("[[dcm:7.2.4.10.1]]")}</li>
<li>セッションを切り替えると、同じセッションへの切り替えでも、ロックは閉じます。 {F("[[dcm:7.2.4.10]]")}</li>
<li>規格が決めているのは、やり取りの形だけです。計算方法は決まっていないので、強さはメーカーの作り方しだいです。</li></ul>
<p>ECU側を作るときの注意：種は予測できない乱数にする。計算方法や鍵を、ECUやツールから取り出しにくくする。失敗の回数を、再起動で消さない。</p></section>

<section id="s29"><h2>0x29の流れ：本物のテスターか</h2>
<p>証明書を使う方式（APCE）の、片方向の例です。AUTOSARのDcmが対応するのは、この方式です。 {F("[[dcm:7.4.2.10]] [[ca:41]]")}</p>{seq(W.SEQ29)}
<h3>証明書とは</h3><p>「この公開鍵の持ち主は、この役割の人です」という紹介状に、発行元が署名したものです。ECUは発行元の証明書（ルート証明書）だけを持ち、紹介状が本物かを確かめます。発行元との間に中間の証明書があって、ECUがそれを持っていないときは、<code>29 04</code>で先に送ります。 {F("[[ca:61]]")}</p>
<h3>認証のあと、何が許されるか</h3><ul><li><b>役割（ロール）</b>：開発用、工場用、整備用など。ECUは、サービスごとに「どの役割なら許すか」を持っています。 {F("[[dcm:7.4.2.10.4]]")}</li><li><b>許可リスト（ホワイトリスト）</b>：「このDIDを読んでよい」などを、証明書そのものに書きます。ECUの設定を変えずに、許す範囲を広げられます。 {F("[[dcm:7.4.2.10.5]]")}</li><li>足りない操作を求めると、NRC 0x34が返ります。 {F("[[dcm:7.4.2.10.4]]")}</li></ul>
<h3>認証が切れるとき</h3><ul><li><code>29 00</code>で取り消したとき。 {F("[[dcm:7.4.2.10.1]]")}</li><li>S3が切れて通常セッションに戻ったとき。 {F("[[dcm:7.2.4.12]]")}</li><li>通常セッションで、設定した時間だけ何も届かなかったとき。 {F("[[dcm:7.2.4.12]]")}</li><li>電源を切ったとき。工場などのために、残す設定もあります。 {F("[[dcm:7.2.4.12]]")}</li><li>設定した距離を走ったとき（使う場合だけ）。 {F("[[dcm:7.4.2.10.1]]")}</li></ul></section>

<section id="compare"><h2>0x27と0x29の違い</h2>{table(("", "0x27 ロック解除", "0x29 認証"), W.SEC_COMPARE, w, "cmp")}
<p>片方だけのECUも、両方を使うECUもあります。どちらが要るかは、CDDの状態の表で確かめます。 {F("[[p:cdd#state|状態の表の読み方]]")}</p></section>

<section id="nrc29"><h2>認証のNRC</h2><p>証明書のどこが悪いかで、番号が分かれます。 {F("[[dcm:7.4.2.10.2]]")}</p>
{table(("番号", "意味", "まず疑うこと"), [("0x" + a, b, c) for a, b, c in NRC29], w)}
<p>攻撃者に手がかりを与えないよう、全部同じNRCで返す設定もあります。番号が毎回同じなら、ECU側の設定を確かめます。 {F("[[dcm:7.4.2.10]]")}</p>
<p class="hint">意味はDcmの原文で確認しました。番号は、0x56と0x59だけがDcmに書かれています。残りは公開されている二次資料によるので、正式には {F("[[iso:A]]")} で確認してください。</p></section>

<section id="sign"><h2>書き込むソフトが本物か：署名の検証</h2>
<p>0x27や0x29で確かめたのは「相手」です。届いた「ソフト」が本物かは、別に確かめます。</p>
<ol class="steps"><li><b>署名する</b><span>開発側が、秘密鍵でソフトに署名する。秘密鍵は、専用の装置やサーバーで守る。</span></li><li><b>送る</b><span>ソフトと署名をECUに送る。 {F("[[p:repro#prog|リプロの書き込み]]")}</span></li><li><b>検証する</b><span>ECUが、持っている公開鍵で署名を確かめる。</span></li><li><b>有効にする</b><span>合格したときだけ、アプリを動かせる状態にする。</span></li></ol>
{table(("方法", "分かること", "鍵"), W.SEC_CHECKS, w)}
<ul><li>書き込み時だけでなく、起動のたびに確かめる仕組みもあります。セキュアブートといいます。</li><li>正しい署名の付いた古いソフトに戻される攻撃もあります。版の番号も確かめます。</li><li>開発用と量産用で鍵を分けるのが一般的です。検証に落ちたら、まず鍵の取り違えを疑います。</li></ul></section>

<section id="dll"><h2>鍵計算のDLLが動かないとき</h2>
<p>ベクターの道具では、0x27の鍵の計算をDLLに任せます。CANoe、vFlashなどで、基本的に同じDLLを使えます。 {F("[[ca:15]] [[vf:9]]")}</p>{ul(W.DLL_FIX, "", w)}</section>

<section id="law"><h2>法規とのつながり</h2>
<p>法規は「0x29を使え」のようには書いていません。求める結果に対して、診断ではこう応える、という関係です。右の列は、このサイトの考えです。</p>
<table class="stack"><thead><tr><th>条項</th><th>求めていること（要約）</th><th>診断での応え方の例</th></tr></thead>{lawrows}</table>
<p>条文の日本語訳は、別サイトの<a href="{law % "R155"}" target="_blank" rel="noopener">R155</a>と<a href="{law % "R156"}" target="_blank" rel="noopener">R156</a>にあります。</p></section>"""
    page("security", "診断のセキュリティ", hero, body, desc="0x27、0x29、0x84、署名の検証の役割と流れ")


def build_others():
    w = "others"
    hero = '<p class="crumb"><a href="docs.html">文書案内</a></p><h1>そのほかの規格の案内</h1><p>ISO 14229-1の周りにある規格です。最初から買いそろえる必要はありません。知りたいことが出てきたら、ここで見当をつけてください。</p>'
    body = '<p class="jump">' + "".join(f'<a href="#{o[0]}">{esc(o[1].split("（")[0])}</a>' for o in W.OTHERS) + "</p>"
    for i, name, what, look, free, sure in W.OTHERS:
        body += f'<section id="{i}"><h2>{esc(name)}</h2><p>{esc(what)}</p>{table(("知りたいこと", "見る所"), look, w, "wide1")}<p><b>手がかり：</b>{fmt(free, "", w)}</p><p class="hint">{esc(sure)}</p></section>'
    page("others", "そのほかの規格の案内", hero, body, active="docs", desc="ISO 14229-2、15765-2、13400-2、ODXなどの案内")


def build_j1939():
    w = "j1939"
    F = lambda t: fmt(t, "", w)
    hero = '<h1>J1939の診断は、ECUが自分から故障を知らせる</h1><p>トラック、バス、建機などで使うSAE J1939の診断です。UDSと違い、故障の一覧（DM1）を、だれにも聞かれなくても送り続けます。</p>'
    dm1 = msg("ECU", [("18FECA00", "CAN ID", "sid"), ("04 FF", "ランプ：黄が点灯", "sub"), ("6E 00 03", "SPN 110、FMI 3", "id"), ("01", "1回目", "dat"), ("FF FF", "余り", "dat")])
    cards = "".join(f'<tr><th scope="row">{a}</th><td data-l="1バイト目の位置">ビット{c}</td><td data-l="点灯だけなら"><code>{d}</code></td><td data-l="意味">{e}</td></tr>' for a, c, d, e in J.LAMPS)
    body = '<p class="jump">' + "".join(f'<a href="#{i}">{t}</a>' for i, t in (("dm1", "DM1とは"), ("lamp", "ランプ"), ("dtc", "SPNとFMI"), ("multi", "2件以上"), ("list", "DMの一覧"), ("uds", "UDSとの対応"), ("fail", "読めないとき"), ("read", "もとの文書"))) + "</p>"
    body += f"""<section id="dm1"><h2>DM1：今の故障の放送</h2>
<p>DMはDiagnostic Message（診断メッセージ）の略です。DM1には、今起きている故障と、点けるべき警告灯が入っています。メーターはこれを受け取って、ランプや故障コードを出します。 {F("[[jdcm:1.1]]")}</p>
<div class="talk">{dm1}</div>
<p>この例は「冷却水温センサー（SPN 110）の電圧が高すぎる（FMI 3）。黄色の警告灯を点けて」という意味です。</p>
<ul><li>約1秒ごとに送ります。故障が増減したときも、その場で送ります。ただし、同じ故障の変化は1秒に1回までです。 {F("[[jdcm:7.7.1.1]]")}</li>
<li>故障がなくても送り続けます。そのときは、SPNとFMIを0にするのが一般的です。例：<code>00 FF 00 00 00 00 FF FF</code></li>
<li>CAN ID <code>18FECA00</code>は、優先度6、PGN 0xFECA（65226）、送り主0x00に分かれます。0x00は1台目のエンジンの番号です。</li></ul>
<h3>UDSとの違い</h3>{table(("", "UDS", "J1939"), J.DIFF, w, "cmp")}</section>

<section id="lamp"><h2>ランプ：1〜2バイト目</h2>
<p>1バイト目が点灯、2バイト目が点滅です。どちらも、4つのランプに2ビットずつ割り当てます。 {F("[[dem:7.10.1]]")}</p>
<table class="stack cmp"><thead><tr><th>ランプ</th><th>1バイト目の位置</th><th>点灯だけなら</th><th>意味</th></tr></thead>{cards}</table>
<ul><li>1バイト目の2ビット：00が消灯、01が点灯。黄とMILが点くなら <code>44</code> です。</li>
<li>2バイト目の2ビット：00がゆっくり点滅、01が速い点滅、11が点滅しない。どれも点滅しないなら <code>FF</code> です。 {F("[[dem:7.10.1.3]]")}</li>
<li>ランプは、故障1件ごとではなく、そのECUの全部の故障をまとめた結果です。 {F("[[jdcm:7.7.1]]")}</li></ul></section>

<section id="dtc"><h2>SPNとFMI：3〜6バイト目</h2>
<p>故障1件は4バイトです。2件目からは、この4バイトを後ろに足していきます。例の <code>6E 00 03 01</code> を分けます。</p>
{table(("バイト", "例", "中身"), J.BYTES, w)}
<p>SPNは19ビットあり、3つのバイトに分かれています。上位3ビットがFMIと同じバイトに入るので、大きなSPNでは注意が要ります。</p>
<div class="talk">{msg("例", [("08", "下位", "id"), ("F0", "中位", "id"), ("E4", "上位3ビット＋FMI", "nrc"), ("02", "2回", "dat")])}</div>
<ol class="steps"><li><b>E4を分ける</b><span>2進数で111と00100。SPNの上位は7、FMIは4。</span></li><li><b>SPNをつなぐ</b><span>7、F0、08の順で0x7F008。10進数で520200。</span></li><li><b>意味を調べる</b><span>520192以上はメーカー独自の番号。メーカーの資料を見る。</span></li></ol>
<h3 id="fmi">よく見るFMI</h3>{table(("FMI", "意味", "まず疑うこと"), J.FMI, w)}
<p class="hint">FMIは0〜31です。全部の正式な定義は、SAEの文書にあります。</p></section>

<section id="multi"><h2>故障が2件以上のとき</h2>
<p>ランプの2バイトと故障1件で6バイト。2件になると10バイトで、CANの8バイトに収まりません。そこで、BAMという一斉送信で分けて送ります。 {F("[[jtp:7.1]] [[jtp:7.5.4.3]]")}</p>
<div class="talk">{msg("予告", [("1CECFF00", "CAN ID", "sid"), ("20", "BAM", "sub"), ("0A 00", "全部で10バイト", "dat"), ("02", "2通", "dat"), ("FF", "予約", "dat"), ("CA FE 00", "中身はDM1", "id")])}
{msg("1通目", [("1CEBFF00", "CAN ID", "sid"), ("01", "番号", "sub"), ("04 FF", "ランプ", "dat"), ("6E 00 03 01", "1件目", "id"), ("64", "2件目の始まり", "nrc")])}
{msg("2通目", [("1CEBFF00", "CAN ID", "sid"), ("02", "番号", "sub"), ("00 04 01", "2件目の続き", "nrc"), ("FF FF FF FF", "余り", "dat")])}</div>
<p>2件目は <code>64 00 04 01</code>。油圧（SPN 100）の信号の電圧が低すぎる（FMI 4）、と読めます。</p>
<ul><li>ISO-TPと違い、受け手は「続けてよい」と返しません。送り手が、決まった間隔（標準は50ms）を空けて送ります。 {F("[[jtp:7.5.4.3]] [[p:common#tp|ISO-TPの分割]]")}</li>
<li>故障が20件あると、BAMで送れる量の約3分の2を使います。そのため、AUTOSARには載せる件数の上限を決める設定があります。 {F("[[jdcm:7.7.1.1]]")}</li></ul></section>

<section id="list"><h2>DMの一覧</h2><p>よく出るものだけです。DM1以外の多くは、テスターが聞いて初めて答えます。 {F("[[jdcm:7.1.1]]")}</p>
{table(("名前", "PGN（16進）", "中身", "いつ送るか", "もと"), J.DMS, w)}
<h3>聞き方と消し方</h3><p>テスターの番号を0xF9、ECUを0x00とした例です。左の8桁がCAN IDです。</p>{seq(J.SEQ)}</section>

<section id="uds"><h2>UDSとの対応</h2><p>AUTOSARのDemは、1つの故障の記録を、UDSにもJ1939にも出せます。DMごとに、UDSの状態ビットのどれを見るかが決まっています。 {F("[[dem:7.10.1]] [[p:common#dtc|DTCの状態ビット]]")}</p>
{table(("J1939", "近いUDSのサービス", "UDSで見るなら"), J.UDS, w, "cmp")}
<p class="hint">サービスの対応は、役目が近いという意味です。形式や条件は同じではありません。</p></section>

<section id="fail"><h2>見えない、読めないとき</h2>{table(("困りごと", "よくある理由", "次に見る所"), J.FAIL, w, "wide1")}</section>

<section id="read"><h2>もとの文書</h2>{table(("知りたいこと", "文書", "読み方"), J.LOOK, w)}
<p class="hint">SAEの文書は有料のため、本文を確認していません。印のない説明とメッセージ例は、一般的な知識と公開されている解説によります。設計には、SAEの原文を使ってください。</p></section>"""
    page("j1939", "J1939の診断", hero, body, desc="SAE J1939のDM1、SPN、FMIの読み方と、UDSとの対応")


def build_words():
    hero = f"<h1>用語集</h1><p>よく出る{len(W.WORDS)}語を、1行で説明します。</p>"
    rows = "".join(f'<tr class="row" id="w{i}"><th scope="row">{esc(a)}</th><td>{esc(m)}</td><td>{fmt(l, "", "words/" + a)}</td></tr>' for i, (a, m, l) in enumerate(W.WORDS))
    body = f'<p><label class="filter">絞り込み <input type="search" data-filter=".row" placeholder="例：ブート、P2"></label></p><p class="count" data-count aria-live="polite"></p><table class="stack"><thead><tr><th>言葉</th><th>意味</th><th>詳しく</th></tr></thead>{rows}</table>'
    page("words", "用語集", hero, body, desc="車載診断の用語集")


def check_links(search):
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
    for h in search:
        t, _, a = h.partition("#")
        if t not in pages or a and a not in ids[t]:
            errors.append(f"検索: リンク切れ {h}")
    return len(pages)


if __name__ == "__main__":
    for f in (build_index, build_where, build_docs, build_common, build_services, build_iso, build_vj, build_cdd, build_vector, build_books, build_repro, build_security, build_others, build_j1939, build_words):
        f()
    n = check_links(build_search())
    if errors:
        print("\n".join(errors))
        sys.exit(f"{len(errors)}件の誤り")
    (DOCS / ".nojekyll").touch()
    print(f"OK: {n}ページ")
