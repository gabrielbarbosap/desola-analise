#!/usr/bin/env python3
"""Baixa as legendas automáticas (pt-orig, json3) do canal De Sola e gera um zip.

Uso:
    python coletar_legendas.py                    # vídeos a partir de 20/08/2026
    python coletar_legendas.py --desde 20260101   # o ano inteiro

Pode ser interrompido e executado de novo: o que já foi baixado não é repetido.
Se o YouTube pedir confirmação de que você não é um robô, o script para.
"""
import argparse
import json
import sys
import time
import zipfile
from pathlib import Path

import yt_dlp

CANAL = "https://www.youtube.com/@DeSolaOficial/videos"
RAIZ = Path(__file__).resolve().parent
PASTA = RAIZ / "legendas"
SINAIS_DE_BLOQUEIO = ("not a bot", "não é um robô", "http error 429", "too many requests")


class Mudo:
    def debug(self, msg): pass
    def info(self, msg): pass
    def warning(self, msg): pass
    def error(self, msg): pass


BASE = {
    "quiet": True,
    "no_warnings": True,
    "logger": Mudo(),
    "extractor_args": {"youtube": {"lang": ["pt"]}},
}


def bloqueado(erro):
    texto = str(erro).lower()
    return any(s in texto for s in SINAIS_DE_BLOQUEIO)


def parar_por_bloqueio(erro):
    print(f"\nBLOQUEIO DO YOUTUBE: {erro}\nParando. Nada foi contornado.", flush=True)
    sys.exit(2)


def listar():
    opts = {**BASE, "extract_flat": True}
    with yt_dlp.YoutubeDL(opts) as ydl:
        return [e["id"] for e in ydl.extract_info(CANAL, download=False)["entries"]]


def baixar(vid):
    """Devolve os metadados do vídeo, gravando a legenda em PASTA se existir."""
    opts = {
        **BASE,
        "skip_download": True,
        "ignore_no_formats_error": True,
        "writeautomaticsub": True,
        "subtitleslangs": ["pt-orig"],
        "subtitlesformat": "json3",
        "outtmpl": str(PASTA / "%(id)s.%(ext)s"),
    }
    with yt_dlp.YoutubeDL(opts) as ydl:
        info = ydl.extract_info(f"https://www.youtube.com/watch?v={vid}", download=True)
    return {
        "id": vid,
        "title": info.get("title"),
        "description": info.get("description"),
        "upload_date": info.get("upload_date"),
        "view_count": info.get("view_count"),
        "duration": info.get("duration"),
        "availability": info.get("availability"),
        "live_status": info.get("live_status"),
    }


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--desde", default="20260820", help="data inicial AAAAMMDD (padrão: 20260820)")
    ap.add_argument("--ate", default="20261231", help="data final AAAAMMDD")
    ap.add_argument("--pausa", type=float, default=2.0, help="segundos entre vídeos")
    args = ap.parse_args()

    PASTA.mkdir(exist_ok=True)
    indice = PASTA / "videos.json"
    feitos = json.loads(indice.read_text(encoding="utf-8")) if indice.exists() else {}

    try:
        ids = listar()
    except yt_dlp.utils.DownloadError as e:
        if bloqueado(e):
            parar_por_bloqueio(e)
        raise

    antigos = 0  # vídeos seguidos anteriores a --desde; a lista vai do mais novo ao mais antigo
    erros = {}
    for n, vid in enumerate(ids, 1):
        meta = feitos.get(vid)
        legenda = PASTA / f"{vid}.pt-orig.json3"
        if not meta or (not legenda.exists() and args.desde <= (meta["upload_date"] or "") <= args.ate):
            try:
                meta = baixar(vid)
            except yt_dlp.utils.DownloadError as e:
                if bloqueado(e):
                    parar_por_bloqueio(e)
                erros[vid] = str(e)
                print(f"{n} {vid} ERRO {e}", flush=True)
                continue
            feitos[vid] = meta
            indice.write_text(json.dumps(feitos, ensure_ascii=False, indent=1), encoding="utf-8")
            print(f"{n} {vid} {meta['upload_date']} legenda={'sim' if legenda.exists() else 'NAO'}", flush=True)
            time.sleep(args.pausa)
        data = meta["upload_date"] or ""
        antigos = antigos + 1 if data and data < args.desde else 0
        if antigos >= 5:
            break

    periodo = [m for m in feitos.values() if args.desde <= (m["upload_date"] or "") <= args.ate]
    sem = [m["id"] for m in periodo if not (PASTA / f"{m['id']}.pt-orig.json3").exists()]
    with zipfile.ZipFile(RAIZ / "legendas_desola.zip", "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("videos.json", json.dumps(periodo, ensure_ascii=False, indent=1))
        for m in periodo:
            arq = PASTA / f"{m['id']}.pt-orig.json3"
            if arq.exists():
                z.write(arq, arq.name)
    print(f"\nFIM: {len(periodo)} vídeos no período, {len(periodo) - len(sem)} com legenda.")
    print(f"Sem legenda ({len(sem)}): {' '.join(sem)}")
    print(f"Com erro ({len(erros)}): {' '.join(erros)}")


if __name__ == "__main__":
    main()
