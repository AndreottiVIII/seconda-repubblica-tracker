# -*- coding: utf-8 -*-
"""Il sito scomposto in una pagina per finestra, perche' Google lo trovi.

Il Windows 95 e' una pagina sola che apre finestre, e per Google era proprio
questo: una pagina. Le schede stavano dopo un cancelletto
(secondarepubblica.it/#persona/Q1394911), e quella parte dell'indirizzo lui la
ignora. Chi cercava "Clemente Mastella" non arrivava qui.

Qui ogni finestra che vale la pena trovare diventa un file vero, con il suo
indirizzo, il suo titolo e la sua descrizione:

    /onorevole/clemente-mastella/index.html
    /partito/udeur/index.html
    /cestino/index.html

A vista non cambia niente. Ogni file contiene la stessa scrivania e chiama lo
stesso programma, che sta in un file a parte (programma.js) e il browser
scarica una volta sola: e' lui a leggere l'indirizzo e ad aprire la finestra
giusta. Lo stesso schema di primarepubblica.net, che l'ha fatto per primo.

Tutto finisce in pubblica/, che e' la cartella che il lavoro notturno
pubblica. sito/index.html resta com'era: il file solo, coi dati dentro, che
si apre col doppio clic dal disco.
"""
import hashlib
import html
import json
import os
import re
import shutil
import unicodedata

import testo_statico

SITO = 'Seconda Repubblica Tracker'

# Il dominio sta qui, in un punto solo. Il predefinito e' quello di oggi; per
# costruire il sito su un altro indirizzo basta la variabile d'ambiente DOMINIO
# (per esempio DOMINIO=nuovo-nome.it, senza https:// e senza barra finale). Da
# qui escono i canonici, la mappa del sito, og:url, i dati strutturati,
# robots.txt e il controllo del dominio negli script della scrivania
# (modello.html: %%DOMINIO%% e %%DOMINIO_RE%%, sostituiti da dominio_nel_modello).
DOMINIO_PREDEFINITO = 'secondarepubblica.net'
DOMINIO = (os.environ.get('DOMINIO') or DOMINIO_PREDEFINITO).strip().lower()
if not re.fullmatch(r'[a-z0-9]([a-z0-9-]*[a-z0-9])?(\.[a-z0-9]([a-z0-9-]*[a-z0-9])?)+', DOMINIO):
    raise SystemExit("DOMINIO non e' un nome di dominio (niente https://, niente barre): %r" % DOMINIO)
INDIRIZZO = 'https://' + DOMINIO

# Modalita' "vecchio indirizzo": con NOINDEX=1 ogni pagina HTML porta
# <meta name="robots" content="noindex"> e Google non la tiene nell'indice.
# Il resto non cambia, tranne che non si scrive sitemap.xml e robots.txt non la
# nomina; robots.txt resta aperto: se vietasse la lettura, Google non vedrebbe
# nemmeno il noindex. Spenta se la variabile manca, e' vuota o e' 0.
NOINDEX = (os.environ.get('NOINDEX') or '').strip().lower() in ('1', 'true', 'si', 'yes')


def dominio_nel_modello(testo):
    """Il dominio dentro il modello: il nome e la sua forma per le espressioni
    regolari (modello.html, contatore e consenso Analytics)."""
    return (testo.replace('%%DOMINIO_RE%%', DOMINIO.replace('.', '\\.'))
                 .replace('%%DOMINIO%%', DOMINIO))


# Finestre che esistono ma che a chi cerca non servono: strumenti, non
# contenuti. Hanno la loro pagina, perche' un link deve funzionare, ma Google
# non le mostri.
FUORI_DAI_MOTORI = {'trova', 'aggiorna', 'confronta', 'esegui', 'errore'}

# Le schede che Google vede, per ora solo quelle dei piu' noti (letture della
# voce su Wikipedia, scripts/notorieta.py). Nell'ottobre 2026 Google ha letto
# tremila pagine vuote e ha giudicato il sito scarso: gli si fanno rileggere
# prima le schede migliori, e le altre si riaprono a blocchi quando queste
# entrano. Le schede escluse restano online come prima. None: tutte su Google.
SCHEDE_SU_GOOGLE = None
NOTORIETA = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'data', 'notorieta.json')

# L'icona come file vero. Quella incorporata nella pagina (data:) al browser
# basta, ma Google nei risultati di ricerca la ignora e mette il mappamondo
# grigio: vuole un indirizzo da scaricare, e una misura multipla di 48 pixel.
# Solo nelle pagine pubblicate: dal disco /favicon.ico non porta da nessuna
# parte, e li' resta l'icona incorporata.
# Indirizzi completi, come su primarepubblica.net: Google li legge senza dubbi.
ICONE = '\n'.join([
    '<link rel="icon" href="%s/favicon.ico" sizes="48x48">' % INDIRIZZO,
    '<link rel="icon" type="image/png" sizes="96x96" href="%s/favicon-96.png">' % INDIRIZZO,
    '<link rel="icon" type="image/png" sizes="192x192" href="%s/favicon-192.png">' % INDIRIZZO,
    '<link rel="apple-touch-icon" href="%s/apple-touch-icon.png">' % INDIRIZZO,
])
FILE_ICONE = ('favicon.ico', 'favicon-96.png', 'favicon-192.png', 'apple-touch-icon.png')
DATE_PAGINE = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'data', 'date_pagine.json')


def scheggia(testo):
    """'Clemente Mastella' -> 'clemente-mastella'. La stessa riduzione la fa
    la scrivania quando legge l'indirizzo: devono coincidere."""
    t = unicodedata.normalize('NFD', str(testo).lower())
    t = ''.join(c for c in t if not unicodedata.combining(c))
    return re.sub(r'[^a-z0-9]+', '-', t).strip('-')


def assegna_schegge(persone):
    """Il pezzo d'indirizzo di ogni scheda: il nome, e l'anno di nascita solo
    per gli omonimi. Se anche l'anno coincide, il codice della scheda."""
    gruppi = {}
    for p in persone:
        nome = re.sub(r'\s*\([^)]*\)', '', p['n'])
        gruppi.setdefault(scheggia(nome) or p['q'].lower(), []).append(p)
    for base, gente in gruppi.items():
        if len(gente) == 1:
            gente[0]['u'] = base
            continue
        anni = {}
        for p in gente:
            anni.setdefault((p.get('b') or '')[:4], []).append(p)
        for a, stessi in anni.items():
            for p in stessi:
                if a and len(stessi) == 1:
                    p['u'] = '%s-%s' % (base, a)
                else:
                    p['u'] = '%s-%s' % (base, p['q'].lower())


def migliaia(n):
    return format(n, ',').replace(',', '.')


def elenco_parole(cose):
    cose = list(cose)
    if len(cose) <= 1:
        return ''.join(cose)
    return ', '.join(cose[:-1]) + ' e ' + cose[-1]


# ------------------------------------------------------------ le schede

def titolo_scheda(p):
    """Neutro, e uguale a titoloScheda() nella scrivania."""
    a = (p.get('b') or '')[:4]
    return p['n'] + (' (%s)' % a if a else '')


def descrizione_scheda(p, partiti):
    """Una riga di fatti, senza aggettivi: anni, dove ha seduto, quante volte
    ha cambiato casacca, in quali governi. Niente maschili e femminili: si
    scrive 'alla Camera', non 'deputato'."""
    nascita = (p.get('b') or '')[:4]
    morte = (p.get('d') or '')[:4]
    if p['s'] == 2:
        anagrafe = '%s (%s–%s).' % (p['n'], nascita or '?', morte or '?')
    else:
        anagrafe = '%s%s.' % (p['n'], ' (%s)' % nascita if nascita else '')

    rami = {x[4] for x in p.get('g') or []}
    dove = ('alla Camera e al Senato' if rami >= {'C', 'S'}
            else 'al Senato' if 'S' in rami else 'alla Camera')
    leg = p.get('m') or []
    if p.get('x') or not leg:
        seggio = 'Mai in Parlamento fra il 1994 e il 2013.'
    elif len(leg) == 1:
        seggio = 'Ha seduto %s nella %s legislatura.' % (dove, leg[0])
    else:
        seggio = 'Ha seduto %s in %d legislature, dalla %s alla %s.' % (
            dove, len(leg), leg[0], leg[-1])
    if p.get('v'):
        seggio += ' Seggio a vita in Senato.'

    frasi = [anagrafe + ' ' + seggio]
    if p.get('g'):
        c = p.get('c', 0)
        frasi.append('Nessun cambio di casacca.' if c == 0
                     else 'Un cambio di casacca.' if c == 1
                     else '%d cambi di casacca.' % c)
    gv = p.get('gv') or []
    if gv:
        frasi.append(('Nel governo %s.' if len(gv) == 1 else 'Nei governi %s.')
                     % elenco_parole(gv))
    visti = []
    for x in p.get('g') or []:
        if x[1] not in ('?', 'MISTO') and x[1] not in visti:
            visti.append(x[1])
    if visti:
        nomi = [partiti.get(c, {}).get('nome', c) for c in visti]
        if len(nomi) > 4:
            nomi = nomi[:4] + ['altri']
        frasi.append(('Gruppo: %s.' if len(nomi) == 1 else 'Gruppi: %s.')
                     % elenco_parole(nomi))

    # Google taglia attorno ai 160 caratteri: si aggiungono frasi intere
    # finche' ci stanno, e la prima c'e' sempre.
    testo = frasi[0]
    for f in frasi[1:]:
        if len(testo) + 1 + len(f) > 165:
            break
        testo += ' ' + f
    return testo


# ------------------------------------------------------------ le pagine

def pagine(dati):
    """Tutte le pagine da scrivere: (indirizzo, chiave della finestra, titolo
    senza il nome del sito, descrizione, persona o None)."""
    P = dati['persone']
    partiti = dati['partiti']
    N = migliaia(len(P))
    con_gruppo = [p for p in P if p.get('g')]
    cambiati = sum(1 for p in con_gruppo if p['c'] > 0)
    almeno5 = sum(1 for p in con_gruppo if p['c'] >= 5)
    nel_misto = sum(1 for p in P if any(x[1] == 'MISTO' for x in p.get('g') or []))
    cond = (dati.get('condanne') or {}).get('voci', [])
    el = dati.get('elezioni') or {}
    mesi = (dati.get('spread') or {}).get('mesi') or []
    out = []

    def fissa(chiave, indirizzo, titolo, descrizione):
        out.append((indirizzo, chiave, titolo, descrizione, None))

    fissa('elenco', '/elenco/',
          'Tutti i parlamentari e i ministri della Seconda Repubblica',
          'L’elenco completo dei %s deputati, senatori e ministri dal 1994 al '
          '2013, per cognome, con legislature, partiti e cambi di casacca.' % N)
    fissa('classifiche', '/classifiche/',
          'Chi ha cambiato più volte casacca in Parlamento, 1994-2013',
          'La classifica dei cambi di casacca nella Seconda Repubblica: %d persone '
          'hanno cambiato partito almeno cinque volte, %s almeno una.'
          % (almeno5, migliaia(cambiati)))
    fissa('partiti', '/partiti/', 'I partiti della Seconda Repubblica in Parlamento',
          'I %d partiti passati per Camera e Senato dal 1994 al 2013, con quante '
          'persone ci sono passate e chi li ha guidati.' % len(partiti))
    fissa('albero', '/albero-dei-partiti/',
          'Albero dei partiti della Seconda Repubblica: chi discende da chi',
          'Scissioni, fusioni e confluenze dal 1994 al 2013, e perché passare a un '
          'partito erede non conta come cambio di casacca.')
    fissa('tempo', '/linea-del-tempo/', 'Linea del tempo dei partiti, 1994-2013',
          'Ogni partito dal primo all’ultimo giorno in cui qualcuno vi risulta '
          'iscritto in Parlamento, e quante persone ci sono passate.')
    fissa('misto', '/gruppo-misto/', 'Il gruppo misto nella Seconda Repubblica',
          'Ci sono passate %d persone fra il 1994 e il 2013: dopo i grandi partiti, '
          'la casacca più diffusa del periodo.' % nel_misto)
    fissa('famosi', '/hall-of-fame/',
          'Hall of fame: presidenti del Consiglio, delle Camere e ministri 1994-2013',
          'Chi fra il 1994 e il 2013 ha guidato un governo, presieduto una Camera o '
          'avuto un ministero, e quanti sono ancora vivi.')
    fissa('poltrone', '/le-poltrone/',
          'Le poltrone: chi ha avuto più incarichi fra Parlamento e governo',
          'Seggi in Parlamento e posti al governo, sommati: la classifica dei '
          'deputati, senatori e ministri della Seconda Repubblica.')
    fissa('responsabili', '/i-responsabili/',
          'I Responsabili: i gruppi nati dopo la sfiducia del dicembre 2010',
          'Iniziativa Responsabile e Popolo e Territorio: chi c’era, da quale gruppo '
          'arrivava e quando, nei mesi dopo il voto di sfiducia al governo Berlusconi IV.')
    fissa('governi', '/governi/', 'Gli undici governi della Seconda Repubblica',
          'Da Berlusconi I a Monti, dal maggio 1994 all’aprile 2013: i ministri di '
          'ogni governo, compresi quelli mai entrati in Parlamento.')
    if dati.get('fiducie'):
        fissa('fiducia', '/la-prima-fiducia/',
              'Le fiducie ai governi alla Camera, voto per voto e nome per nome',
              'I voti di fiducia alla Camera dal 2001 al 2012, con il governo e contro, e la prima '
              'fiducia a %s deputato per deputato.' % elenco_parole([f['g'] for f in dati['fiducie']]))
    fissa('flussi', '/dalla-lista-al-gruppo/',
          'Dalla lista al gruppo: con che lista si entra alla Camera, in che gruppo si finisce',
          'Legislatura per legislatura, dal 1994 al 2013: la lista con cui ogni deputato e\' stato '
          'eletto e il gruppo in cui ha finito la legislatura.')
    if dati.get('riassunto_voti'):
        fissa('voti', '/i-voti-alla-camera/',
              'I voti alla Camera dal 1996 al 2013: presenze, gruppi, votazioni strette e maggioranze battute',
              'Il riassunto delle votazioni elettroniche della Camera, legislatura per legislatura: '
              'presenza mese per mese, gruppi a confronto, le votazioni più strette e quelle perse dalla maggioranza.')
    if dati.get('collegi_sfide'):
        fissa('collegi', '/i-collegi/',
              'I collegi uninominali 1994-2001: le sfide più strette, i ripescati, i lontani da casa',
              'Camera e Senato nel 1994, 1996 e 2001: le sfide decise per pochi voti, chi ha perso il collegio '
              'ed è entrato lo stesso, chi ha vinto lontano dalla regione in cui è nato.')
    if dati.get('riassunto_senato'):
        fissa('votisenato', '/i-voti-al-senato/',
              'I voti al Senato dal 1996 al 2013: presenze, gruppi, votazioni più strette',
              'Il riassunto delle votazioni del Senato, legislatura per legislatura: presenza mese per mese, '
              'gruppi a confronto, le votazioni decise per pochi voti.')
    if dati.get('leggi_divise'):
        fissa('leggi', '/le-leggi-che-hanno-diviso/',
              'Le leggi che hanno diviso la Camera, 1996-2013: chi ha votato cosa',
              'Il voto finale su Bossi-Fini, lodo Alfano, legittimo impedimento, Fornero e altre leggi, deputato '
              'per deputato: come ha votato ogni gruppo e chi ha votato contro il proprio.')
    fissa('emiciclo', '/l-emiciclo/',
          'L’emiciclo: chi sedeva alla Camera e al Senato, giorno per giorno, dal 1994 al 2013',
          'Camera e Senato a semicerchio, legislatura per legislatura: i seggi di ogni partito '
          'all’inizio, alla fine e in ogni giorno di mezzo.')
    fissa('cadute', '/le-cadute/', 'Le cadute dei governi della Seconda Repubblica',
          'I governi finiti prima del tempo per un voto perso o un appoggio '
          'ritirato: come, quando, con quali numeri, e chi ha cambiato gruppo attorno.')
    fissa('cavaliere', '/il-cavaliere/',
          'Il Cavaliere: Silvio Berlusconi in Parlamento e al governo, 1994-2013',
          'Silvio Berlusconi nei dati di Camera e Senato: i suoi governi, i suoi '
          'partiti e chi ci è passato.')
    fissa('mubarak', '/la-nipote-di-mubarak/',
          'La nipote di Mubarak: il voto sul caso Ruby, nome per nome',
          'Il 5 aprile 2011 la Camera e il 14 settembre 2011 il Senato votano il '
          'conflitto di attribuzione sul caso Ruby. Al Senato, chi ha votato che cosa.')
    fissa('donne', '/le-donne/', 'Le donne in Parlamento, 1994-2013',
          'Quante sono le donne fra deputati, senatori e ministri della Seconda '
          'Repubblica, secondo i registri di Camera e Senato.')
    fissa('estero', '/fuori-dall-italia/',
          'Fuori dall’Italia: la circoscrizione Estero e i fatti internazionali',
          'I parlamentari eletti all’estero dal 2006, e i fatti fuori dai confini '
          'che hanno coinvolto i governi dal 1994 al 2013.')
    fissa('elezioni', '/elezioni/', 'Elezioni politiche e referendum dal 1994 al 2013',
          'Le %d elezioni politiche e i %d referendum della Seconda Repubblica: date, '
          'affluenza, legge elettorale, governo nato dopo.'
          % (len(el.get('politiche', [])), len(el.get('referendum', []))))
    fissa('statistiche', '/statistiche/',
          'Statistiche sui parlamentari della Seconda Repubblica',
          'Età, longevità, cambi di casacca, chi è subentrato e chi è uscito prima: '
          'i numeri dei %s deputati, senatori e ministri dal 1994 al 2013.' % N)
    if cond:
        fissa('cestino', '/cestino/',
              'Condanne definitive fra i parlamentari della Seconda Repubblica',
              '%d persone su %s hanno una condanna penale passata in giudicato, per '
              'un totale di %d sentenze.' % (len({v['qid'] for v in cond}), N, len(cond)))
    if mesi:
        da, a = mesi[0]['m'][:4], mesi[-1]['m'][:4]
        fissa('spread', '/spread/', 'Lo spread fra BTP e Bund dal %s al %s' % (da, a),
              'Il differenziale fra titoli di Stato italiani e tedeschi a dieci anni, '
              'mese per mese dal %s al %s, sui dati della Banca centrale europea.' % (da, a))
    fissa('metodo', '/metodo/', 'Il metodo: come si contano i cambi di casacca',
          'Da quali fonti vengono i dati, come si incrociano e quale regola decide '
          'quando un cambio di gruppo è un cambio di casacca.')
    fissa('leggimi', '/colofone/', 'Colofone: chi fa Seconda Repubblica Tracker',
          'Chi ha fatto il sito, da quali fonti vengono i dati, come segnalare un errore.')
    fissa('trova', '/trova/', 'Trova un parlamentare della Seconda Repubblica',
          'Cerca per nome fra i %s deputati, senatori e ministri.' % N)
    fissa('aggiorna', '/aggiorna/', 'Aggiorna', 'Ricontrolla adesso le fonti.')
    fissa('confronta', '/confronta/', 'Confronta due percorsi',
          'Due percorsi parlamentari affiancati.')
    fissa('esegui', '/esegui/', 'Esegui', 'Apre una scheda o un partito per nome.')
    fissa('errore', '/segnala-un-errore/', 'Segnala un errore',
          'Come segnalare un errore nei dati.')

    # i partiti
    for c, info in sorted(partiti.items()):
        gente = sum(1 for p in P if any(x[1] == c for x in p.get('g') or []))
        if not gente:
            continue
        nome = info.get('nome', c)
        fissa('partito/' + c, '/partito/%s/' % scheggia(c),
              '%s in Parlamento, 1994-2013' % nome,
              '%s: le %d persone passate per i suoi gruppi fra il 1994 e il 2013, da '
              'dove arrivavano, dove sono andate e chi lo ha guidato.' % (nome, gente))

    # gli elenchi che vale la pena trovare: i vivi, i morti, le legislature,
    # i governi. Gli altri filtri restano col cancelletto.
    vivi = sum(1 for p in P if p['s'] == 1)
    morti = sum(1 for p in P if p['s'] == 2)
    fissa('lista/stato:vivi', '/elenco/vivi/',
          'I parlamentari della Seconda Repubblica ancora vivi',
          'I %s deputati, senatori e ministri della Seconda Repubblica ancora in '
          'vita, su %s.' % (migliaia(vivi), N))
    fissa('lista/stato:morti', '/elenco/morti/',
          'I parlamentari della Seconda Repubblica che non ci sono più',
          'I %s deputati, senatori e ministri della Seconda Repubblica scomparsi, '
          'su %s.' % (migliaia(morti), N))
    for L in dati['legislature']:
        gente = sum(1 for p in P if L['n'] in p['m'])
        fissa('lista/mandato:' + L['n'], '/elenco/legislatura/%s/' % scheggia(L['n']),
              '%s legislatura (%s): deputati e senatori' % (L['n'], L['anni']),
              'Le %d persone che hanno seduto in Parlamento nella %s legislatura, '
              'dal %s al %s, con i gruppi e i cambi di casacca.'
              % (gente, L['n'], data_breve(L['da']), data_breve(L['a'])))
    governi = sorted({g for p in P for g in p.get('gv') or []})
    for g in governi:
        gente = sum(1 for p in P if g in (p.get('gv') or []))
        fissa('lista/governo:' + g, '/elenco/governo/%s/' % scheggia(g),
              'Governo %s: i ministri' % g,
              'Le %d persone che hanno fatto parte del governo %s, con il loro '
              'percorso in Parlamento.' % (gente, g))

    # Gli omonimi: ognuno ha l'anno di nascita nell'indirizzo, e all'indirizzo
    # col solo nome c'e' l'elenco di tutti quelli che si chiamano cosi'. Serve
    # anche a non rompere i link gia' girati: /onorevole/mario-pepe/ era una
    # scheda sola finche' non si e' scoperto che i Mario Pepe erano due.
    per_base = {}
    for p in P:
        base = scheggia(re.sub(r'\s*\([^)]*\)', '', p['n']))
        per_base.setdefault(base, []).append(p)
    for base, gente in sorted(per_base.items()):
        if len(gente) < 2 or any(p['u'] == base for p in gente):
            continue
        nome = re.sub(r'\s*\([^)]*\)', '', gente[0]['n'])
        anni = elenco_parole(sorted('%s' % (p.get('b') or '?')[:4] for p in gente))
        fissa('lista/cerca:' + nome, '/onorevole/%s/' % base,
              '%s: %d persone con questo nome' % (nome, len(gente)),
              'Nella Seconda Repubblica hanno seduto %d persone che si chiamano %s, '
              'nate nel %s. Le loro schede.' % (len(gente), nome, anni))

    for p in P:
        out.append(('/onorevole/%s/' % p['u'], 'persona/' + p['q'],
                    titolo_scheda(p), descrizione_scheda(p, partiti), p))
    return out


MESI = ['gennaio', 'febbraio', 'marzo', 'aprile', 'maggio', 'giugno', 'luglio',
        'agosto', 'settembre', 'ottobre', 'novembre', 'dicembre']


def data_breve(s):
    s = s.replace('-', '')
    return '%d %s %s' % (int(s[6:8]), MESI[int(s[4:6]) - 1], s[:4])


# ------------------------------------------------------------ la testa

def testa_casa(dati, descrizione):
    """La testa della pagina principale: indirizzo ufficiale, anteprima e dati
    strutturati. Questi ultimi dicono a Google che e' un archivio, chi lo cura
    e da quali fonti viene, e lo rendono trovabile nella ricerca di dataset."""
    autore = {'@type': 'Person', '@id': INDIRIZZO + '/#autore',
              'name': 'Davide Caniatti'}
    grafo = {
        '@context': 'https://schema.org',
        '@graph': [
            {'@type': 'WebSite', '@id': INDIRIZZO + '/#sito', 'url': INDIRIZZO + '/',
             'name': SITO, 'inLanguage': 'it-IT', 'author': {'@id': autore['@id']}},
            autore,
            {'@type': 'Dataset',
             'name': 'Parlamentari e ministri della Seconda Repubblica: i cambi di '
                     'gruppo parlamentare',
             'description': ('I %s deputati, senatori e ministri della Seconda '
                             'Repubblica italiana, dalla XII alla XVI legislatura '
                             '(1994-2013), con la storia datata dei gruppi '
                             'parlamentari, i governi, le date di nascita e di morte. '
                             'Si aggiorna ogni notte incrociando gli open data della '
                             'Camera dei deputati e del Senato con Wikidata.'
                             % migliaia(len(dati['persone']))),
             'url': INDIRIZZO + '/',
             'creator': {'@id': autore['@id']},
             'inLanguage': 'it-IT',
             'temporalCoverage': '1994-04-15/2013-03-14',
             'spatialCoverage': {'@type': 'Place', 'name': 'Italia'},
             'dateModified': data_iso(dati['generato']),
             'isBasedOn': ['https://dati.camera.it/', 'https://dati.senato.it/',
                           'https://www.wikidata.org/', 'https://it.wikipedia.org/'],
             'keywords': ['Seconda Repubblica', 'cambi di casacca', 'trasformismo',
                          'parlamentari', 'gruppi parlamentari', 'Camera dei deputati',
                          'Senato della Repubblica', 'storia politica italiana']},
        ],
    }
    return testa('/', SITO + ': chi ha cambiato casacca dal 1994 al 2013',
                 descrizione, grafo)


def data_iso(giorno):
    # Data e ora complete con il fuso: con la sola data Search Console ha
    # segnalato "Invalid datetime value".
    return giorno + 'T00:00:00+01:00'


def grafo_scheda(p, url, titolo, dati, modificata=None):
    individuo = {'@type': 'Person', 'name': p['n']}
    if p['q'].startswith('Q'):
        individuo['sameAs'] = ['https://www.wikidata.org/wiki/' + p['q']]
    if p.get('b'):
        individuo['birthDate'] = p['b']
    if p.get('d'):
        individuo['deathDate'] = p['d']
    return {'@context': 'https://schema.org', '@type': 'ProfilePage',
            'url': url, 'name': titolo, 'inLanguage': 'it-IT',
            # il giorno in cui il testo della scheda e' cambiato davvero (lo
            # stesso della mappa del sito), non quello della costruzione, che
            # cambierebbe ogni notte su tutte le pagine
            'dateModified': data_iso(modificata or dati['generato']),
            'isPartOf': {'@id': INDIRIZZO + '/#sito'},
            'mainEntity': individuo}


def testa(indirizzo, titolo, descrizione, grafo=None, fuori=False, canonico=True):
    e = lambda s: html.escape(s, quote=True)
    url = INDIRIZZO + indirizzo
    righe = ['<meta name="description" content="%s">' % e(descrizione)]
    if fuori or NOINDEX:
        righe.append('<meta name="robots" content="noindex">')
    if canonico:
        righe.append('<link rel="canonical" href="%s">' % e(url))
    righe += [
        '<meta property="og:type" content="website">',
        '<meta property="og:locale" content="it_IT">',
        '<meta property="og:site_name" content="%s">' % SITO,
        '<meta property="og:title" content="%s">' % e(titolo),
        '<meta property="og:description" content="%s">' % e(descrizione),
        '<meta property="og:url" content="%s">' % e(url),
        # Come voynichizer.com, dove WhatsApp l'anteprima la mostra: JPEG e non
        # PNG, tipo e indirizzo sicuro dichiarati, e un nome di file nuovo,
        # perche' WhatsApp si ricorda a lungo di un'immagine che non e' riuscito
        # a leggere, e sotto il nome vecchio non ci riproverebbe.
        '<meta property="og:image" content="%s/preview.jpg">' % INDIRIZZO,
        '<meta property="og:image:secure_url" content="%s/preview.jpg">' % INDIRIZZO,
        '<meta property="og:image:type" content="image/jpeg">',
        '<meta property="og:image:width" content="1200">',
        '<meta property="og:image:height" content="630">',
        '<meta property="og:image:alt" content="Una finestra di Windows 95: Seconda '
        'Repubblica Tracker, chi ha cambiato casacca in Parlamento dal 1994 al 2013">',
        '<meta name="twitter:card" content="summary_large_image">',
        '<meta name="twitter:image" content="%s/preview.jpg">' % INDIRIZZO,
    ]
    if grafo:
        righe.append('<script type="application/ld+json">%s</script>'
                     % json.dumps(grafo, ensure_ascii=False, separators=(',', ':'))
                     .replace('</', '<\\/'))
    return '\n'.join(righe)


def intestazione(testo):
    """Il titolo vero della pagina, per chi legge con lo schermo e per i
    motori. Graficamente c'e' gia': e' la barra della finestra."""
    return '<h1 class="solo-lettori">%s</h1>' % html.escape(testo)


# ------------------------------------------------------------ il montaggio

def scomponi(scheletro):
    """Separa dalla pagina gia' riempita il foglio di stile e il programma, che
    diventano due file comuni a tutte le pagine."""
    i = scheletro.index('<style>')
    j = scheletro.index('</style>', i) + len('</style>')
    stile = scheletro[i + len('<style>'):j - len('</style>')]
    a = scheletro.index('<script>\n/* L\'indirizzo del sito')
    b = scheletro.rindex('</script>')
    programma = scheletro[a + len('<script>'):b]
    involucro = (scheletro[:i] + '<!--%%STILE%%-->' + scheletro[j:a]
                 + '<!--%%PROGRAMMA%%-->' + scheletro[b + len('</script>'):])
    return involucro, stile.strip('\n') + '\n', programma.strip('\n') + '\n'


# I dati che servono solo a una finestra (in dati/<nome>.json) e quelli che servono
# solo alla scheda aperta (in schede/<codice>.json). Le finestre e le schede li
# chiedono da sole prima di aprirsi (modello.html, bisogni).
FINESTRE_A_PARTE = ('collegi_sfide', 'riassunto_voti', 'leggi_divise', 'riassunto_senato',
                    'fiducie_senato', 'voto_ruby')
CAMPI_A_PARTE = ('pl', 'ps', 'cu', 'st', 'rg', 'lu', 'go', 'w', 'au', 'fm')
# Campi pieni di parole ripetute (collegi, liste, incarichi, date): nel programma
# ogni parola sta una volta sola in DATI.parole, e il programma li ricompone appena
# parte (modello.html). Servono a piu' finestre, quindi non possono stare a parte.
CAMPI_A_PAROLE = ('el', 'in', 'mn')
# Googlebot legge solo i primi 2 MB di ogni file, programma compreso (2.097.152
# byte, regola del 2026). Il 21 ottobre 2026 il programma ha passato quel limite e
# il giorno dopo le visualizzazioni sono crollate da 444 a 51: meglio non pubblicare.
PESO_MASSIMO_PROGRAMMA = 2000000

# I dati di partenza (persone, partiti, elezioni...) non stanno nel programma:
# sono file JSON a parte in dati-base/, che il programma scarica appena parte.
# Per ogni file di dati vale un limite piu' basso di quello di Google, e come
# per il programma la costruzione si ferma se un file lo supera. Le persone, che
# da sole pesano piu' di un file, si dividono a pezzi di circa PESO_PEZZO_PERSONE
# byte, cosi' c'e' molto margine per crescere.
CARTELLA_DATI_BASE = 'dati-base'
PESO_MASSIMO_DATI_BASE = 1500000
PESO_PEZZO_PERSONE = 600000


def codice_caricamento(file_dati):
    """Il pezzo di programma che scarica i dati di partenza e poi fa partire la
    scrivania (avvia). Il file unico da disco non lo usa: li' i dati stanno dentro.

    Se un file non arriva (rete, blocco, file mancante, richiesta appesa) la scrivania
    non parte e si mostra il testo vero della pagina, quello scritto nell'HTML per chi
    non esegue il programma: mai una schermata d'errore finta, ne' uno schermo vuoto.
    Ogni file ha un solo nuovo tentativo, e tutto deve finire entro TEMPO_MASSIMO_DATI
    (una richiesta appesa non lascia la pagina vuota per sempre). Se i pezzi arrivati
    non sono quelli dichiarati in base.json (programma in cache e dati di un altro giro)
    si mostra il testo invece di partire con dati incompleti. Un errore dentro avvia(),
    invece, si rilancia a parte: finisce in window.onerror come prima (e per chi non ha
    toccato niente resta il testo, vedi schermataBlu)."""
    pezzi = [x[2] for x in file_dati]
    return """
/* ---------- i dati di partenza ----------
   Non stanno nel programma (pagine_statiche.py, dividi_programma): sono file
   JSON a parte. [base, pezzo delle persone, pezzo delle persone, ...] */
const DATI_DI_PARTENZA = %s;
const TEMPO_MASSIMO_DATI = 10000;
function caricaDatiDiPartenza(controllo){
  const tenta = u => fetch(RADICE_SITO + u, controllo ? {signal: controllo.signal} : {})
    .then(r => r.ok ? r.json() : Promise.reject(r.status));
  // un solo nuovo tentativo per file, e solo se il tempo massimo non e' scaduto
  const prendi = u => tenta(u).catch(e =>
    (controllo && controllo.signal.aborted) ? Promise.reject(e) : tenta(u));
  return Promise.all(DATI_DI_PARTENZA.map(prendi)).then(parti => {
    const d = parti[0];
    // base.json dice quanti pezzi di persone devono esserci
    if (!d || d._pezzi !== parti.length - 1) throw new Error('pezzi dei dati diversi dal previsto');
    delete d._pezzi;
    d.persone = [].concat.apply([], parti.slice(1));
    return d;
  });
}
function avviaProgramma(){
  const controllo = window.AbortController ? new AbortController() : null;
  let timer = null;
  const scaduto = new Promise((ok, no) => {
    timer = setTimeout(() => { if (controllo) controllo.abort(); no(new Error('tempo scaduto')); },
                       TEMPO_MASSIMO_DATI);
  });
  let caricamento;
  try { caricamento = Promise.race([caricaDatiDiPartenza(controllo), scaduto]); }
  catch (e) { caricamento = Promise.reject(e); }
  caricamento.then(d => {
    clearTimeout(timer);
    try { avvia(d); } catch (e) { setTimeout(() => { throw e; }); }
  }, () => { clearTimeout(timer); mostraTesto(); });
}
""" % json.dumps(pezzi, separators=(',', ':'))


def dividi_programma(programma, impronta):
    """Toglie i dati dal programma. Restituisce (programma nuovo, file), con file
    = [(percorso, testo, percorso con ?v=impronta)]. Il programma nuovo e' lo stesso
    di prima, ma la parte dopo 'const DATI = ...' sta dentro avvia(DATI), che parte
    quando i file di dati sono arrivati. Controlla che i dati ricomposti dai file
    siano identici, parola per parola, a quelli che stavano nel programma."""
    inizio = programma.index('const DATI = ') + len('const DATI = ')
    dati_originali, fine = json.JSONDecoder().raw_decode(programma, inizio)
    if programma[fine] != ';':
        raise SystemExit('Non trovo la fine dei dati nel programma.')
    originale = json.dumps(dati_originali, ensure_ascii=False, separators=(',', ':'))
    if programma[inizio:fine] != originale:
        raise SystemExit('I dati nel programma non si rileggono uguali: non posso dividerli.')

    base = dict(dati_originali)
    persone = base['persone']
    base['persone'] = []
    pezzi, corrente, peso = [], [], 0
    for p in persone:
        t = len(json.dumps(p, ensure_ascii=False, separators=(',', ':')).encode('utf-8')) + 1
        if corrente and peso + t > PESO_PEZZO_PERSONE:
            pezzi.append(corrente)
            corrente, peso = [], 0
        corrente.append(p)
        peso += t
    if corrente:
        pezzi.append(corrente)

    # base.json dice quanti pezzi di persone ci sono: il programma parte solo se
    # ne sono arrivati esattamente quelli (altrimenti mostra il testo della pagina)
    base['_pezzi'] = len(pezzi)
    file = []
    contenuti = [('base', base)] + [('persone-%d' % (i + 1), x) for i, x in enumerate(pezzi)]
    for nome, parte in contenuti:
        testo = json.dumps(parte, ensure_ascii=False, separators=(',', ':'))
        percorso = '%s/%s.json' % (CARTELLA_DATI_BASE, nome)
        file.append((percorso, testo, '%s?v=%s' % (percorso, impronta(testo))))

    # La prova: ricomporre come fa il browser (stesso ordine delle chiavi, persone
    # una dietro l'altra) e riavere esattamente i dati di prima.
    ricomposti = json.loads(file[0][1])
    if ricomposti.pop('_pezzi') != len(file) - 1:
        raise SystemExit('base.json dichiara un numero di pezzi sbagliato.')
    ricomposti['persone'] = [p for _, t, _ in file[1:] for p in json.loads(t)]
    if json.dumps(ricomposti, ensure_ascii=False, separators=(',', ':')) != originale:
        raise SystemExit('I dati ricomposti dai file non sono uguali a quelli del programma.')

    nuovo = (programma[:inizio - len('const DATI = ')]
             + codice_caricamento(file)
             + 'function avvia(DATI){'
             + programma[fine + 1:].rstrip('\n')
             + '\n}\navviaProgramma();\n')
    return nuovo, file


def costruisci(scheletro, dati, descrizione_casa, versione, cartella_sito, uscita):
    """scheletro: la pagina con dati, colofone e versione gia' al loro posto, e
    ancora da riempire titolo, testa e intestazione.
    Scrive la cartella da pubblicare e restituisce (file, pagine in mappa)."""
    involucro, stile, programma = scomponi(scheletro)
    elenco_pagine = pagine(dati)

    # Il programma pubblicato senza i dati che servono solo a una finestra o a una
    # scheda aperta: vanno in file a parte, chiesti quando servono. Con tutto dentro
    # il programma era arrivato a 4 MB, e Google smetteva di eseguirlo (ottobre 2026).
    # Il file unico da disco resta completo.
    corpo = json.dumps(dati, ensure_ascii=False, separators=(',', ':'))
    if corpo not in programma:
        raise SystemExit('Non trovo i dati nel programma: non posso alleggerirlo.')
    leggero = dict(dati)
    fuori_dati = {k: leggero.pop(k) for k in FINESTRE_A_PARTE if k in leggero}
    leggero['esterni'] = sorted(fuori_dati)
    persone_leggere, fuori_schede = [], {}
    parole, numero = [], {}

    def a_numeri(v):
        if isinstance(v, list):
            return [a_numeri(x) for x in v]
        if isinstance(v, str):
            if v not in numero:
                numero[v] = len(parole)
                parole.append(v)
            return numero[v]
        if v is not None:
            raise SystemExit('Nei campi a parole c\'e\' un valore che non e\' una parola: %r' % (v,))
        return v

    for p in dati['persone']:
        q = dict(p)
        dett = {k: q.pop(k) for k in CAMPI_A_PARTE if k in q}
        if dett:
            q['_e'] = 1
            fuori_schede[p['q']] = dett
        for k in CAMPI_A_PAROLE:
            if k in q:
                q[k] = {m: a_numeri(v) for m, v in q[k].items()}
        persone_leggere.append(q)
    leggero['persone'] = persone_leggere
    leggero['parole'] = parole
    programma = programma.replace(corpo, json.dumps(leggero, ensure_ascii=False, separators=(',', ':')), 1)

    # Al programma la tabella degli indirizzi arriva coi dati. I titoli delle
    # schede la scrivania li compone da sola (titoloScheda): portarseli dietro
    # tutti peserebbe quanto mezzo elenco.
    titolo_casa = SITO + ': chi ha cambiato casacca dal 1994 al 2013'
    percorsi = {'/': 'indice'}
    titoli = {'/': titolo_casa}
    for indirizzo, chiave, titolo, descrizione, persona in elenco_pagine:
        if not persona:
            percorsi[indirizzo] = chiave
            titoli[indirizzo] = '%s | %s' % (titolo, SITO)
    segnaposto = '"__INDIRIZZI__":null'
    if segnaposto not in programma:
        raise SystemExit('Nel programma manca il posto per la tabella degli indirizzi.')
    programma = programma.replace(
        segnaposto, '"indirizzi":' + json.dumps(
            {'percorsi': percorsi, 'titoli': titoli},
            ensure_ascii=False, separators=(',', ':')), 1)

    impronta = lambda s: hashlib.sha1(s.encode('utf-8')).hexdigest()[:10]

    # I dati di partenza escono dal programma e vanno in file JSON a parte.
    # Il programma pesava 1,9 MB, quasi tutto dati, e il limite di Google e' 2.
    programma, file_dati = dividi_programma(programma, impronta)

    # Il richiamo ai due file comuni cambia quando cambia il loro contenuto:
    # anche una correzione fatta in giornata arriva subito a chi ha gia' in
    # memoria la copia vecchia. I file di dati hanno l'impronta nell'indirizzo
    # che il programma richiama, quindi se cambiano loro cambia anche il programma.
    # le icone incorporate (data:) servono solo al file da disco: nelle pagine
    # pubblicate confondono Google, che resta col mappamondo grigio
    involucro = re.sub(r'<link rel="icon"[^>]*href="data:[^>]*>\n?', '', involucro)
    involucro = (involucro
                 .replace('<!--%%STILE%%-->',
                          # i dati di partenza si chiedono subito, mentre il browser
                          # scarica ancora il programma: senza, partirebbero dopo
                          ''.join('<link rel="preload" href="/%s" as="fetch" crossorigin>\n' % x[2]
                                  for x in file_dati)
                          + '<link rel="stylesheet" href="/stile.css?v=%s">' % impronta(stile))
                 .replace('<!--%%PROGRAMMA%%-->',
                          '<script>var RADICE = "/";</script>\n'
                          '<script src="/programma.js?v=%s"></script>' % impronta(programma)))
    e = lambda s: html.escape(s, quote=True)

    def monta(titolo_pieno, testa_html, h1, testo=''):
        # il testo vero della pagina (testo_statico.py): il programma lo nasconde
        # e mostra la scrivania; chi non lo esegue legge questo
        return (involucro
                .replace('%%TITOLO%%', e(titolo_pieno))
                .replace('<!--%%TESTA%%-->', testa_html + '\n' + ICONE)
                .replace('<!--%%INTESTAZIONE%%-->',
                         '<main id="testo-pagina"><h1>%s</h1>%s</main>' % (e(h1), testo)))

    if os.path.isdir(uscita):
        shutil.rmtree(uscita)
    os.makedirs(uscita)

    def scrivi(nome, testo):
        percorso = os.path.join(uscita, *nome.split('/'))
        os.makedirs(os.path.dirname(percorso), exist_ok=True)
        with open(percorso, 'w', encoding='utf-8', newline='\n') as f:
            f.write(testo)

    # Per la mappa del sito, il giorno in cui il testo di ogni pagina e' cambiato
    # l'ultima volta. Si guarda solo il testo, non il programma: una correzione
    # al codice non e' una pagina nuova. Il registro sta in data/ e lo versiona
    # il lavoro notturno, altrimenti ogni notte sembrerebbe tutto nuovo.
    vecchie = json.load(open(DATE_PAGINE, encoding='utf-8')) if os.path.exists(DATE_PAGINE) else {}
    date = {}

    def datata(indirizzo, *testi):
        h = impronta('\n'.join(testi))
        prima = vecchie.get(indirizzo)
        date[indirizzo] = [h, prima[1] if prima and prima[0] == h else dati['generato']]
        return date[indirizzo][1]

    dati['_per_q'] = {p['q']: p for p in dati['persone']}
    corpo_casa = testo_statico.corpo('indice', descrizione_casa, None, dati)
    scrivi('index.html', monta(titolo_casa, testa_casa(dati, descrizione_casa), titolo_casa, corpo_casa))
    datata('/', titolo_casa, descrizione_casa, corpo_casa)
    mappa = ['/']
    noti = None
    if SCHEDE_SU_GOOGLE is not None:
        visite = json.load(open(NOTORIETA, encoding='utf-8'))
        noti = set(sorted(visite, key=lambda q: -visite[q])[:SCHEDE_SU_GOOGLE])
    for indirizzo, chiave, titolo, descrizione, persona in elenco_pagine:
        pieno = '%s | %s' % (titolo, SITO)
        fuori = chiave in FUORI_DAI_MOTORI or bool(persona and noti is not None and persona['q'] not in noti)
        corpo = testo_statico.corpo(chiave, descrizione, persona, dati)
        giorno = datata(indirizzo, pieno, descrizione, corpo)
        if fuori:
            date.pop(indirizzo, None)
        grafo = grafo_scheda(persona, INDIRIZZO + indirizzo, pieno, dati, giorno) if persona else None
        scrivi(indirizzo.strip('/') + '/index.html',
               monta(pieno, testa(indirizzo, pieno, descrizione, grafo, fuori), titolo, corpo))
        if not fuori:
            mappa.append(indirizzo)
    with open(DATE_PAGINE, 'w', encoding='utf-8', newline='\n') as f:
        json.dump(date, f, ensure_ascii=False, sort_keys=True, indent=0)

    # Per un indirizzo che non esiste GitHub Pages serve 404.html: e' la
    # scrivania stessa, che legge l'indirizzo e, se non lo riconosce, apre la
    # finestra principale.
    scrivi('404.html', monta(SITO, testa('/', SITO, descrizione_casa, fuori=True,
                                         canonico=False), SITO))

    # I dati tolti dal programma: uno per finestra, uno per scheda.
    for k, v in fuori_dati.items():
        scrivi('dati/%s.json' % k, json.dumps(v, ensure_ascii=False, separators=(',', ':')))
    for q, v in fuori_schede.items():
        scrivi('schede/%s.json' % q, json.dumps(v, ensure_ascii=False, separators=(',', ':')))

    # I titoli delle proposte di legge, un file per persona: la scheda li
    # chiede solo quando si apre, invece di farli scaricare a tutti.
    arr_file = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'data',
                            'arricchimenti.json')
    if os.path.exists(arr_file):
        arr = json.load(open(arr_file, encoding='utf-8')).get('schede', {})
        for q, x in arr.items():
            titoli = {ramo: v['titoli'] for ramo, v in (x.get('proposte') or {}).items()
                      if v.get('titoli')}
            if titoli:
                scrivi('proposte/%s.json' % q,
                       json.dumps(titoli, ensure_ascii=False, separators=(',', ':')))
    # I titoli delle leggi di ogni governo (scripts/leggi_sedute.py), un file per
    # governo: la finestra Governi li chiede quando si apre l'elenco.
    ls_file = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'data', 'leggi_sedute.json')
    if os.path.exists(ls_file):
        for gov, titoli in json.load(open(ls_file, encoding='utf-8'))['titoli'].items():
            scrivi('leggi/%s.json' % scheggia(gov), json.dumps(titoli, ensure_ascii=False, separators=(',', ':')))
    # I nomi di ogni voto di fiducia, un file per votazione: il grafico li chiede
    # quando si clicca un punto.
    voti_file = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'data',
                             'voti_camera.json')
    if os.path.exists(voti_file):
        per_ci = {p['ci']: p['q'] for p in dati['persone'] if p.get('ci')}
        nomi = {}
        for pid, legs in json.load(open(voti_file, encoding='utf-8'))['deputati'].items():
            if pid not in per_ci:
                continue
            for v in legs.values():
                for vs, scelta in v.get('fiducie', []):
                    nomi.setdefault(vs, {}).setdefault(scelta, []).append(per_ci[pid])
        for vs, voti in nomi.items():
            scrivi('fiducie/%s.json' % vs, json.dumps(voti, separators=(',', ':')))
    for nome, testo, _ in file_dati:
        peso_dati = len(testo.encode('utf-8'))
        if peso_dati > PESO_MASSIMO_DATI_BASE:
            raise SystemExit("%s pesa %d byte, oltre %d: Google lo leggerebbe a meta'."
                             % (nome, peso_dati, PESO_MASSIMO_DATI_BASE))
        scrivi(nome, testo)
    scrivi('stile.css', stile)
    peso = len(programma.encode('utf-8'))
    if peso > PESO_MASSIMO_PROGRAMMA:
        raise SystemExit('programma.js pesa %d byte, oltre %d: Google lo leggerebbe a meta\'.'
                         % (peso, PESO_MASSIMO_PROGRAMMA))
    scrivi('programma.js', programma)
    scrivi('versione.txt', versione)

    # La mappa del sito, con la data vera di ogni pagina: una data uguale su
    # tremila pagine ogni giorno Google impara presto a non crederci, una che
    # cambia solo quando cambia il testo la usa per decidere cosa rileggere.
    voci = ['  <url><loc>%s%s</loc><lastmod>%s</lastmod></url>' % (
        INDIRIZZO, html.escape(x), date[x][1]) for x in mappa]
    # In modalita' NOINDEX niente mappa: dire a Google "ecco le pagine" e insieme
    # "non tenerle" e' contraddittorio. robots.txt resta aperto, senza la riga Sitemap.
    if NOINDEX:
        scrivi('robots.txt', 'User-agent: *\nAllow: /\n')
    else:
        scrivi('sitemap.xml', '<?xml version="1.0" encoding="UTF-8"?>\n'
               '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
               + '\n'.join(voci) + '\n</urlset>\n')
        scrivi('robots.txt', 'User-agent: *\nAllow: /\n\nSitemap: %s/sitemap.xml\n' % INDIRIZZO)

    # Quello che sta solo nella cartella del sito: l'icona e l'immagine per le
    # anteprime quando il link gira.
    for nome in ('favicon.png', 'anteprima.png', 'preview.jpg') + FILE_ICONE:
        sorgente = os.path.join(cartella_sito, nome)
        if os.path.exists(sorgente):
            shutil.copyfile(sorgente, os.path.join(uscita, nome))

    file = sum(len(f) for _, _, f in os.walk(uscita))
    return file, len(mappa)
