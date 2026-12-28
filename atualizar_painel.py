#!/usr/bin/env python3
"""Recalcula o objeto DATA do index.html com todos os vídeos de 2026 baixados em legendas/."""
import json
import re
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from statistics import median

import analisar as A

RAIZ = Path(__file__).resolve().parent
PALAVRAS_CHAVE = ["de sola", "reagimos", "mundo", "walace", "idiotas", "brasfoot", "analisam", "copa"]


# nome: (como aparece em título/descrição, como é chamado na fala)
INTEGRANTES = {
    "Gil": (r"gil|gilzão|victor lopes", r"gil|gilzão|gilzinho"),
    "Certezas": (r"certezas", r"certezas|certezinha|certezão"),
    "Piero": (r"piero", r"piero|pierão|pierinho|pier"),
    "Walace": (r"walace|wb", r"walace|wallace|wal|walacinho|wallacinho"),
    "Capita": (r"capita", r"capita|capitinha"),
    "VSR": (r"vsr", r"vsr"),
    "Octavio": (r"oct[aá]vio", r"octavio|octávio|otávio|otavio|tavinho|otavinho"),
}


def texto_do_video(v):
    """Título e descrição, sem o rodapé fixo nem as linhas que divulgam outros vídeos."""
    d = re.split(r"(?i)programação canal|acesse o portal|\n\s*fotos?:", v.get("description") or "")[0]
    linhas = [l for l in d.split("\n") if "http" not in l and "assista" not in l.lower()]
    return "\n".join([v["title"], *linhas]).lower()


def estimar_presenca(videos):
    """Presente = chamado 2+ vezes na fala ou citado no título/descrição."""
    nomes = dict.fromkeys(INTEGRANTES, 0)
    for v in videos:
        fala = " ".join(t for t in A.tokens(A.PASTA / f"{v['id']}.pt-orig.json3") if not t.startswith("["))
        texto = texto_do_video(v)
        for nome, (escrito, falado) in INTEGRANTES.items():
            if len(re.findall(rf"\b(?:{falado})\b", fala)) >= 2 or re.search(rf"\b(?:{escrito})\b", texto):
                nomes[nome] += 1
    return sorted(({"name": n, "videos": q, "pct": round(100 * q / len(videos))}
                   for n, q in nomes.items()), key=lambda x: -x["videos"])


def ref(v, **extra):
    return {"video_id": v["id"], "title": v["title"], "date": v["upload_date"], **extra}


def main():
    meta = json.loads((A.PASTA / "videos.json").read_text(encoding="utf-8"))
    videos = sorted((v for v in meta.values() if "20260101" <= v["upload_date"] <= "20261231"
                     and (A.PASTA / f"{v['id']}.pt-orig.json3").exists()),
                    key=lambda v: (v["upload_date"], v["id"]))
    N = len(videos)
    R = {v["id"]: A.analisar(A.PASTA / f"{v['id']}.pt-orig.json3") for v in videos}
    meses = sorted({f"{v['upload_date'][:4]}-{v['upload_date'][4:6]}" for v in videos})

    def linha_do_tempo(f):
        t = dict.fromkeys(meses, 0)
        for v in videos:
            t[f"{v['upload_date'][:4]}-{v['upload_date'][4:6]}"] += f(R[v["id"]])
        return t

    def top(f, n):
        ordem = sorted(videos, key=lambda v: -f(R[v["id"]]))
        return [ref(v, count=f(R[v["id"]])) for v in ordem[:n] if f(R[v["id"]])]

    def termo(f, **extra):
        total = sum(f(r) for r in R.values())
        docs = sum(f(r) > 0 for r in R.values())
        return {**extra, "doc_freq": docs, "doc_freq_pct": round(100 * docs / N, 1),
                "total_count": total, "top_videos": top(f, 5), "timeline": linha_do_tempo(f)}

    def soma(campo):
        c = Counter()
        for r in R.values():
            c.update(r[campo])
        return c

    a_mano = termo(lambda r: r["a_mano_a"] + r["a_mano_ah"])
    a_mano["breakdown"] = {"a": sum(r["a_mano_a"] for r in R.values()),
                           "ah": sum(r["a_mano_ah"] for r in R.values())}

    def antes(campo, n):
        saida = []
        for frase, total in soma(campo).most_common(n):
            exemplo = max(videos, key=lambda v: R[v["id"]][campo][frase])
            saida.append(ref(exemplo, phrase={"tomar cu": "tomar no cu"}.get(frase, frase), count=total,
                             videos=sum(R[v["id"]][campo][frase] > 0 for v in videos)))
        return saida

    def contagem(campo, chave, rotulo):
        itens = []
        for item in (PALAVROES if campo == "palavroes" else A.BONUS):
            total = sum(r[campo].get(item, 0) for r in R.values())
            docs = sum(r[campo].get(item, 0) > 0 for r in R.values())
            itens.append({rotulo: item, chave: total, "doc_freq": docs,
                          "doc_freq_pct": round(100 * docs / N, 1)})
        return itens

    PALAVROES = A.PALAVROES
    palavroes = sorted(contagem("palavroes", "total_count", "word"), key=lambda x: -x["total_count"])
    bipes = sum(r["bipes"] for r in R.values())
    explicitos = sum(p["total_count"] for p in palavroes)
    xinga = lambda r: r["bipes"] + sum(r["palavroes"].values())

    # ---------- títulos e views ----------
    com_views = [v for v in videos if v["view_count"] is not None]
    media = lambda lista: round(sum(v["view_count"] for v in lista) / len(lista)) if lista else 0

    def par(teste, sim, nao):
        grupos = [(sim, [v for v in com_views if teste(v["title"])]),
                  (nao, [v for v in com_views if not teste(v["title"])])]
        return [{"label": r, "avg_views": media(g), "count": len(g)} for r, g in grupos if g]

    faixas = [("até 40 car.", 0, 40), ("40-70 car.", 41, 70), ("70-100 car.", 71, 100),
              ("> 100 car.", 101, 10**6)]
    tamanhos = []
    for rotulo, lo, hi in faixas:
        g = [v for v in com_views if lo <= len(v["title"]) <= hi]
        if g:
            tamanhos.append({"label": rotulo, "avg_views": media(g), "count": len(g)})
    chaves = []
    for k in PALAVRAS_CHAVE:
        tem = lambda v: re.search(rf"\b{k}\b", v["title"].lower())
        com = [v for v in com_views if tem(v)]
        sem = [v for v in com_views if not tem(v)]
        if len(com) >= 5 and sem:
            chaves.append({"keyword": k, "avg_with": media(com), "avg_without": media(sem),
                           "count_with": len(com),
                           "lift_pct": round(100 * (media(com) / media(sem) - 1), 1)})
    chaves.sort(key=lambda x: -x["lift_pct"])
    por_views = sorted(com_views, key=lambda v: -v["view_count"])
    views_ref = lambda v: ref(v, views=v["view_count"])

    # ---------- números engraçados ----------
    horas = sum(v["duration"] for v in videos) / 3600
    risadas = sum(r["risadas"] for r in R.values())
    longos = [v for v in videos if v["duration"] >= 600]
    por_min = lambda v: xinga(R[v["id"]]) / (v["duration"] / 60)
    sujo = max(longos, key=por_min)
    riso = max(longos, key=lambda v: R[v["id"]]["risadas"] / v["duration"])
    maior = (0, None, 0)
    # com pouca marcação o intervalo mede falha da legenda, não falta de riso
    for v in (v for v in videos if R[v["id"]]["risadas"] / (v["duration"] / 3600) >= 30):
        t = A.tempos_das_risadas(A.PASTA / f"{v['id']}.pt-orig.json3")
        for a, b in zip(t, t[1:]):
            if b - a > maior[0]:
                maior = (b - a, v, a)
    fun = {
        "hours": round(horas, 1),
        "words": sum(r["n_palavras"] for r in R.values()),
        "laughs_per_hour": round(risadas / horas, 1),
        "swears_per_minute": round((bipes + explicitos) / (horas * 60), 2),
        "seconds_per_swear": round(horas * 3600 / (bipes + explicitos), 1),
        "videos_without_laugh": sum(r["risadas"] == 0 for r in R.values()),
        "dirtiest": ref(sujo, per_minute=round(por_min(sujo), 2), count=xinga(R[sujo["id"]])),
        "funniest": ref(riso, per_minute=round(R[riso["id"]]["risadas"] / (riso["duration"] / 60), 2),
                        count=R[riso["id"]]["risadas"]),
        "longest_gap": ref(maior[1], seconds=round(maior[0]), starts_at=round(maior[2])),
    }

    sons = soma("sons")
    data = {
        "channel": "De Sola", "channel_url": "https://www.youtube.com/@DeSolaOficial",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "videos_analyzed": N,
        "videos_total": sum("20260101" <= v["upload_date"] <= "20261231" for v in meta.values()),
        "date_range": {"from": videos[0]["upload_date"], "to": videos[-1]["upload_date"]},
        "months": meses,
        "aba": termo(lambda r: r["aba"], word="aba"),
        "abu": termo(lambda r: r["abu"], word="abu"),
        "a_mano": a_mano,
        "nao_atrapalhar": termo(lambda r: r["nao_atrapalhar"], phrase="não quero atrapalhar"),
        "nao_atrapalhar_ninguem": termo(lambda r: r["nao_atrapalhar_ninguem"],
                                        phrase="não quero atrapalhar ninguém"),
        "laugh_total": risadas,
        "laugh_by_video_top": top(lambda r: r["risadas"], 8),
        "laugh_timeline": linha_do_tempo(lambda r: r["risadas"]),
        "scream_total": sum(r["gritos"] for r in R.values()),
        "scream_by_video_top": top(lambda r: r["gritos"], 8),
        "scream_timeline": linha_do_tempo(lambda r: r["gritos"]),
        "other_audio_cues": dict(sons.most_common()),
        "bleep_total": bipes,
        "bleep_by_video_top": top(lambda r: r["bipes"], 8),
        "explicit_swear_total": explicitos,
        "swear_word_results": palavroes,
        "xingamentos_total": bipes + explicitos,
        "xingamentos_timeline": linha_do_tempo(xinga),
        "pre_laugh_words": antes("antes_palavra", 15),
        "pre_laugh_phrases": antes("antes_par", 12),
        "bonus_curiosities": contagem("bonus", "total_count", "phrase"),
        "views": {
            "avg_views": media(com_views),
            "median_views": round(median(v["view_count"] for v in com_views)),
            "min_views": por_views[-1]["view_count"], "max_views": por_views[0]["view_count"],
            "videos_with_data": len(com_views),
            "by_question_mark": par(lambda t: "?" in t, 'Com "?"', 'Sem "?"'),
            "by_exclaim": par(lambda t: "!" in t, 'Com "!"', 'Sem "!"'),
            "by_caps": par(lambda t: any(w.isupper() and len(w) > 2 for w in t.split()),
                           "Com PALAVRA EM CAIXA ALTA", "Sem caixa alta"),
            "by_number": par(lambda t: bool(re.search(r"\d", t)), "Com número", "Sem número"),
            "by_quote": par(lambda t: bool(re.search(r"[\"“”]|(?<!\w)'|'(?!\w)", t)),
                            "Com aspas/citação", "Sem aspas"),
            "by_title_length": tamanhos,
            "keyword_impact": chaves,
            "top_by_program": {
                nome: {"total": len(grupo), "videos": [views_ref(v) for v in grupo[:10]]}
                for nome, grupo in (
                    ("dez", [v for v in por_views if "DE SOLA A DEZ" in v["title"].upper()]),
                    ("outros", [v for v in por_views if "DE SOLA A DEZ" not in v["title"].upper()]))},
            "top_videos": [views_ref(v) for v in por_views[:10]],
            "max_view_video": views_ref(por_views[0]),
            "min_view_video": views_ref(por_views[-1]),
        },
        "fun": fun,
        "year": {"videos": N, "minutes": round(sum(v["duration"] for v in videos) / 60),
                 "avg_seconds": round(sum(v["duration"] for v in videos) / N)},
        "presence": estimar_presenca(videos),
    }

    pagina = RAIZ / "index.html"
    html = pagina.read_text(encoding="utf-8")
    linha = "const DATA = " + json.dumps(data, ensure_ascii=False).replace("</", "<\\/") + ";"
    html, n = re.subn(r"^const DATA = .*;$", lambda m: linha, html, count=1, flags=re.M)
    assert n == 1, "linha do DATA não encontrada"
    pagina.write_text(html, encoding="utf-8", newline="")

    print(json.dumps(fun, ensure_ascii=False, indent=1))
    print("\nmês | vídeos | risadas | gritos | bipes | palavrões | aba | abu | a mano | não quero atrapalhar")
    for m in meses:
        ids = [v["id"] for v in videos if f"{v['upload_date'][:4]}-{v['upload_date'][4:6]}" == m]
        s = lambda f: sum(f(R[i]) for i in ids)
        print(m, len(ids), s(lambda r: r["risadas"]), s(lambda r: r["gritos"]), s(lambda r: r["bipes"]),
              s(lambda r: sum(r["palavroes"].values())), s(lambda r: r["aba"]), s(lambda r: r["abu"]),
              s(lambda r: r["a_mano_a"] + r["a_mano_ah"]), s(lambda r: r["nao_atrapalhar"]), sep=" | ")
    print("TOTAL", N, risadas, data["scream_total"], bipes, explicitos, data["aba"]["total_count"],
          data["abu"]["total_count"], a_mano["total_count"], data["nao_atrapalhar"]["total_count"], sep=" | ")


if __name__ == "__main__":
    main()
