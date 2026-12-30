{{- define "so.secret" -}}
{{- default (printf "%s-secret" .Release.Name) .Values.existingSecret -}}
{{- end -}}
{{- define "so.token" -}}
{{- default (printf "%s-vision-auth" .Release.Name) .Values.vision.existingSecret -}}
{{- end -}}
{{- define "so.claim" -}}
{{- default (printf "%s-%s" .name .suffix) .volume.existingClaim -}}
{{- end -}}
{{- define "so.labels" -}}
app.kubernetes.io/instance: {{ .Release.Name | quote }}
app.kubernetes.io/managed-by: {{ .Release.Service | quote }}
app.kubernetes.io/name: store-organizer
{{- end -}}
