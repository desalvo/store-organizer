# Store Organizer · Kubernetes

## Modello visivo su Kubernetes

La versione Docker Hub 0.1.0 può già usare questo servizio. La grafica Archivio richiede invece un’immagine costruita dalla build 2026123001 o successiva. Puoi attivare il riconoscimento indipendentemente dalla grafica.

### Aggiungere il modello a un’installazione esistente

I comandi partono dalla radice del repository aggiornato. Controlla prima il contesto kubectl. L’esempio usa il namespace store-organizer. Se è diverso, cambia solo la variabile NS. Occorrono Bash, kubectl e OpenSSL. Il Deployment e il container dell’app devono chiamarsi store-organizer e il pod avere la label app=store-organizer. Conserva la configurazione esistente se avevi già impostato un servizio visivo personalizzato.

Riserva un nodo Linux amd64 con almeno una CPU e 3 GiB di RAM allocabili in più per il pod. I limiti sono 4 CPU e 6 GiB. Il PVC dedicato richiede 4 GiB ReadWriteOnce e una StorageClass predefinita. Se manca, specifica storageClassName nel PVC di k8s/vision/model.yaml. Il primo avvio scarica circa 1,6 GB da Hugging Face. Servono accesso HTTPS ai file e ai relativi redirect, DNS e accesso dei nodi ai registri Docker Hub e GHCR.

```bash
NS=store-organizer
kubectl config current-context
kubectl -n "$NS" get deployment store-organizer
kubectl get storageclass
bash scripts/vision-k8s.sh enable "$NS"
bash scripts/vision-k8s.sh status "$NS"
```

Lo script genera il Secret store-organizer-vision-auth se manca. Installa il servizio interno, un Deployment e un volume separati e una NetworkPolicy. L’inizializzazione controlla le impronte SHA-256 dei due file, anche al riavvio. Dopo la disponibilità del server, lo script imposta le quattro variabili SO_LABEL_VISION_* nel container web e ne attende il riavvio. Con una replica e volumi RWO programma una breve finestra di manutenzione. Non viene sostituita l’immagine dello store. Il comando non modifica PostgreSQL, i volumi applicativi o l’Ingress.

Il server usa llama.cpp su CPU e Qwen3-VL-2B-Instruct Q4_K_M con proiettore Q8_0. Il nome esposto è Qwen3VL-2B. L’endpoint è http://store-organizer-vision:8080/v1/chat/completions. Il traffico interno usa HTTP con chiave Bearer. Il criterio di rete limita l’ingresso ai pod dello store nello stesso namespace se il plugin di rete applica le NetworkPolicy. Se il cluster richiede cifratura in transito, configura mTLS o un endpoint HTTPS. In presenza di proxy escludi il nome del Service da NO_PROXY.

### Controllo e ritorno alla sola lettura locale

Attendi 1/1 su entrambi i Deployment. Accedi con ruolo Writer o Admin e apri Leggi etichetta. Nella 0.1.0 pubblicata apri prima Articoli → Nuovo articolo. Seleziona due foto di prova, autorizza la copia ridotta, premi Leggi foto e verifica il riquadro Modello visivo. Annulla prima del salvataggio. La presenza della casella indica che URL e modello sono configurati. Soltanto la prova con una risposta valida conferma la comunicazione.

Se il pod rimane in Pending controlla risorse e PVC. Se l’inizializzazione si interrompe controlla l’uscita HTTPS e i log. Se il servizio non diventa pronto, correggi il problema e ripeti enable. Con immagini multiple o una CPU lenta configura il timeout di lettura dell’Ingress a 300 secondi e il limite delle richieste a 16 MiB. Adatta le annotazioni in k8s/ingress.example.yaml al tuo controller. Il timeout dell’AI è 180 secondi, cui si aggiungono OCR e trasferimento.

```bash
kubectl -n "$NS" describe pvc store-organizer-vision-models
kubectl -n "$NS" logs deployment/store-organizer-vision -c weights
```

Per rimuovere il collegamento e fermare il modello, esegui il comando seguente. I pesi e il Secret restano disponibili. Le impostazioni eventualmente ereditate da ConfigMap o Secret dello store tornano attive. Verifica che siano vuote per la sola lettura locale.

```bash
bash scripts/vision-k8s.sh disable "$NS"
```

### Installazione dichiarativa

Per un impianto nuovo con namespace standard, crea prima il namespace e il Secret applicativo indicati nella sezione Kubernetes. Esegui `bash scripts/vision-k8s.sh secret` e applica `kubectl apply -k k8s/overlays/vision` al posto di k8s. Il solo k8s conserva OCR e codici locali. Per GitOps aggiungi la risorsa k8s/vision e la patch k8s/overlays/vision/enable.yaml al tuo overlay, gestendo separatamente il Secret con chiave token. Per disattivare il modello rimuovi la patch e porta le repliche del servizio visivo a zero nella sorgente GitOps. Conserva il PVC.
