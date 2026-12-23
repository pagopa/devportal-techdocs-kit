---
name: verifica-conformita
description: Verifica un capitolo appena redatto o rigenerato di un manuale tecnico PagoPA contro la griglia di conformità (framework TechDocs, editoriale e veridicità) e ne registra l'esito. Va eseguita automaticamente, senza attendere una richiesta, subito dopo ogni redazione e prima di esportare in HTML; non sostituisce la revisione-di-conformita finale.
---

# Verifica conformità di un capitolo

Valuta **un capitolo** sui criteri della griglia che riguardano il testo e
registra l'esito in `_lavorazione/conformita/verifiche/`. Le verifiche
registrate sono la base della procedura `revisione-di-conformita`, che chiude il
ciclo prima della pubblicazione.

**Parte da sola**: è l'ultimo passo di ogni redazione (procedura `redigi`), non
una fase da farsi autorizzare. La stessa cosa vale per i capitoli che risultano
senza verifica aggiornata prima di un'esportazione.

Dove la harness lo permette, conviene eseguirla in un contesto separato da
quello che ha scritto il capitolo: la valutazione guadagna indipendenza.

## Input

- **Il manuale**, nella forma `<prodotto>/<manuale>/<versione>`, e **il
  capitolo**: quelli della redazione appena conclusa. Se la procedura è chiesta
  a parte, senza indicare un capitolo, si verificano tutti quelli da verificare.

## Precondizioni

1. Il capitolo esiste in `01..05`.
2. Individua i capitoli da verificare:

   ```
   python3 kit/tools/conformita.py elenco --manuale <…>
   ```

   `da_verificare` elenca quelli con verifica `assente` o `superata` (il testo è
   cambiato dopo l'ultima verifica). Un capitolo con verifica `aggiornata` non si
   riverifica, salvo richiesta.

## Cosa fare

Per ogni capitolo da verificare:

1. **Rileggi il capitolo dal file**, non dalla memoria di averlo scritto, con
   `kit/knowledge/processo/griglia-conformita.md` (criteri, scala di stato), le
   regole di `kit/knowledge/01-manuale-editoriale.md` e
   `kit/knowledge/02-framework-techdocs.md`, e le fonti: `_sorgenti/`, risposte
   alla gap analysis, `_lavorazione/decisioni-sme/` e il blocco di
   tracciabilità in `_lavorazione/redazione/`.
2. **Valuta ogni criterio** elencato in `criteri_capitolo` con uno stato
   (✅ 🟡 🔴 ⚪ ❔) e un'**evidenza** citabile, anche per i ✅:
   - **B4, B6** — confronta endpoint, parametri, codici e valori con le fonti,
     tutti e non a campione. Un elemento non rintracciabile è 🔴;
   - **B5** — cerca `[Da verificare]`. Un punto aperto marcato nel formato
     standard e tracciato è 🟡 finché il manuale è in lavorazione; presentato
     come fatto è 🔴;
   - nel dubbio fra due stati, il più severo, motivato.
3. **Registra** gli esiti, passando il JSON da standard input o da un file
   temporaneo:

   ```
   python3 kit/tools/conformita.py registra --manuale <…> \
       --capitolo "<sezione>/<file>.md" --dati - <<'JSON'
   {"criteri": {"A2": {"stato": "✅", "evidenza": "…"}, "…": {}}}
   JSON
   ```

   Il verdetto lo calcola il tool. Esito `2` → dati incompleti: correggi gli
   `errori` indicati e ripeti. Non scrivere a mano il file di verifica.
4. **Se ci sono rilievi:**
   - **la verifica segue una redazione** e il rilievo si corregge con le fonti
     già disponibili (naming, template, forma, link al posto di copie): correggi
     il capitolo e ripeti la verifica, **una volta sola**. I rilievi che restano
     si riportano all'utente;
   - **serve un'informazione o una decisione** (fonte mancante, scelta tecnica):
     non inventare e non togliere il contenuto per far passare il criterio.
     Lascia il rilievo registrato e riportalo, con chi può scioglierlo;
   - **capitolo non appena redatto** in questa conversazione (ereditato, o
     modificato da altri): non correggerlo, riporta i rilievi.

## Al termine

Riporta per ogni capitolo **verdetto** e rilievi, in breve, con le eventuali
correzioni fatte. Un verdetto 🔴 non impedisce di proseguire la redazione o di
esportare la copia di lavoro, ma va sanato prima della revisione di conformità.
Poi fermati: la verifica automatica **non** autorizza il capitolo né la fase
successiva.
