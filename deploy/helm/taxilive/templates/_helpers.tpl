{{/* Спільні мітки всіх об'єктів чарту (мітку instance додає selectorLabels компонента) */}}
{{- define "taxilive.labels" -}}
app.kubernetes.io/part-of: taxilive
app.kubernetes.io/managed-by: {{ .Release.Service }}
helm.sh/chart: {{ printf "%s-%s" .Chart.Name .Chart.Version }}
{{- end -}}

{{/* Мітки-селектори компонента: (dict "root" $ "name" "ride-service") */}}
{{- define "taxilive.selectorLabels" -}}
app.kubernetes.io/name: {{ .name }}
app.kubernetes.io/instance: {{ .root.Release.Name }}
{{- end -}}

{{/* Повна адреса образу компонента: ghcr.io/timulichka/taxilive-<name>:<tag> */}}
{{- define "taxilive.image" -}}
{{- $img := .root.Values.image -}}
{{- printf "%s/%s%s:%s" $img.registry $img.prefix .name (toString $img.tag) -}}
{{- end -}}

{{/* Обмежений контекст безпеки контейнера (non-root, без підвищення привілеїв) */}}
{{- define "taxilive.containerSecurityContext" -}}
allowPrivilegeEscalation: false
readOnlyRootFilesystem: true
capabilities:
  drop: ["ALL"]
{{- end -}}
