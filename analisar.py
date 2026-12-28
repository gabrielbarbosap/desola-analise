#!/usr/bin/env python3
"""Conta bordões, sons e palavrões nas legendas baixadas por coletar_legendas.py."""
import json
import re
from collections import Counter
from pathlib import Path

PASTA = Path(__file__).resolve().parent / "legendas"

PALAVROES = ["merda", "cu", "pariu", "caralho", "porra", "bosta", "merdas", "puta", "foda",
             "porras", "desgraça", "cuzinho", "cacete", "arrombado"]
BONUS = ["tá ligado", "pera aí"]
TOKEN = re.compile(r"\[[^\]]*\]|\w+")

# Palavras ignoradas no ranking "antes da risada" (artigos, pronomes, verbos de ligação etc.)
STOP = set("""a o e é de do da dos das em no na nos nas um uma uns umas que se eu tu ele ela eles elas
você vocês nós me te lhe meu minha seu sua isso isto aquilo esse essa este esta aquele aquela
não sim mas ou com por para pra quando como onde já só lá aqui aí então tá tô tava estar está
estou ser são foi era vai vou ir tem ter tinha ai ah né ih eh oh ao à às aos até mais muito
ninguém tudo nada quem qual também""".split())
# "também" aparece no ranking original, portanto não é ignorada
STOP.discard("também")
# calibrado contra o ranking publicado em agosto/2026
STOP |= set("gente pô vamos assim agora falar fazer pode os acho ver faz merda teu fica bem sou coisa jogo fala dá".split())


def tokens(caminho):
    """Lista de tokens da legenda, em minúsculas; marcações [..] são um token só."""
    dados = json.loads(caminho.read_text(encoding="utf-8"))
    texto = " ".join("".join(s.get("utf8", "") for s in e.get("segs", []))
                     for e in dados.get("events", []))
    return TOKEN.findall(texto.replace("\xa0", " ").lower())


def tempos_das_risadas(caminho):
    """Segundos em que cada marcação [risadas] aparece."""
    dados = json.loads(caminho.read_text(encoding="utf-8"))
    return sorted((e["tStartMs"] + s.get("tOffsetMs", 0)) / 1000
                  for e in dados.get("events", []) for s in e.get("segs", [])
                  if "[risadas]" in s.get("utf8", "").replace("\xa0", " ").lower())


def e_marca(t):
    return t.startswith("[")


def contar_frase(palavras, frase):
    alvo = frase.split()
    n = len(alvo)
    return sum(1 for i in range(len(palavras) - n + 1) if palavras[i:i + n] == alvo)


def analisar(caminho):
    toks = tokens(caminho)
    marcas = Counter(t[1:-1].strip() for t in toks if e_marca(t))
    fala = [t for t in toks if not e_marca(t)]
    uni = Counter(fala)

    antes_palavra, antes_par = Counter(), Counter()
    for i, t in enumerate(toks):
        if t != "[risadas]":
            continue
        janela = []
        j = i - 1
        while j >= 0 and len(janela) < 6:
            if not e_marca(toks[j]):
                janela.append(toks[j])
            j -= 1
        uteis = [w for w in reversed(janela) if w not in STOP and len(w) > 1 or w == "ó"]
        antes_palavra.update(uteis)
        antes_par.update(f"{a} {b}" for a, b in zip(uteis, uteis[1:]))

    return {
        "aba": uni["aba"],
        "abu": uni["abu"],
        "a_mano_a": contar_frase(fala, "a mano"),
        "a_mano_ah": contar_frase(fala, "ah mano"),
        "nao_atrapalhar": contar_frase(fala, "não quero atrapalhar"),
        "nao_atrapalhar_ninguem": contar_frase(fala, "não quero atrapalhar ninguém"),
        "bipes": marcas.pop("__", 0),
        "risadas": marcas.pop("risadas", 0),
        "gritos": marcas.pop("grito", 0),
        "sons": dict(marcas),
        "palavroes": {p: uni[p] for p in PALAVROES if uni[p]},
        "bonus": {b: contar_frase(fala, b) for b in BONUS},
        "antes_palavra": antes_palavra,
        "antes_par": antes_par,
        "n_palavras": len(fala),
    }
