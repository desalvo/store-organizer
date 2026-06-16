# Store Organizer - Guida produzione AGID

## Obiettivo

Questa guida riepiloga le misure di produzione introdotte in Store Organizer secondo un approccio coerente con sviluppo sicuro, riuso open source e gestione operativa richiesti in contesti PA.

## Configurazione produzione

Impostare:

```bash
SDR_PRODUCTION=1
SECRET_KEY=<almeno-32-caratteri-casuali>
ADMIN_INITIAL_PASSWORD=<password-iniziale-lunga-e-casuale>
SDR_DISABLE_CSRF=0
SDR_SESSION_COOKIE_SECURE=1
```

Con `SDR_PRODUCTION=1` l'applicazione blocca l'avvio se `SECRET_KEY` o `ADMIN_INITIAL_PASSWORD` sono mancanti, troppo deboli o lasciati ai default dimostrativi.

## Controlli inclusi

- CSRF per richieste che modificano lo stato.
- Header di sicurezza HTTP.
- Cookie sessione HttpOnly, SameSite e Secure in produzione.
- Audit log amministrativo.
- Backup completo riservato agli Admin.
- Container non privilegiato e hardening Docker/Kubernetes.
- Script `scripts/agid_security_check.sh` per controlli locali.

## Audit

La pagina `Admin -> Audit` mostra login, configurazioni, backup e operazioni amministrative principali. L'audit è incluso nel database e nel backup completo.

## Checklist go-live

- `SDR_PRODUCTION=1`.
- HTTPS tramite reverse proxy o ingress.
- CSRF attivo.
- Secret e password robuste.
- Plugin non necessari disabilitati.
- Ruoli utenti al minimo privilegio.
- Backup e restore verificati.
- Test, Bandit e pip-audit eseguiti in pipeline quando disponibili.

Lo script non salva automaticamente evidenze nel pacchetto: eventuali evidenze devono essere generate solo su richiesta esplicita e conservate secondo la procedura dell'organizzazione.
