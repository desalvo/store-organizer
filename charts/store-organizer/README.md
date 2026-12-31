# Store Organizer · Helm

The chart installs the web application and PostgreSQL 18 on Linux amd64. Optional vision runs inside the existing server, behind a private Service or at a remote provider. HTTPS terminates at the Ingress controller. The wizard can prepare a new release or migrate the standard Kustomize installation in place. It runs offline unless you select `--check` or `--apply`. Never commit site plans or credentials. Read the migration checks before transferring an existing installation.

## Preparare la postazione

Esegui i comandi dalla radice del repository. Servono Python 3.9 o successivo, PyYAML e Helm. Usa kubectl con il contesto corretto per la verifica e l’applicazione. Le prove usano Helm 3.20.2 e 4.1.1.

```bash
python3 -m venv .venv
. .venv/bin/activate
python -m pip install PyYAML==6.0.3
helm version --short
```

## Migrare l’installazione Kustomize standard

Il wizard legge **solo ingress.yaml** dal tar.gz o dalla cartella indicata. Non estrae l’archivio e non importa Secret o ConfigMap. Usa i nomi dei volumi e i parametri del profilo standard. Verifica le risorse reali prima del passaggio. Per installazioni personalizzate controlla in particolare database, host, certificati e personalizzazioni dell’applicazione. Conserva l’archivio originale in uno spazio privato.

```bash
python scripts/helm-wizard.py --from-archive ~/store-organizer.tar.gz
kubectl config current-context
python scripts/helm-wizard.py --check store-plan
```

Apri `store-plan/values.yaml` e `store-plan/rendered.yaml`. Il primo contiene i parametri, il secondo è un’anteprima. Non applicare il secondo con kubectl. Se cambi idea genera una nuova cartella con `--output store-plan-2`. Per preparare senza domande aggiungi `--batch --vision` oppure `--batch --no-vision`. Il piano non contiene password. Contiene il nome DNS del sito, quindi conservalo fuori da Git. Usa la stessa revisione e versione di Helm per generare e applicare il piano.

Il controllo legge le risorse, verifica i nomi, i selettori, PostgreSQL, i riferimenti ai volumi e ai Secret, la compatibilità dell’URL precedente con la password e le impostazioni TLS. Non prova la connessione al database né verifica il certificato presentato dal bilanciatore. Se lo store usa un servizio AI manuale, rimuovi il collegamento o pianifica il riuso dei componenti prima della migrazione. Il wizard interrompe il passaggio in presenza di risorse AI preesistenti in conflitto.

Prima del passaggio fai un backup recuperabile del database, dei volumi e dei Secret. Conserva i manifest originali, sospendi eventuali riconciliazioni GitOps e pianifica un’interruzione per il riavvio di PostgreSQL e dell’applicazione. Verifica che il tag 0.1.1 sia disponibile nel registro. Procedi solo con il contesto e il piano attesi.

```bash
python scripts/helm-wizard.py --apply store-plan
```

Il comando ripete i controlli, mostra contesto, namespace, release e risorse, poi chiede di digitare una frase esatta. Adotta esclusivamente i due Deployment, i due Service e l’Ingress verificati tramite metadati con controllo della revisione. Evita l’adozione indiscriminata con `--take-ownership`. Riutilizza il Secret applicativo e i PVC di dati, upload e PostgreSQL, che restano esterni a Helm. Il nuovo ConfigMap termina con `-runtime` e contiene solo configurazione pubblica. Il database usa il Secret, mantenendo PGDATA in `/var/lib/postgresql/18/docker`. Le immagini dell’app e del database sono rispettivamente `desalvo/store-organizer:0.1.1` e `postgres:18-alpine`.

Dopo il passaggio controlla il contesto, i pod e la risposta HTTPS. Sostituisci le variabili se hai cambiato nome.

```bash
NS=store-organizer
REL=store-organizer
helm status "$REL" -n "$NS"
kubectl -n "$NS" get deployment,svc,pvc,ingress
kubectl -n "$NS" get pods -o wide
HOST=$(kubectl -n "$NS" get ingress "$REL" -o jsonpath='{.spec.rules[0].host}')
curl -fsS "https://$HOST/ready"
```

Verifica accesso, giacenze e foto. Se la vecchia ConfigMap conteneva un URL con password, verifica che non sia più referenziata, ritirala con la relativa annotazione di ultima applicazione e ruota la password in PostgreSQL e nel Secret in modo coordinato. Riavvia l’app per rileggere il Secret. La sola modifica di POSTGRES_PASSWORD nel Secret non aggiorna un database inizializzato. Il wizard non elimina la vecchia configurazione e non ruota credenziali esistenti.

## Nuova installazione

```bash
python scripts/helm-wizard.py --output store-plan-new
python scripts/helm-wizard.py --check store-plan-new
python scripts/helm-wizard.py --apply store-plan-new
```

Il wizard propone un nome release, namespace, immagine, taglie PVC, StorageClass, AI e HTTPS. Con `--batch` e senza `--host` il servizio resta interno. Senza Ingress fornisci un proxy HTTPS per i cookie sicuri. Il wizard genera i Secret assenti durante la prima applicazione e li invia su stdin a kubectl. Per una nuova installazione standard l’utente è admin. Leggi la password iniziale soltanto su un terminale privato e cambiala al primo accesso.

```bash
kubectl -n store-organizer get secret store-organizer-secret \
  -o jsonpath='{.data.ADMIN_INITIAL_PASSWORD}' | base64 -d
printf '\n'
```

## HAProxy e certificati

La modalità predefinita con Ingress usa la classe `haproxy` nel campo `spec.ingressClassName` e nell’annotazione storica. La regola su / invia HTTP al Service sulla porta 80, collegata alla 8000 del pod. L’elenco `spec.tls[].hosts` contiene l’host della regola. Con `ingress.tlsSecretName` vuoto manca del tutto `secretName`. Il certificato predefinito del controller deve già coprire il nome DNS. Per un certificato dedicato indica un Secret TLS esistente nello stesso namespace.

Il profilo usa le annotazioni di [HAProxy Ingress](https://haproxy-ingress.github.io/docs/configuration/keys/), con redirect HTTPS e timeout server di 200 secondi. Per i nuovi impianti con AI il wizard propone 300 secondi. Nella migrazione conserva il timeout specificato nell’Ingress. Verifica il limite per le foto sul controller, consigliati 16 MiB. Per altre classi configura le annotazioni del tuo controller in `ingress.annotations` e disabilita la chiave storica con `ingress.legacyClassAnnotation=false` se necessario.

## Riconoscimento opzionale

OCR e codici restano locali. L’AI è disattivata per impostazione iniziale. Le preferenze salvate in Admin prevalgono sui profili iniziali. Per fermare un plugin già installato usa **Ferma** nella GUI prima di cambiare profilo o volume.

- `--vision` o `--vision-mode embedded` equivale a `--set vision.enabled=true,vision.mode=embedded`. Il container dello store avvia Q4 da solo e monta un volume persistente da 4 GiB in `/app/vision`. Le risorse in `vision.resources` coprono l’intero container. Il server resta disponibile durante il download. Il processo locale ascolta sul loopback del pod.
- `--vision-mode external` equivale a `--set vision.enabled=true,vision.mode=external`. Scegli il provider in **Admin → Intelligenza artificiale**. Per impostare un servizio compatibile tramite deployment si può indicare in `vision.existingSecret` il nome di un Secret che contiene SO_LABEL_VISION_URL, SO_LABEL_VISION_MODEL e, se serve, SO_LABEL_VISION_API_KEY. Il profilo remoto non crea PVC per i modelli.
- `--vision-mode service` equivale a `--set vision.enabled=true,vision.mode=service`. La sola opzione Helm `vision.enabled=true` mantiene questo comportamento della 0.1.1.

Il profilo service aggiunge Qwen3-VL-2B su CPU, un Service ClusterIP, una NetworkPolicy in ingresso, una ConfigMap e uno spazio RWO da 4 GiB. Servono 1 CPU e 3 GiB di RAM allocabili, limiti 4 CPU e 6 GiB. Il primo download richiede circa 1,6 GB da Hugging Face con accesso ai redirect. Il pod controlla le impronte dei file. Il traffico verso il modello usa HTTP interno con token. Verifica il supporto alle NetworkPolicy del tuo CNI. Per la cifratura interna configura mTLS nella rete di servizio.

Per cambiare i volumi o il tipo di distribuzione ripeti la preparazione con lo stesso profilo, nome, namespace e PVC, una cartella diversa e `--vision` oppure `--no-vision`. Controlla e applica il nuovo piano. L’aggiornamento mantiene il PVC del modello e il Secret anche quando disattivi il servizio. Per la prova apri Magazzino → Leggi etichetta, scegli due foto, autorizza l’invio delle copie ridotte e verifica il riquadro Modello visivo. Annulla prima del salvataggio.

## Helm diretto e ripristino

Per un impianto nuovo gestito da GitOps puoi usare direttamente la chart. Prepara il namespace e un Secret esterno chiamato `<release>-secret` con SECRET_KEY, ADMIN_USERNAME, ADMIN_INITIAL_PASSWORD e POSTGRES_PASSWORD. Per il solo profilo service prepara anche `<release>-vision-auth` con la chiave token. Per altri nomi usa `existingSecret` e `vision.existingSecret`. Ogni volume accetta `existingClaim`. Lo storage predefinito è 2 GiB per i dati, 2 GiB per gli upload e 5 GiB per PostgreSQL. Il parametro `initPermissions` controlla la preparazione dei permessi tramite init container.

```bash
helm lint --strict charts/store-organizer
helm package charts/store-organizer
helm template store-organizer charts/store-organizer -n store-organizer \
  --set ingress.enabled=true --set ingress.host=stock.example.org
python scripts/check_helm.py
```

Se un aggiornamento fallisce controlla `helm history`, gli eventi e lo stato dei volumi. Per tornare a una revisione precedente usa `helm rollback RELEASE REVISION -n NAMESPACE --wait --timeout 25m` dopo avere verificato la compatibilità del database. Il primo passaggio da Kustomize non ha una revisione Helm precedente. Conserva manifest e backup, verifica gli eventuali metadati di adozione già applicati e ripristina in manutenzione. Non disinstallare alla cieca una release che ha adottato i Deployment. I PVC creati dalla chart hanno politica keep. Il ripristino dei dati richiede comunque un backup.
## Backup storage

Use `backupExistingClaim: archive-existing` with a separate, pre-provisioned PVC writable by 10001, or pass `--backup-claim archive-existing` when generating a new wizard plan. After a migration add the backup claim in a later upgrade. No automatic resizing or deletion is done. With no claim, local copies use the data PVC. For S3 supply the bucket, region and SDK settings through the application Secret. See [retention and restore](../../docs/admin_guide.md#backup-immediato-e-pianificato).
