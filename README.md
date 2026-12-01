# Seconda Repubblica Tracker

Chi ha cambiato casacca in Parlamento fra il 1994 e il 2013, e quante volte.
Cinque legislature, dalla XII alla XVI, 2.763 persone, 1.403 cambi di gruppo.

**https://secondarepubblica.it/**

Un file HTML solo, coi dati dentro. Si apre col doppio clic dal disco.

## Le fonti

| | endpoint | note |
|---|---|---|
| Camera | `dati.camera.it/sparql` | i gruppi, con la sigla ufficiale e le date |
| Senato | `dati.senato.it/sparql` | non interrogabile dal browser (niente CORS) |
| Wikidata | `query.wikidata.org/sparql` | foto, voci di Wikipedia, cariche di governo |

**L'elenco di chi ha seduto in Parlamento lo danno le Camere.** Wikidata serve
per il contorno: da sola non lega i senatori a vita a nessuna legislatura, e
attribuisce meno mandati di quanti ne risultino ai registri.

## Che cosa conta come cambio di casacca

Due iscrizioni consecutive a gruppi diversi, con due eccezioni:

1. **Il gruppo ha solo cambiato nome.** Non serve nemmeno accorgersene: il
   registro della Camera tiene l'identità del gruppo separata dal suo nome, e
   *Iniziativa Responsabile* e *Popolo e Territorio* risultano lo stesso gruppo.
2. **Fra una legislatura e l'altra, il partito d'arrivo è erede di quello di
   partenza** (`data/partiti.json`). Chi passa dai DS al PD non ha cambiato
   casacca: si è mosso il partito. Quando un partito si spacca, sono eredi
   entrambi i tronconi.

Le successioni valgono **solo** fra una legislatura e l'altra: dentro una
legislatura ogni spostamento è una scelta. Il passaggio al gruppo misto conta
sempre.

## Come si usa

```bash
python scripts/scarica_elenco.py --fresco
python scripts/costruisci_mappa_partiti.py
python scripts/genera_sito.py
```

Escono due cose. `sito/index.html` è il sito in un file solo, coi dati
dentro: si apre col doppio clic dal disco. `pubblica/` è quello che va online:
lo stesso Windows 95, ma con una pagina per ogni finestra
(`/onorevole/clemente-mastella/`, `/partito/udeur/`, `/cestino/`), ognuna con
titolo e descrizione suoi, più `sitemap.xml` e `robots.txt`. Serve a Google,
che la parte dell'indirizzo dopo il cancelletto la ignora: col file solo, per
lui il sito era una pagina sola. I vecchi link col cancelletto funzionano
ancora. Senza `--fresco` le risposte restano in cache dodici ore.

| script | cosa fa |
|---|---|
| `wd.py` `camera.py` `senato.py` | parlano con le tre fonti |
| `scarica_elenco.py` | costruisce `data/elenco.json` |
| `costruisci_mappa_partiti.py` | dai 135 nomi di gruppo ai 34 partiti |
| `casacche.py` | il conto dei cambi, con le successioni |
| `genera_sito.py` | compatta i dati e li inietta in `modello.html` |
| `pagine_statiche.py` | scompone il sito in una pagina per finestra, in `pubblica/` |
| `novita.py` | dice al lavoro notturno se è cambiato qualcosa di vero |
| `verifica_viventi.py` | chiede conto ai registri di chi risulta vivo |

## Il peso dei file e l'indirizzo del sito

Google legge solo i primi 2 MB di ogni file, quindi in `pubblica/` il
programma (`programma.js`) non porta i dati: stanno in `dati-base/` (un file
`base.json` e le persone a pezzi), che il programma scarica appena parte. Se un
file non arriva resta il testo vero della pagina. La costruzione si ferma se
`programma.js` supera 2.000.000 byte o un file di `dati-base/` supera 1.500.000
(limiti in `pagine_statiche.py`, da non alzare). Il file unico `sito/index.html`
ha ancora i dati dentro.

Due variabili d'ambiente, entrambe lette da `pagine_statiche.py`:

- `DOMINIO`, il dominio del sito senza `https://` (predefinito
  `secondarepubblica.it`): canonici, mappa del sito, `robots.txt`, dati
  strutturati e controllo del dominio per i contatori escono da qui;
- `NOINDEX=1`, la modalità «vecchio indirizzo»: ogni pagina HTML porta
  `<meta name="robots" content="noindex">`, non si scrive `sitemap.xml` e
  `robots.txt` non la nomina (spenta se la variabile manca o e' vuota).

```bash
DOMINIO=nuovo-nome.it python scripts/genera_sito.py
NOINDEX=1 python scripts/genera_sito.py
```

## Le reti di sicurezza

- Istantanee dei registri versionate in `data/registri/`: se un endpoint tace,
  si usa l'ultima copia buona invece del vuoto.
- Soglia dell'80%: una fonte che torna con meno dell'80% delle voci note è un
  guasto travestito da successo.
- `novita.py` fallisce se più di tre persone tornerebbero in vita, e blocca la
  pubblicazione.
- Il file `data/esclusi.json` porta la ragione scritta di ogni esclusione.

## Correzioni

davide.caniatti@gmail.com

## Licenza

Tre parti, tre licenze diverse, scritte per esteso in [LICENSE](LICENSE):

- il **codice** in `scripts/` e `.github/`, tutti i diritti riservati: si
  guarda ma non si copia né si riusa senza permesso scritto;
- i **contenuti scritti a mano** — condanne, distintivi, fatti esteri, elezioni,
  segretari, mappa dei partiti, testi del sito — CC BY 4.0, cioè riusabili
  citando la fonte: *Seconda Repubblica Tracker, Davide Caniatti*;
- i **dati parlamentari**, che non sono miei: restano di Camera (CC BY 4.0),
  Senato (CC BY 3.0) e Wikidata (CC0), e chi li riusa risponde a quelle.

Le fotografie hanno ognuna la licenza sua, sulla pagina del file di Wikimedia
Commons: non sono ricaricate qui, sono richiamate all'origine.
