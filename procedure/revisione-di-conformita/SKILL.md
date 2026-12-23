---
name: revisione-di-conformita
description: Fase 4.5 del processo dei manuali tecnici PagoPA — a revisioni e approvazioni concluse e prima della pubblicazione in produzione, produce il report finale di conformità a partire dalle verifiche già registrate sui capitoli, aggiunge i criteri di processo HITL e calcola il verdetto. Non corregge il manuale. Usare su richiesta esplicita, prima di pubblicato-in-prod.
---

# Revisione di conformità — Fase 4.5

Tira le somme del ciclo: raccoglie le **verifiche di conformità** registrate a
ogni redazione (procedura `verifica-conformita`), vi aggiunge i criteri che si
giudicano solo sul manuale intero e scrive il report in
`_lavorazione/conformita/`. Sta **dopo** tutte le revisioni e le approvazioni e
**prima** della pubblicazione: senza un verdetto ✅ o 🟡 il manuale non si
pubblica. Non modifica i capitoli né i sorgenti.

Dove la harness lo permette, conviene eseguirla in un contesto separato da
quello che ha scritto il manuale (un agente o una sessione nuova).

## Input

- **Il manuale**, nella forma `<prodotto>/<manuale>/<versione>`: indicato
  dall'utente o già stabilito nella conversazione. Se non è chiaro, elenca i
  candidati e chiedi quale.

## Precondizioni

1. **Richiesta esplicita.** Se la procedura si è attivata da sola, chiedi
   conferma.
2. **Revisioni e approvazioni concluse.** Il manuale è `in-revisione` e, secondo
   lo stato dei ticket, sono conclusi la revisione editoriale e di piattaforma
   (19), le approvazioni esterne se dichiarate (20.k) e l'approvazione finale
   (21):

   ```
   python3 kit/tools/stato.py --manuale <…>
   ```

   Se manca qualcosa, dillo e fermati: la revisione sarebbe prematura. Se
   l'utente vuole comunque un report intermedio, procedi e valuta 🔴 o ❔ i
   criteri corrispondenti (C7, C10): il verdetto non consentirà la
   pubblicazione.
3. **Verifiche aggiornate su tutti i capitoli:**

   ```
   python3 kit/tools/conformita.py elenco --manuale <…>
   ```

   Se `da_verificare` non è vuoto, esegui prima la procedura
   `verifica-conformita` su quei capitoli.

## Cosa fare

1. **Leggi le verifiche** in `_lavorazione/conformita/verifiche/` e la griglia
   `kit/knowledge/processo/griglia-conformita.md`. I criteri di capitolo degli
   assi A e B **non si rivalutano**: valgono gli esiti registrati, che il tool
   aggrega prendendo per ogni criterio lo stato più severo.
2. **Valuta i criteri di manuale** (`criteri_manuale`: A1 e l'asse C) con stato
   ed evidenza citabile:
   - incrocia frontmatter di `stato-manuale.md`, «Ciclo di vita» e «Registro
     iterazioni» con gli artefatti reali e con l'esito del tool `stato`;
   - C10: senza enti dichiarati vale ⚪, non è una lacuna;
   - **nuova versione** (`evoluzione_da` valorizzato): i capitoli non toccati
     sono ereditati per scelta; verifica che la decisione sia registrata;
   - ciò che non è verificabile senza input umano (es. il «visto si stampi» non
     annotato) è **❔**, non ✅. Nel dubbio, lo stato più severo, motivato.
3. **Scrivi il report** passando al tool i criteri di manuale, la sintesi, i
   difetti (uno per ogni 🔴/❔ su criterio 🚧, compresi quelli dei capitoli, con
   azione e attore RACI responsabile), le raccomandazioni e la tracciabilità
   della valutazione. Il formato del JSON è nell'intestazione del tool:

   ```
   python3 kit/tools/conformita.py revisione --manuale <…> --dati <file.json o ->
   ```

   Livelli e verdetto li calcola il tool. Esito `2` → correggi gli `errori` e
   ripeti. Non modificare il report a mano.
4. **Richiama il report nel «Ciclo di vita»:**

   ```
   python3 kit/tools/registra.py ciclo --manuale <…> \
       --evento "Revisione di conformità: <verdetto>" \
       --nota "_lavorazione/conformita/<file>"
   ```

## Al termine

Riporta il **verdetto**, i difetti in sintesi e il percorso del report.

- **✅ o 🟡** → il manuale si può pubblicare (ticket 24, a cura del TDPM); poi
  l'avvenuta pubblicazione si attesta con la procedura `pubblicato-in-prod`. I
  rilievi 🟡 alimentano la manutenzione (F5).
- **🔴** → **non si pubblica**. Serve la remediation (ticket 23,
  `kit/tools/ticket.py prossimo --includi 23`): SME per l'accuratezza tecnica,
  HTV e AI per le correzioni editoriali, TDPM per gli standard. I capitoli
  corretti si riverificano e la revisione si ripete. Se le correzioni cambiano
  contenuti già approvati, le approvazioni (20.k, 21) vanno rinnovate.

Il report vale per i contenuti su cui è stato fatto: se un capitolo cambia dopo,
la revisione va ripetuta. **Non correggere il manuale**: attendi istruzioni.

## Manuali con processo 1.0

Se `stato-manuale.md` dichiara `processo: "1.0"`, i passaggi del manuale sono
quelli della sua versione: la valutazione (nell'elenco dei ticket
`valuta-conformita`, ticket 24) si fa **dopo** la pubblicazione, con stato atteso
`pubblicato-in-prod`; un verdetto 🔴 non ritira il manuale e apre la remediation
con il ticket 25. Il resto della procedura è identico.
