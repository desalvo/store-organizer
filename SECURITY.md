# Security Policy

## Segnalazione vulnerabilità

Per segnalare vulnerabilità aprire una issue privata o contattare il maintainer del progetto. Non pubblicare dettagli sfruttabili prima della valutazione.

## Produzione

Per ambienti di produzione usare `SDR_PRODUCTION=1`, un `SECRET_KEY` casuale di almeno 32 caratteri, `ADMIN_INITIAL_PASSWORD` robusta, CSRF attivo e cookie sicuri dietro HTTPS.

## Audit e backup

Gli eventi principali vengono registrati in `Admin -> Audit`. I backup completi sono riservati agli utenti Admin e possono contenere informazioni sensibili.

## Hardening applicato

- CSRF attivo di default per tutti i metodi mutanti.
- Cookie di sessione `HttpOnly`, `SameSite=Lax` e `Secure` in produzione.
- Header di sicurezza applicativi: `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`, `Permissions-Policy`, `Content-Security-Policy`.
- Validazione bloccante in produzione per `SECRET_KEY` e `ADMIN_INITIAL_PASSWORD`.
- Upload loghi limitato a 5 MB; nomi file sanitizzati; SVG validati con `defusedxml`, senza doctype/entity e senza contenuti attivi.
- Directory e file persistenti Docker preparati con ownership dell'utente applicativo e permessi stretti.
- Test di rilascio consigliati: `scripts/agid_security_check.sh` in ambiente con rete per permettere `pip-audit`.

## Checklist produzione

1. Copiare `.env.production.example` in `.env.production` e sostituire tutti i placeholder.
2. Usare `SDR_PRODUCTION=1` e lasciare `SDR_DISABLE_CSRF=0`.
3. Servire l'applicazione dietro HTTPS o reverse proxy TLS e mantenere `SDR_SESSION_COOKIE_SECURE=1`.
4. Usare password PostgreSQL e admin robuste, diverse fra loro.
5. Eseguire `scripts/agid_security_check.sh` prima della pubblicazione.
6. Proteggere i volumi `store-organizer-data`, `store-organizer-uploads` e `postgres-data` con backup e accessi limitati.

## Immagini container

La configurazione predefinita di Docker Compose e Kubernetes usa `desalvo/store-organizer:latest`. Per produzione è consigliato sostituire `latest` con un tag immutabile/versionato tramite `STORE_ORGANIZER_IMAGE` o `kustomize edit set image`. Il build locale è disponibile solo tramite override/overlay dedicati, così il comportamento predefinito resta il pull dell'immagine pubblicata.
