# NVDA Screen Reader per Kodi

Add-on per Kodi (`service.nvda.screenreader`) che rende il programma utilizzabile da persone non vedenti tramite NVDA.

*Kodi add-on that makes Kodi usable by blind people through the NVDA screen reader (Windows 64-bit). English and Italian.*

## Installazione

Scarica il file `NVDA-Kodi-…-installer.zip` dalla [pagina delle versioni](https://github.com/stefo92/service.nvda.screenreader/releases), estrailo e apri `Installa.cmd`.

- Guida per l'utente: [docs/GUIDA.md](docs/GUIDA.md)
- Struttura del codice (in inglese): [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)

## Sviluppo

Serve solo Python 3, senza librerie aggiuntive.

```
python tools/make_strings.py                     aggiorna le traduzioni dopo una modifica in tools/strings
python -m unittest discover -s tests -t tests    esegue i test
python tools/build.py                            crea i pacchetti in dist/
```

## Licenza

GPL-2.0-only. `nvdaControllerClient.dll` è di NV Access, licenza LGPL 2.1.
Ispirato a [Kodi Screen Reader](https://github.com/ruuk/service.xbmc.tts) di ruuk e pvagner.
