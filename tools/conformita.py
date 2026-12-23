#!/usr/bin/env python3
"""Verifiche di conformità dei capitoli e revisione di conformità del manuale.

    elenco     per ogni capitolo in `01..05` dice se la verifica di conformità è
               `aggiornata`, `superata` (il testo è cambiato dopo) o `assente`,
               e se la revisione di conformità è valida per la pubblicazione
    registra   registra la verifica di un capitolo in
               `_lavorazione/conformita/verifiche/`, a partire dagli esiti per
               criterio; il verdetto lo calcola il tool, lo storico si conserva
    revisione  scrive il report `<data>-revisione-di-conformita.md` in
               `_lavorazione/conformita/`: aggrega le verifiche registrate, vi
               aggiunge i criteri di manuale e calcola livelli e verdetto

Il giudizio sui criteri è dell'agente (`kit/knowledge/processo/griglia-conformita.md`);
qui stanno registrazione, aggregazione e calcolo. Il testo di un capitolo si
confronta per impronta, senza il frontmatter: aggiungere i metadati non rende
superata una verifica.

Uso (dalla radice del repository dei manuali):

    python3 kit/tools/conformita.py elenco --manuale P
    python3 kit/tools/conformita.py registra --manuale P --capitolo "02-tutorial/2.1 - x.md" --dati F.json
    python3 kit/tools/conformita.py revisione --manuale P --dati F.json

`--dati -` legge il JSON da standard input. Formato per `registra`:

    {"criteri": {"A2": {"stato": "✅", "evidenza": "…"}, …}}

con tutti i criteri di ambito capitolo. Formato per `revisione`:

    {"criteri": {"A1": {…}, "C1": {…}, …}, "sintesi": "…",
     "difetti": [{"id": "B4", "descrizione": "…", "azione": "…", "responsabile": "SME"}],
     "raccomandazioni": ["…"],
     "tracciabilita": {"confermato": "…", "dedotto": "…", "da_verificare": "…", "confidenza": "…"}}

con tutti i criteri di ambito manuale; `difetti` copre ogni 🔴/❔ bloccante.

Opzioni comuni: --radice, --dry-run (non scrive).

Esito: 0 fatto (elenco: verifiche tutte aggiornate); 2 dati non validi, oppure
capitoli senza verifica aggiornata; 1 errore.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

import kitlib as k
from metadati import separa, titolo

CARTELLA = Path("_lavorazione") / "conformita"
VERIFICHE = CARTELLA / "verifiche"
REPORT = re.compile(r"(\d{4}-\d{2}-\d{2})-revisione-di-conformita(?:-v(\d+))?\.md")

# Dal più severo al meno severo: l'aggregazione prende il primo presente.
STATI = ["🔴", "❔", "🟡", "✅", "⚪"]
VERDETTI = {"✅": "✅ Conforme", "🟡": "🟡 Conforme con rilievi", "🔴": "🔴 Non conforme"}


class DatiNonValidi(Exception):
    def __init__(self, errori: list[str]):
        super().__init__("; ".join(errori))
        self.errori = errori


# --- processo e criteri -----------------------------------------------------

def processo_del_manuale(manuale: Path) -> str:
    fm = k.frontmatter(k.leggi(k.file_stato(manuale)))
    return k.valore(fm.get("processo")) or k.processo_corrente()


def vincolante(manuale: Path) -> bool:
    """La versione di processo del manuale rende la conformità un passaggio vincolante."""
    return "conformita" in k.carica_processo(processo_del_manuale(manuale))


def criteri(manuale: Path) -> list[dict]:
    """Criteri della griglia: del processo del manuale, o del più recente se non li elenca."""
    proc = k.carica_processo(processo_del_manuale(manuale))
    if "conformita" not in proc:
        proc = k.carica_processo(k.processo_corrente())
    return proc["conformita"]["criteri"]


# --- calcolo (griglia §5) ---------------------------------------------------

def verdetto(esiti: list[tuple[str, str]]) -> str:
    """Simbolo del verdetto da coppie (severità, stato)."""
    if any(sev == "🚧" and st in "🔴❔" for sev, st in esiti):
        return "🔴"
    if any(sev in ("🚧", "⚠️") and st in "🔴❔🟡" for sev, st in esiti):
        return "🟡"
    return "✅"


def livello(esiti: list[tuple[str, str]]) -> str:
    if any(sev == "🚧" and st == "🔴" for sev, st in esiti):
        return "Non conforme"
    if any((sev == "🚧" and st == "❔") or (sev == "⚠️" and st == "🔴") for sev, st in esiti):
        return "A rischio"
    if any(st in "🔴❔" or (st == "🟡" and sev != "💡") for sev, st in esiti):
        return "Adeguato"
    return "Solido"


# --- capitoli e verifiche ---------------------------------------------------

def capitoli(manuale: Path) -> list[Path]:
    return sorted(p for p in manuale.glob("0[1-5]-*/*.md") if p.is_file())


def impronta(capitolo: Path) -> str:
    corpo = separa(capitolo.read_text(encoding="utf-8"))[1].strip()
    return hashlib.sha256(corpo.encode("utf-8")).hexdigest()[:16]


def impronta_manuale(manuale: Path) -> str:
    voci = "\n".join(f"{c.relative_to(manuale).as_posix()} {impronta(c)}" for c in capitoli(manuale))
    return hashlib.sha256(voci.encode("utf-8")).hexdigest()[:16]


def file_verifica(manuale: Path, capitolo: Path) -> Path:
    return manuale / VERIFICHE / capitolo.relative_to(manuale)


def sezione(testo: str, nome: str) -> list[list[str]]:
    righe = testo.splitlines()
    try:
        inizio = righe.index(f"## {nome}")
    except ValueError:
        return []
    return [[c.replace("\\|", "|") for c in r] for r in k.righe_tabella(righe, inizio + 1)[1:]]


def leggi_verifica(manuale: Path, capitolo: Path) -> dict:
    percorso = file_verifica(manuale, capitolo)
    esito = {"capitolo": capitolo.relative_to(manuale).as_posix(), "verifica": "assente"}
    testo = k.leggi(percorso)
    if not testo:
        return esito
    fm = k.frontmatter(testo)
    esito.update({
        "verifica": "aggiornata" if fm.get("impronta") == impronta(capitolo) else "superata",
        "verdetto": fm.get("verdetto", ""),
        "data": fm.get("data", ""),
        "file": percorso.relative_to(manuale).as_posix(),
        "rilievi": [{"id": r[0], "stato": r[2], "severita": r[3], "evidenza": r[4]}
                    for r in sezione(testo, "Criteri") if r[2] not in ("✅", "⚪")],
        "criteri": {r[0]: r[2] for r in sezione(testo, "Criteri")},
    })
    return esito


def da_verificare(manuale: Path) -> list[str]:
    """Capitoli senza una verifica di conformità aggiornata."""
    return [v["capitolo"] for v in (leggi_verifica(manuale, c) for c in capitoli(manuale))
            if v["verifica"] != "aggiornata"]


# --- revisione di conformità ------------------------------------------------

def ultimo_report(manuale: Path) -> Path | None:
    trovati = [(m.group(1), int(m.group(2) or 1), p) for p in (manuale / CARTELLA).glob("*.md")
               if (m := REPORT.fullmatch(p.name))]
    return max(trovati)[2] if trovati else None


def ostacoli_pubblicazione(manuale: Path) -> list[str]:
    """Perché la revisione di conformità non consente la pubblicazione ([] = consente)."""
    report = ultimo_report(manuale)
    if report is None:
        return ["revisione di conformità assente"]
    fm = k.frontmatter(k.leggi(report))
    ostacoli = []
    if fm.get("verdetto") not in ("✅", "🟡"):
        ostacoli.append(f"{report.name}: verdetto {fm.get('verdetto') or 'assente'}")
    if fm.get("impronta") != impronta_manuale(manuale):
        ostacoli.append(f"{report.name}: i capitoli sono cambiati dopo la revisione")
    avvio = k.valore(k.frontmatter(k.leggi(k.file_stato(manuale))).get("avvio_revisione"))
    if avvio and fm.get("data", "") < avvio:
        ostacoli.append(f"{report.name}: precede l'apertura della revisione in corso ({avvio})")
    return ostacoli


# --- dati in ingresso -------------------------------------------------------

def carica_dati(origine: str) -> dict:
    try:
        testo = sys.stdin.read() if origine == "-" else Path(origine).read_text(encoding="utf-8")
        dati = json.loads(testo)
    except OSError as e:
        raise k.ErroreKit(f"--dati: {e}") from None
    except json.JSONDecodeError as e:
        raise DatiNonValidi([f"JSON non valido: {e}"]) from None
    if not isinstance(dati, dict):
        raise DatiNonValidi(["atteso un oggetto JSON"])
    return dati


def valida_criteri(dati: dict, attesi: list[dict]) -> dict[str, dict]:
    forniti = dati.get("criteri")
    if not isinstance(forniti, dict):
        raise DatiNonValidi(["manca l'oggetto `criteri`"])
    ids = [c["id"] for c in attesi]
    errori = [f"{i}: criterio non atteso qui" for i in forniti if i not in ids]
    for i in ids:
        voce = forniti.get(i)
        if not isinstance(voce, dict):
            errori.append(f"{i}: manca")
            continue
        if voce.get("stato") not in STATI:
            errori.append(f"{i}: stato {voce.get('stato')!r} non ammesso ({' '.join(STATI)})")
        if not str(voce.get("evidenza") or "").strip():
            errori.append(f"{i}: manca l'evidenza")
    if errori:
        raise DatiNonValidi(errori)
    return forniti


def tabella(intestazione: list[str], righe: list[list[str]]) -> str:
    return "\n".join(
        ["| " + " | ".join(intestazione) + " |", "|" + " --- |" * len(intestazione)]
        + ["| " + " | ".join(k.cella(str(c)) for c in r) + " |" for r in righe]
    )


def tabella_criteri(elenco: list[dict], esiti: dict[str, dict]) -> str:
    return tabella(["ID", "Criterio", "Stato", "Sev.", "Evidenza / Nota"], [
        [c["id"], c["titolo"], esiti[c["id"]]["stato"], c["severita"], esiti[c["id"]]["evidenza"]]
        for c in elenco
    ])


# --- operazioni -------------------------------------------------------------

def elenco(a, manuale: Path) -> int:
    voci = [leggi_verifica(manuale, c) for c in capitoli(manuale)]
    for v in voci:
        v.pop("criteri", None)
    mancanti = [v["capitolo"] for v in voci if v["verifica"] != "aggiornata"]
    report = ultimo_report(manuale)
    print(json.dumps({
        "processo": processo_del_manuale(manuale),
        "vincolante": vincolante(manuale),
        "criteri_capitolo": [c["id"] for c in criteri(manuale) if c["ambito"] == "capitolo"],
        "criteri_manuale": [c["id"] for c in criteri(manuale) if c["ambito"] == "manuale"],
        "capitoli": voci,
        "da_verificare": mancanti,
        "revisione": {
            "report": report.relative_to(manuale).as_posix() if report else None,
            "ostacoli": ostacoli_pubblicazione(manuale),
        },
    }, ensure_ascii=False, indent=2))
    return 2 if mancanti else 0


def registra(a, manuale: Path) -> int:
    rif = a.capitolo.strip().strip("/")
    tutti = {c.relative_to(manuale).as_posix(): c for c in capitoli(manuale)}
    if rif not in tutti:
        raise k.ErroreKit(f"capitolo {rif!r} non trovato (capitoli: {', '.join(tutti) or 'nessuno'})")
    capitolo = tutti[rif]
    attesi = [c for c in criteri(manuale) if c["ambito"] == "capitolo"]
    esiti = valida_criteri(carica_dati(a.dati), attesi)
    simbolo = verdetto([(c["severita"], esiti[c["id"]]["stato"]) for c in attesi])
    percorso = file_verifica(manuale, capitolo)
    rilievi = [f"{c['id']} {esiti[c['id']]['stato']}" for c in attesi
               if esiti[c["id"]]["stato"] not in ("✅", "⚪")]
    imp = impronta(capitolo)
    storico = sezione(k.leggi(percorso), "Storico")
    storico.append([k.oggi(), simbolo, ", ".join(rilievi) or "nessuno", imp])
    nome = titolo(separa(capitolo.read_text(encoding="utf-8"))[1]) or capitolo.stem
    testo = (
        f"---\ncapitolo: {rif}\ndata: {k.oggi()}\nverdetto: {simbolo}\nimpronta: {imp}\n---\n\n"
        f"# Verifica di conformità — {nome}\n\n"
        "> Scritta da `kit/tools/conformita.py` (procedura `verifica-conformita`):\n"
        "> non modificare a mano. È la base della revisione di conformità.\n\n"
        f"**Verdetto:** {VERDETTI[simbolo]}\n\n"
        f"## Criteri\n\n{tabella_criteri(attesi, esiti)}\n\n"
        f"## Storico\n\n{tabella(['Data', 'Verdetto', 'Rilievi', 'Impronta'], storico)}\n"
    )
    if not a.dry_run:
        percorso.parent.mkdir(parents=True, exist_ok=True)
        percorso.write_text(testo, encoding="utf-8")
    print(json.dumps({
        "capitolo": rif, "verdetto": VERDETTI[simbolo], "rilievi": rilievi,
        "file": percorso.relative_to(manuale).as_posix(), "dry_run": a.dry_run,
    }, ensure_ascii=False, indent=2))
    return 0


def aggrega(attesi: list[dict], verifiche: list[dict]) -> dict[str, dict]:
    """Per ogni criterio di capitolo lo stato più severo fra i capitoli."""
    esiti = {}
    for c in attesi:
        stati = [v["criteri"].get(c["id"], "❔") for v in verifiche]
        peggiore = min(stati, key=STATI.index)
        note = [f"{v['capitolo']}: {r['stato']} {r['evidenza']}"
                for v in verifiche for r in v["rilievi"] if r["id"] == c["id"]]
        esiti[c["id"]] = {
            "stato": peggiore,
            "evidenza": "; ".join(note) or f"nessun rilievo nelle verifiche di {len(verifiche)} capitoli",
        }
    return esiti


def revisione(a, manuale: Path) -> int:
    file_capitoli = capitoli(manuale)
    if not file_capitoli:
        raise k.ErroreKit("nessun capitolo nelle cartelle 01..05: niente da revisionare")
    mancanti = da_verificare(manuale)
    if mancanti:
        raise DatiNonValidi([f"{c}: manca una verifica di conformità aggiornata" for c in mancanti])
    tutti = criteri(manuale)
    dati = carica_dati(a.dati)
    di_manuale = [c for c in tutti if c["ambito"] == "manuale"]
    esiti = dict(valida_criteri(dati, di_manuale))
    verifiche = [leggi_verifica(manuale, c) for c in file_capitoli]
    esiti.update(aggrega([c for c in tutti if c["ambito"] == "capitolo"], verifiche))

    errori = []
    bloccanti = [c["id"] for c in tutti if c["severita"] == "🚧" and esiti[c["id"]]["stato"] in "🔴❔"]
    difetti = dati.get("difetti") or []
    campi = ("id", "descrizione", "azione", "responsabile")
    if not isinstance(difetti, list) or not all(
        isinstance(d, dict) and all(str(d.get(c) or "").strip() for c in campi) for d in difetti
    ):
        errori.append(f"difetti: ogni voce richiede {', '.join(campi)}")
        difetti = []
    coperti = {d["id"] for d in difetti}
    errori += [f"difetti: manca {i} ({esiti[i]['stato']} su criterio bloccante)"
               for i in bloccanti if i not in coperti]
    errori += [f"difetti: {i} non è un 🔴/❔ su criterio bloccante" for i in sorted(coperti - set(bloccanti))]
    if not str(dati.get("sintesi") or "").strip():
        errori.append("manca la sintesi")
    raccomandazioni = dati.get("raccomandazioni") or []
    if not isinstance(raccomandazioni, list):
        errori.append("raccomandazioni: attesa una lista")
    traccia = dati.get("tracciabilita")
    traccia = traccia if isinstance(traccia, dict) else {}
    voci_traccia = ("confermato", "dedotto", "da_verificare", "confidenza")
    errori += [f"tracciabilita: manca {c}" for c in voci_traccia if not str(traccia.get(c) or "").strip()]
    if errori:
        raise DatiNonValidi(errori)

    fm = k.frontmatter(k.leggi(k.file_stato(manuale)))
    simbolo = verdetto([(c["severita"], esiti[c["id"]]["stato"]) for c in tutti])
    per_asse = {x: [c for c in tutti if c["id"].startswith(x)] for x in "ABC"}
    valori = {
        **{c: k.valore(fm.get(c)) for c in ("prodotto", "manuale", "versione")},
        "percorso": manuale.relative_to(a.radice.resolve()).as_posix() + "/",
        "processo": processo_del_manuale(manuale),
        "data": k.oggi(), "simbolo": simbolo, "verdetto": VERDETTI[simbolo],
        "impronta": impronta_manuale(manuale),
        "sintesi": str(dati["sintesi"]).strip(),
        "difetti": "\n".join(
            f"- **[{d['id']}]** {d['descrizione']} → **Azione:** {d['azione']} · "
            f"**Responsabile:** {d['responsabile']}" for d in difetti
        ) or "Nessun difetto bloccante rilevato.",
        "capitoli": tabella(["Capitolo", "Data", "Verdetto", "Verifica"],
                            [[v["capitolo"], v["data"], v["verdetto"], f"`{v['file']}`"] for v in verifiche]),
        "raccomandazioni": "\n".join(f"- {r}" for r in raccomandazioni) or "Nessuna.",
        **{c: str(traccia[c]).strip() for c in voci_traccia},
    }
    for asse, elenco_criteri in per_asse.items():
        valori[f"asse_{asse.lower()}"] = tabella_criteri(elenco_criteri, esiti)
        valori[f"livello_{asse.lower()}"] = livello(
            [(c["severita"], esiti[c["id"]]["stato"]) for c in elenco_criteri])
    modello = (k.KIT / "template" / "report-conformita.md").read_text(encoding="utf-8")
    testo = re.sub(r"\{\{(\w+)\}\}", lambda m: valori[m.group(1)], modello)

    base = f"{k.oggi()}-revisione-di-conformita"
    percorso, n = manuale / CARTELLA / f"{base}.md", 1
    while percorso.exists():
        n += 1
        percorso = manuale / CARTELLA / f"{base}-v{n}.md"
    if not a.dry_run:
        percorso.parent.mkdir(parents=True, exist_ok=True)
        percorso.write_text(testo, encoding="utf-8")
    print(json.dumps({
        "verdetto": VERDETTI[simbolo], "difetti": bloccanti,
        "livelli": {x: valori[f"livello_{x.lower()}"] for x in "ABC"},
        "file": percorso.relative_to(manuale).as_posix(), "dry_run": a.dry_run,
    }, ensure_ascii=False, indent=2))
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    comuni = argparse.ArgumentParser(add_help=False)
    comuni.add_argument("--radice", type=Path, default=Path.cwd())
    comuni.add_argument("--manuale", required=True, help="<prodotto>/<manuale>/<versione>")
    comuni.add_argument("--dry-run", action="store_true")
    sub = parser.add_subparsers(dest="operazione", required=True)

    p = sub.add_parser("elenco", parents=[comuni], help="stato delle verifiche dei capitoli")
    p.set_defaults(funzione=elenco)
    p = sub.add_parser("registra", parents=[comuni], help="registra la verifica di un capitolo")
    p.add_argument("--capitolo", required=True, help="percorso dentro il manuale")
    p.add_argument("--dati", required=True, help="file JSON con gli esiti, o - per standard input")
    p.set_defaults(funzione=registra)
    p = sub.add_parser("revisione", parents=[comuni], help="report della revisione di conformità")
    p.add_argument("--dati", required=True, help="file JSON con gli esiti, o - per standard input")
    p.set_defaults(funzione=revisione)

    a = parser.parse_args()
    try:
        return a.funzione(a, k.risolvi_manuale(a.radice.resolve(), a.manuale))
    except DatiNonValidi as e:
        print(json.dumps({"errori": e.errori}, ensure_ascii=False, indent=2))
        return 2
    except k.ErroreKit as e:
        print(f"errore: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
